import base64
import json
import logging
import os
import tempfile
import time
import requests
import anthropic
import jiter
import yt_dlp
from functools import wraps
from urllib.parse import urlparse, urljoin
from django.conf import settings
from django.core.files.base import ContentFile
from bs4 import BeautifulSoup

from .models import IngredientCategory, Recipe, Ingredient

logger = logging.getLogger(__name__)

client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

UNIT_OPTIONS = ['tsp', 'tbsp', 'cup', 'fl_oz', 'g', 'oz', 'lb', 'pinch', 'piece', 'can', 'package', 'whole', '']
RECIPE_TYPE_OPTIONS = ['dinner', 'lunch', 'breakfast', 'dessert', 'snack', 'side', 'other']
SHOPPING_CATEGORY_OPTIONS = [
    'frozen', 'produce', 'dairy', 'meat_seafood', 'bakery',
    'pantry', 'beverages', 'cleaning', 'housewares', 'health_personal', 'other',
]

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9',
}


def build_extraction_prompt(existing_tags=None):
    if existing_tags:
        tag_schema = 'array of up to 5 tags from the allowed tags below'
        tag_guidance = (
            f"Allowed tags: {json.dumps(existing_tags, ensure_ascii=False)}. Only use tags from this list, "
            "copied exactly as written. Never make up, reword or combine tags. "
            "Only pick tags that clearly fit the recipe, and use an empty array if none do."
        )
    else:
        tag_schema = 'always an empty array'
        tag_guidance = "Do not suggest any tags."

    return f"""You are extracting a recipe. Return ONLY valid JSON, no other text, no markdown code fences.

Use this exact schema:
{{
  "title": string,
  "recipe_type": one of {RECIPE_TYPE_OPTIONS},
  "ingredients": [
    {{
      "name": string,
      "amount": number or null,
      "unit": one of {UNIT_OPTIONS},
      "notes": string (e.g. "chopped", "diced", or empty string)
    }}
  ],
  "steps": string (one per line, in order, with no leading number, "Step 1" label or bullet, when it mentions an ingredient,
    use the exact name and amount from the ingredients list. Show the amount as a fraction instead of a decimal.
    use the abbreviated unit from the ingredients list. If no amount is given, do not make one up.), if there are 
    no steps do not invent any, just return an empty string
  "tags": {tag_schema}
}}

Rules:
- If a field is illegible or missing, use null (or empty string for text fields) rather than guessing.
- For amount, convert fractions to decimals (e.g. "1 1/2" becomes 1.5). If no clear number, use null.
- For unit, pick the closest match from the allowed list. If none fit, attempt to convert to one that will. If you cannot, use "".
- Pounds ("lb", "lbs", "pound") use the unit "lb" with the amount unchanged (e.g. "1 lb" is amount 1, unit "lb").
- Never change a unit without also converting its amount to match.
- Preserve the original step wording as closely as possible rather than paraphrasing, but drop any leading
  step number, label or bullet. Keep numbers that are part of the instruction (e.g. "2 cups", "350 degrees").
- {tag_guidance}
"""


# ---------- helpers ----------

def _call_claude_and_parse(content):
    """
    content: either a string (text-only prompt) or a list of content blocks
             (e.g. image + text) matching the Anthropic messages API format.
    Returns the parsed recipe dict.
    """
    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        messages=[{"role": "user", "content": content}],
    )

    return _parse_model_json(response.content[0].text)


def _parse_model_json(raw_text):
    raw_text = raw_text.strip()

    if raw_text.startswith('```'):
        raw_text = raw_text.split('```')[1]
        if raw_text.startswith('json'):
            raw_text = raw_text[4:]
        raw_text = raw_text.strip()

    try:
        return json.loads(raw_text)
    except json.JSONDecodeError as e:
        # The model occasionally wraps the JSON in an explanation despite
        # being told not to (e.g. "There's no recipe here, but here's the
        # JSON anyway: {...}") — when it does, it reliably restates a clean
        # copy at the very end, so retry from the last '{' onward rather
        # than failing outright.
        last_brace = raw_text.rfind('{')
        if last_brace != -1:
            try:
                return json.loads(raw_text[last_brace:].rstrip('`').strip())
            except json.JSONDecodeError:
                pass
        raise ValueError(f"Model did not return valid JSON: {e}\nRaw response: {raw_text}")


