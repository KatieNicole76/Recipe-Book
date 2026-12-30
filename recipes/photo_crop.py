import json
import math
from io import BytesIO
from pathlib import PurePath

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

EXTENSIONS = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp'}
ROUNDING_ALLOWANCE = 0.001


class PhotoCropError(Exception):
    pass


def parse_crop(raw):
    if not raw:
        return None
    try:
        crop = json.loads(raw) if isinstance(raw, str) else raw
        x, y, width, height = (float(crop[key]) for key in ('x', 'y', 'width', 'height'))
    except (KeyError, TypeError, ValueError) as error:
        raise PhotoCropError('That crop is not valid') from error
    edges = (x, y, x + width, y + height)
    inside = all(math.isfinite(edge) and -ROUNDING_ALLOWANCE <= edge <= 1 + ROUNDING_ALLOWANCE for edge in edges)
    if not inside or width <= 0 or height <= 0:
        raise PhotoCropError('That crop is not valid')
    return edges


def crop_photo(recipe, edges):
    try:
        with recipe.image.open('rb') as photo:
            source = Image.open(BytesIO(photo.read()))
        image_format = source.format if source.format in EXTENSIONS else 'JPEG'
        color_profile = source.info.get('icc_profile')
        image = ImageOps.exif_transpose(source)
        left, top, right, bottom = (min(max(edge, 0), 1) for edge in edges)
        left_px, top_px = int(left * image.width), int(top * image.height)
        right_px = max(round(right * image.width), left_px + 1)
        bottom_px = max(round(bottom * image.height), top_px + 1)
        cropped = image.crop((left_px, top_px, right_px, bottom_px))
        if image_format == 'JPEG' and cropped.mode not in ('RGB', 'L', 'CMYK'):
            cropped = cropped.convert('RGB')
        output = BytesIO()
        cropped.save(output, image_format, quality=90, icc_profile=color_profile)
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise PhotoCropError('Could not crop that photo') from error
    name = PurePath(recipe.image.name).stem[:40] + EXTENSIONS[image_format]
    recipe.image.save(name, ContentFile(output.getvalue()), save=False)
