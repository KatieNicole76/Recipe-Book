import base64
import json
import logging
import os
import tempfile
import requests
import anthropic
import yt_dlp
from urllib.parse import urlparse, urljoin
from django.conf import settings
from django.core.files.base import ContentFile
from bs4 import BeautifulSoup

from .models import IngredientCategory, Recipe, Ingredient

logger = logging.getLogger(__name__)

client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

UNIT_OPTIONS = ['tsp', 'tbsp', 'cup', 'fl_oz', 'g', 'oz', 'pinch', 'piece', 'can', 'package', 'whole', '']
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
    """
    Builds the extraction prompt, optionally including the user's existing
    tag vocabulary so Claude prefers reusing tags ("one-pot") instead of
    inventing near-duplicates ("one pot meal") on every new recipe.
    """
    existing_tags = existing_tags or []

    if existing_tags:
        tag_guidance = (
            f"This user already has these tags in their collection: {existing_tags}. "
            "Prefer reusing an existing tag over inventing a new, similar one "
            "(e.g. reuse \"one-pot\" rather than creating \"one pot meal\"). "
            "You may still add a genuinely new tag if nothing existing fits."
        )
    else:
        tag_guidance = (
            "This user has no existing tags yet, so choose sensible, common. " 
        )

    return f"""You are extracting a recipe. Return ONLY valid JSON, no other text, no markdown code fences.

Use this exact schema:
{{
  "title": string,
  "recipe_type": one of {RECIPE_TYPE_OPTIONS},
  "steps": string (one per line, do not number the steps, when it mentions an ingredient,
    use the exact name and amount from the ingredients list. Show the amount as a fraction instead of a decimal.
    use the abbreviated unit from the ingredients list. If no amount is given, do not make one up.), if there are 
    no steps do not invent any, just return an empty string
  "ingredients": [
    {{
      "name": string,
      "amount": number or null,
      "unit": one of {UNIT_OPTIONS},
      "notes": string (e.g. "chopped", "diced", or empty string)
    }}
  ],
  "tags": array of up to 5 short capitalized strings describing the recipe
    (e.g. cuisine, main ingredient)
}}

Rules:
- If a field is illegible or missing, use null (or empty string for text fields) rather than guessing.
- For amount, convert fractions to decimals (e.g. "1 1/2" becomes 1.5). If no clear number, use null.
- For unit, pick the closest match from the allowed list. If none fit, attempt to convert to one that will. If you cannot, use "".
- Preserve the original step wording as closely as possible rather than paraphrasing.
- {tag_guidance}
- Keep tags short (1-3 words each), capitalized, and genuinely useful for filtering, don't pad the list just to reach 5." 
    "Do not make tags for specific ingredients EXCLUDING meats. (For example, Do not make a tag for carrots,
        but make one for chicken.) " 
    "Do not make tags for meal types (e.g. \"dinner\", \"lunch\", \"breakfast\"). " 
    "Do not make tags for dietary restrictions (e.g. \"gluten-free\", \"vegan\"). " 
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

    raw_text = response.content[0].text.strip()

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


def _capitalize_tags(result):
    """
    Ensures extracted tags are capitalized regardless of what the model
    actually returned, rather than relying solely on the prompt.
    """
    result['tags'] = [t.strip().capitalize() for t in result.get('tags') or [] if t.strip()]
    return result


# ---------- image extraction ----------
def extract_recipe_from_image(image_file, existing_tags=None):
    """
    image_file: a file-like object (e.g. from request.FILES) or raw bytes
    existing_tags: list of tag name strings already used by this user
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

    return _capitalize_tags(_call_claude_and_parse(content))


# ---------- url fetching ----------
def extract_recipe_from_url(url, existing_tags=None, user_prompt=None):
    """
    Tries structured JSON-LD data first (cheaper, cleaner). Falls back to
    scraped visible text if no structured data is found.
    existing_tags: list of tag name strings already used by this user
    """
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
        prompt_context = f"Here is structured recipe data from the page:\n\n{json.dumps(recipe_json_ld)}"
    else:
        page_text = fetch_page_text(url)[:15000]
        prompt_context = f"Here is the webpage content:\n\n{page_text}"

    prompt = build_extraction_prompt(existing_tags)
    content = _with_user_description(f"{prompt}\n\n{prompt_context}", user_prompt)
    result = _call_claude_and_parse(content)
    result['image_url'] = image_url  # attach separately, not part of the LLM's job

    return _capitalize_tags(result)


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
    return _capitalize_tags(_call_claude_and_parse(content))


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


def transcribe_tiktok_audio(url):
    """
    Best-effort: downloads the TikTok and sends it to OpenAI Whisper so
    recipes that are only spoken out loud (not in the caption) can still be
    extracted. Whisper accepts the mp4 directly, so no audio conversion is
    needed. Returns the transcript text, or '' if there's no OPENAI_API_KEY,
    the video is too big, or anything fails — the import then falls back to
    caption-only.
    """
    if not settings.OPENAI_API_KEY:
        return ''
    try:
        video_bytes = download_tiktok_video(url)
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

    copy.tags.set(original.tags.all())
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


def extract_recipe_from_tiktok(url, existing_tags=None, user_prompt=None):
    """
    Feeds the video's caption, plus a transcript of what's said in it (when
    OPENAI_API_KEY is set), into the same extraction pipeline used for
    photos/URLs. If neither contains a recipe, this just comes back mostly
    empty — the user types it up manually and the video/thumbnail/source
    still get attached normally.
    """
    info = fetch_tiktok_info(url)
    caption = info.get('description') or ''
    transcript = transcribe_tiktok_audio(url)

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
        result = _call_claude_and_parse(content)
    except ValueError:
        # A blank/near-empty/non-recipe caption occasionally makes the model
        # break format entirely (explaining itself instead of returning
        # JSON) rather than cleanly returning the empty-but-valid schema it
        # usually does — either way this just means "no recipe here", not a
        # real failure, so fall back to the same empty shape.
        result = {'title': None, 'recipe_type': 'other', 'steps': '', 'ingredients': [], 'tags': []}

    result['image_url'] = info.get('thumbnail')  # reuses the existing image-from-URL download path
    result['source_url'] = info.get('webpage_url') or url

    return _capitalize_tags(result)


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