# ---------- streaming ----------
# The extract_* functions below are generators: they yield progress events
# while they work and return the finished recipe dict. Events are
#   {'type': 'status', 'message': str}     what's happening right now
#   {'type': 'partial', 'recipe': dict}    the recipe as written so far
PARTIAL_INTERVAL_SECONDS = 0.15


def finish(events):
    """Runs an extraction to the end, ignoring progress, and returns the recipe."""
    while True:
        try:
            next(events)
        except StopIteration as done:
            return done.value


def _status(message):
    return {'type': 'status', 'message': message}


def _partial(recipe):
    return {'type': 'partial', 'recipe': recipe}


def _parse_partial_json(text):
    """Best-effort parse of JSON that is still being written, or None."""
    start = text.find('{')
    if start == -1:
        return None
    try:
        parsed = jiter.from_json(text[start:].encode('utf-8'), partial_mode='trailing-strings')
    except ValueError:
        return None  # e.g. a closing code fence after the JSON
    return parsed if isinstance(parsed, dict) else None


def _finished_parts(recipe):
    *finished, writing = recipe
    parts = {field: recipe[field] for field in finished}
    if writing == 'ingredients':
        parts['ingredients'] = (recipe['ingredients'] or [])[:-1]
    elif writing == 'steps':
        parts['steps'] = (recipe['steps'] or '').rpartition('\n')[0]
    return parts


def _stream_claude_recipe(content):
    """Like _call_claude_and_parse, but yields the recipe as it's written."""
    text = ''
    last_checked = 0
    last_sent = {}
    with client.messages.stream(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        messages=[{"role": "user", "content": content}],
    ) as stream:
        for chunk in stream.text_stream:
            text += chunk
            if time.monotonic() - last_checked < PARTIAL_INTERVAL_SECONDS:
                continue
            last_checked = time.monotonic()
            recipe = _parse_partial_json(text)
            parts = _finished_parts(recipe) if recipe else {}
            if parts != last_sent:
                yield _partial(parts)
                last_sent = parts
    return _parse_model_json(text)


# ---------- shopping list categorization ----------
def categorize_shopping_item(name):
    """
    Guesses a grocery-store category for a shopping list item name.
    Falls back to 'other' if the model errors or returns something
    outside SHOPPING_CATEGORY_OPTIONS.
    """
    prompt = f"""Categorize this grocery shopping list item into exactly one of these
        categories: {SHOPPING_CATEGORY_OPTIONS}.

    Item: "{name}"

    Return ONLY valid JSON, no other text, no markdown code fences, matching this schema:
    {{"category": one of {SHOPPING_CATEGORY_OPTIONS}}}"""

    try:
        result = _call_claude_and_parse(prompt)
        category = result.get('category', 'other')
    except (ValueError, anthropic.APIError):
        return 'other'

    return category if category in SHOPPING_CATEGORY_OPTIONS else 'other'


def normalize_item_name(name):
    """Cache key for an item name: trimmed, lowercased, inner spaces collapsed."""
    return ' '.join(name.split()).lower()


def remember_shopping_item_category(name, category):
    """
    Records a user's manual re-categorization (dragging an item to another
    section) so the same item lands there automatically next time.
    """
    normalized = normalize_item_name(name)
    updated = IngredientCategory.objects.filter(name__iexact=normalized).update(category=category)
    if not updated:
        IngredientCategory.objects.create(name=normalized, category=category)


def get_shopping_item_category(name):
    """
    Looks up a cached category for this item name (case/whitespace
    insensitive) before falling back to the AI call, so any given
    ingredient only ever needs categorizing once.
    """
    normalized = normalize_item_name(name)
    # iexact as well as the lowercased key, so rows saved before names were
    # normalized ("Green Onions") still count as already categorized.
    cached = IngredientCategory.objects.filter(name__iexact=normalized).first()
    if cached:
        return cached.category

    category = categorize_shopping_item(name)
    IngredientCategory.objects.get_or_create(name=normalized, defaults={'category': category})
    return category


def _keep_own_tags(recipe, own_tags):
    if 'tags' not in recipe:
        return recipe
    suggested = {str(tag).strip().lower() for tag in recipe['tags'] or []}
    return {**recipe, 'tags': [tag for tag in own_tags or [] if tag.lower() in suggested]}


def _only_own_tags(extract):
    @wraps(extract)
    def extract_with_own_tags(*args, existing_tags=None, **kwargs):
        events = extract(*args, existing_tags=existing_tags, **kwargs)
        while True:
            try:
                event = next(events)
            except StopIteration as done:
                return _keep_own_tags(done.value, existing_tags)
            if event['type'] == 'partial':
                event = _partial(_keep_own_tags(event['recipe'], existing_tags))
            yield event
    return extract_with_own_tags


# ---------- image extraction ----------
@_only_own_tags
def extract_recipe_from_image(image_file, existing_tags=None):
    """
    image_file: a file-like object (e.g. from request.FILES) or raw bytes
    existing_tags: list of tag names the user has added, the only ones allowed
    Returns a dict matching the Recipe/Ingredient schema, ready for review.
    """
    image_bytes = image_file.read() if hasattr(image_file, 'read') else image_file
    image_b64 = base64.standard_b64encode(image_bytes).decode('utf-8')
    media_type = getattr(image_file, 'content_type', 'image/jpeg')

    prompt = build_extraction_prompt(existing_tags)

    content = [
        {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": media_type,
                "data": image_b64,
            },
        },
        {
            "type": "text",
            "text": prompt,
        },
    ]

    yield _status('Reading your photo...')
    return (yield from _stream_claude_recipe(content))


# ---------- url fetching ----------
@_only_own_tags
def extract_recipe_from_url(url, existing_tags=None, user_prompt=None):
    """
    Tries structured JSON-LD data first (cheaper, cleaner). Falls back to
    scraped visible text if no structured data is found.
    existing_tags: list of tag names the user has added, the only ones allowed
    """
    yield _status('Opening the page...')
    recipe_json_ld = fetch_json_ld_recipe(url)
    image_url = None

    if recipe_json_ld:
        image_url = extract_image_url(recipe_json_ld)
        if image_url:
            # Some sites emit protocol-relative ("//cdn.../img.jpg") or
            # site-relative ("/img.jpg") image URLs in their structured
            # data — a browser resolves these fine (which is why the photo
            # shows up in the preview), but requests.get() rejects them
            # outright server-side, silently failing the save-time download.
            image_url = urljoin(url, image_url)
        prompt_context = f"Here is structured recipe data from the page:\n\n{json.dumps(trim_json_ld_recipe(recipe_json_ld), ensure_ascii=False)}"
    else:
        page_text = fetch_page_text(url)[:15000]
        prompt_context = f"Here is the webpage content:\n\n{page_text}"

    prompt = build_extraction_prompt(existing_tags)
    content = _with_user_description(f"{prompt}\n\n{prompt_context}", user_prompt)

    yield _status('Reading the recipe...')
    if image_url:
        yield _partial({'image_url': image_url})
    result = yield from _stream_claude_recipe(content)
    result['image_url'] = image_url  # attach separately, not part of the LLM's job

    return result


# ---------- free-text prompt ----------
USER_DESCRIPTION_GUIDANCE = (
    "Pull out every ingredient they mention (with amounts and units when given) "
    "and split what they describe doing into separate, clear steps in order. "
    "You may tidy grammar and capitalization in the steps, but do not add "
    "ingredients, amounts, times, or temperatures they did not mention."
)


def _with_user_description(content, user_prompt):
    """
    Appends the user's own typed-out recipe to a link-based extraction
    (e.g. a TikTok with no recipe in its caption). It takes priority over
    whatever the page/caption says, since the user wrote it on purpose.
    """
    if not user_prompt:
        return content
    return (
        f"{content}\n\n"
        "The user also typed out the recipe in their own words. Treat this as the "
        "main source of ingredients and steps; use the content above only to fill "
        "in details (like the title) that the user's description doesn't cover. "
        f"{USER_DESCRIPTION_GUIDANCE}\n\n"
        f"User's description:\n{user_prompt}"
    )


@_only_own_tags
def extract_recipe_from_prompt(text, existing_tags=None):
    """
    Turns a casual, typed-out description ("add 1 egg and 4 cups of flour
    and mix together, then bake") into the same structured recipe shape
    the photo/URL extractors return, ready for review.
    """
    prompt = build_extraction_prompt(existing_tags)
    content = (
        f"{prompt}\n\n"
        "The user typed this description of a recipe in their own words. "
        f"{USER_DESCRIPTION_GUIDANCE} "
        "If they did not give a title, make up a short, plain one that fits.\n\n"
        f"Description:\n{text}"
    )
    yield _status('Writing up your recipe...')
    return (yield from _stream_claude_recipe(content))


# ---------- tiktok ----------
def is_tiktok_url(url):
    return 'tiktok.com' in urlparse(url).netloc.lower()


def fetch_tiktok_info(url):
    """
    Metadata only (caption, thumbnail URL, canonical webpage URL) — fast,
    no video download. Used at extraction/preview time.
    """
    with yt_dlp.YoutubeDL({'quiet': True, 'skip_download': True, 'noplaylist': True}) as ydl:
        return ydl.extract_info(url, download=False)


WHISPER_URL = 'https://api.openai.com/v1/audio/transcriptions'
WHISPER_MAX_BYTES = 25 * 1024 * 1024  # OpenAI's upload limit


def transcribe_tiktok_audio(url, info=None):
    """
    Best-effort: downloads the TikTok and sends it to OpenAI Whisper so
    recipes that are only spoken out loud (not in the caption) can still be
    extracted. Whisper accepts the mp4 directly, so no audio conversion is
    needed. Pass info (from fetch_tiktok_info) to skip looking the video up
    again. Returns the transcript text, or '' if there's no OPENAI_API_KEY,
    the video is too big, or anything fails — the import then falls back to
    caption-only.
    """
    if not settings.OPENAI_API_KEY:
        return ''
    try:
        video_bytes = _download_small_tiktok(info) or download_tiktok_video(url)
        if len(video_bytes) > WHISPER_MAX_BYTES:
            logger.warning('TikTok video too large to transcribe (%d bytes): %s', len(video_bytes), url)
            return ''
        response = requests.post(
            WHISPER_URL,
            headers={'Authorization': f'Bearer {settings.OPENAI_API_KEY}'},
            files={'file': ('tiktok.mp4', video_bytes, 'video/mp4')},
            data={'model': 'whisper-1', 'response_format': 'text'},
            timeout=120,
        )
        response.raise_for_status()
        return response.text.strip()
    except Exception as e:
        logger.warning('Could not transcribe TikTok audio for %s: %s', url, e)
        return ''


def _smallest_format_id(info):
    """
    The smallest version of the video that has both picture and sound. The
    audio-only formats are skipped on purpose: they're the background song,
    not what the person is saying.
    """
    formats = [
        f for f in info.get('formats') or []
        if f.get('ext') == 'mp4' and f.get('filesize')
        and f.get('vcodec') not in (None, 'none') and f.get('acodec') not in (None, 'none')
    ]
    return min(formats, key=lambda f: f['filesize'])['format_id'] if formats else None


def _download_small_tiktok(info):
    """
    Downloads the smallest version using already-fetched metadata, for
    transcription only (the saved video stays full quality). Returns None if
    that isn't possible, so the caller can do a normal download instead.
    """
    format_id = _smallest_format_id(info or {})
    if not format_id:
        return None
    try:
        with tempfile.TemporaryDirectory() as tmp_dir:
            ydl_opts = {
                'quiet': True, 'noprogress': True, 'noplaylist': True,
                'outtmpl': os.path.join(tmp_dir, 'video.%(ext)s'), 'format': format_id,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                downloaded = ydl.process_ie_result(dict(info), download=True)
                with open(ydl.prepare_filename(downloaded), 'rb') as f:
                    return f.read()
    except Exception as e:
        logger.warning('Could not download the small TikTok version, using the full one: %s', e)
        return None


def download_tiktok_video(url):
    """
    Full video download via yt-dlp, returns the raw bytes. Called at save
    time to attach the video, and at preview time for transcription —
    re-derives everything from the stable page URL rather than trying to
    carry a short-lived CDN URL across requests.
    """
    with tempfile.TemporaryDirectory() as tmp_dir:
        outtmpl = os.path.join(tmp_dir, 'video.%(ext)s')
        ydl_opts = {'quiet': True, 'outtmpl': outtmpl, 'noplaylist': True, 'format': 'mp4/best'}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            video_path = ydl.prepare_filename(info)
            with open(video_path, 'rb') as f:
                return f.read()


def copy_recipe_for_user(original, owner):
    """
    Clones a recipe verbatim for a new owner — the "Save to your cookbook"
    flow, and demo-account seeding. saved_from marks it as a copy so it's
    excluded from the combined Browse list (otherwise it'd show up twice,
    once for each owner).
    """
    copy = Recipe.objects.create(
        owner=owner,
        title=original.title,
        image=original.image,
        video=original.video,
        source_url=original.source_url,
        steps=original.steps,
        recipe_type=original.recipe_type,
        is_meal_preppable=original.is_meal_preppable,
        saved_from=original,
    )

    for ingredient in original.ingredients.all():
        Ingredient.objects.create(
            recipe=copy,
            name=ingredient.name,
            amount=ingredient.amount,
            unit=ingredient.unit,
            notes=ingredient.notes,
        )

    original_tags = {tag.name.lower() for tag in original.tags.all()}
    copy.tags.set([tag for tag in owner.tags.all() if tag.name.lower() in original_tags])
    return copy


def apply_tiktok_media(recipe, url, set_image=True):
    """
    Best-effort: fetches a TikTok video's thumbnail and full video and
    attaches them as recipe.image / recipe.video, overwriting whatever
    photo the recipe already had (uploaded, extracted, or otherwise) — a
    linked TikTok is meant to become the recipe's photo. Pass
    set_image=False to keep the recipe's photo as-is (e.g. the user
    explicitly picked their own) and only attach the video. Failures on
    either piece are swallowed, since a fetch failing shouldn't block the
    rest of the recipe from saving. Caller is responsible for recipe.save().
    """
    try:
        info = fetch_tiktok_info(url)
        thumbnail_url = info.get('thumbnail')
        if set_image and thumbnail_url:
            img_response = requests.get(thumbnail_url, headers=HEADERS, timeout=10)
            img_response.raise_for_status()
            recipe.image.save('thumbnail.jpg', ContentFile(img_response.content), save=False)
    except Exception as e:
        logger.warning('Could not fetch TikTok thumbnail for %s: %s', url, e)

    try:
        video_bytes = download_tiktok_video(url)
        recipe.video.save('tiktok.mp4', ContentFile(video_bytes), save=False)
    except Exception as e:
        logger.warning('Could not download TikTok video for %s: %s', url, e)


def _has_ingredients_and_steps(result):
    has_ingredients = any((i.get('name') or '').strip() for i in result.get('ingredients') or [])
    return has_ingredients and bool((result.get('steps') or '').strip())


def _extract_tiktok_text(caption, transcript, existing_tags, user_prompt):
    """
    One extraction pass over a TikTok's caption, plus its transcript if given.
    Returns None if the model didn't come back with usable JSON.
    """
    prompt = build_extraction_prompt(existing_tags)
    source_text = f"Here is a TikTok video's caption:\n\n{caption}"
    if transcript:
        source_text += (
            "\n\nHere is an automatic transcript of what is said out loud in the video. "
            "Use it together with the caption to find the ingredients and steps "
            "(the caption wins if they disagree). It's speech, so ignore chit-chat "
            "and turn the spoken instructions into clear steps, but do not add "
            "anything that isn't said or shown in the caption.\n\n"
            f"Transcript:\n{transcript}"
        )
    content = _with_user_description(f"{prompt}\n\n{source_text}", user_prompt)
    try:
        return (yield from _stream_claude_recipe(content))
    except ValueError:
        # A blank/near-empty/non-recipe caption occasionally makes the model
        # break format entirely (explaining itself instead of returning
        # JSON) rather than cleanly returning the empty-but-valid schema it
        # usually does — either way this just means "no recipe here", not a
        # real failure.
        return None


def _combine_passes(first, second):
    combined = {**first, **{field: value for field, value in second.items() if value}}
    if first.get('ingredients') and 'steps' not in second:
        combined['ingredients'] = first['ingredients']
    if first.get('steps'):
        combined['steps'] = first['steps']
    return combined


@_only_own_tags
def extract_recipe_from_tiktok(url, existing_tags=None, user_prompt=None):
    """
    Tries the video's caption (and anything the user typed) first. Only if
    that doesn't give both ingredients and steps does it download and
    transcribe the video, since that's slow, and extract again from the
    caption and transcript together. If neither contains a recipe, this just
    comes back mostly empty — the user types it up manually and the
    video/thumbnail/source still get attached normally.
    """
    yield _status('Finding the video...')
    info = fetch_tiktok_info(url)
    image_url = info.get('thumbnail')
    source_url = info.get('webpage_url') or url
    yield _partial({'image_url': image_url, 'source_url': source_url})
    caption = (info.get('description') or '').strip()

    result = None
    if caption or user_prompt:
        yield _status('Reading the caption...')
        result = yield from _extract_tiktok_text(caption, '', existing_tags, user_prompt)

    if not result or not _has_ingredients_and_steps(result):
        if result:
            yield _partial(result)
        yield _status('Listening to the video...')
        transcript = transcribe_tiktok_audio(url, info)
        if transcript:
            yield _status('Writing up what was said...')
            second = None
            events = _extract_tiktok_text(caption, transcript, existing_tags, user_prompt)
            while True:
                try:
                    event = next(events)
                except StopIteration as done:
                    second = done.value
                    break
                yield _partial(_combine_passes(result or {}, event['recipe']))
            # Keep whatever the caption gave us if the second pass fails.
            result = second or result

    if not result:
        result = {'title': None, 'recipe_type': 'other', 'steps': '', 'ingredients': [], 'tags': []}

    result['image_url'] = image_url  # reuses the existing image-from-URL download path
    result['source_url'] = source_url

    return result


def fetch_json_ld_recipe(url):
    """
    Fetches the page and looks ONLY for schema.org Recipe data embedded in
    JSON-LD script tags. Returns the raw recipe dict if found, else None.
    Does not attempt any text scraping.
    """
    response = requests.get(url, headers=HEADERS, timeout=10)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, 'html.parser')

    scripts = soup.find_all('script', type='application/ld+json')

    for script in scripts:
        try:
            data = json.loads(script.string)
        except (json.JSONDecodeError, TypeError):
            continue

        candidates = data if isinstance(data, list) else [data]
        if isinstance(data, dict) and '@graph' in data:
            candidates = data['@graph']

        for item in candidates:
            if not isinstance(item, dict):
                continue
            item_type = item.get('@type', '')
            types = item_type if isinstance(item_type, list) else [item_type]
            if 'Recipe' in types:
                return item

    return None


# The only parts of a site's recipe data the extraction uses. The rest
# (reviews, nutrition, author, video, image lists...) is just more to read.
JSON_LD_FIELDS = (
    'name', 'recipeIngredient', 'ingredients', 'recipeInstructions',
    'recipeCategory', 'recipeCuisine', 'keywords',
)


def _trim_instructions(value):
    """Drops per-step images/links, keeping step text and section names."""
    if isinstance(value, list):
        return [_trim_instructions(v) for v in value]
    if isinstance(value, dict):
        kept = {k: _trim_instructions(v) for k, v in value.items() if k in ('name', 'text', 'itemListElement')}
        return kept or value  # unfamiliar shape: leave it alone
    return value


def trim_json_ld_recipe(recipe):
    trimmed = {k: recipe[k] for k in JSON_LD_FIELDS if recipe.get(k)}
    has_ingredients = 'recipeIngredient' in trimmed or 'ingredients' in trimmed
    if not has_ingredients or 'recipeInstructions' not in trimmed:
        return recipe  # something's in an unusual place, so send everything
    trimmed['recipeInstructions'] = _trim_instructions(trimmed['recipeInstructions'])
    return trimmed


def fetch_page_text(url):
    """
    Fetches the page and returns cleaned, visible text only.
    Does not look for JSON-LD data.
    """
    response = requests.get(url, headers=HEADERS, timeout=10)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, 'html.parser')

    for tag in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'iframe', 'noscript']):
        tag.decompose()

    noise_keywords = ['comment', 'sidebar', 'related', 'advertisement', 'social-share', 'newsletter']
    for tag in soup.find_all(class_=lambda c: c and any(kw in c.lower() for kw in noise_keywords)):
        tag.decompose()

    return soup.get_text(separator='\n', strip=True)


def extract_image_url(recipe_json_ld):
    """
    Pulls the image URL out of JSON-LD recipe data.
    The 'image' field varies in shape across sites: can be a plain string,
    a list of strings/objects, or a single object with a 'url' key.
    """
    image_field = recipe_json_ld.get('image')
    if not image_field:
        return None

    if isinstance(image_field, str):
        return image_field

    if isinstance(image_field, list) and image_field:
        first = image_field[0]
        if isinstance(first, str):
            return first
        if isinstance(first, dict):
            return first.get('url')

    if isinstance(image_field, dict):
        return image_field.get('url')

    return None