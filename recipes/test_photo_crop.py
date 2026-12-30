import json
import tempfile
from io import BytesIO

from django.contrib.auth.models import User
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from PIL import Image
from rest_framework.test import APITestCase

from .models import Recipe

RIGHT_HALF = {'x': 0.5, 'y': 0, 'width': 0.5, 'height': 1, 'aspectRatio': 1}
FIELDS = {'title': 'Eggs', 'steps': 'Boil', 'recipe_type': 'other'}


def photo_bytes(image_format='JPEG', mode='RGB', orientation=None):
    image = Image.new(mode, (200, 100), 'red')
    image.paste(Image.new(mode, (100, 100), 'blue'), (100, 0))
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    output = BytesIO()
    image.save(output, image_format, exif=exif)
    return output.getvalue()


class PhotoCropTests(APITestCase):
    def setUp(self):
        media = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.user = User.objects.create_user('cook')
        self.client.force_authenticate(self.user)

    def make_recipe(self, content=None, owner=None):
        recipe = Recipe.objects.create(owner=owner or self.user, title='Eggs')
        recipe.image.save('eggs.jpg', ContentFile(content or photo_bytes()))
        return recipe

    def update(self, recipe, crop):
        data = {**FIELDS, 'ingredients': [], 'image_crop': crop}
        return self.client.patch(f'/api/recipes/{recipe.pk}/update/', data, format='json')

    def upload(self, url, method, content, crop):
        data = {
            **FIELDS, 'ingredients': '[]', 'tag_names': '[]', 'image_crop': json.dumps(crop),
            'image_file': SimpleUploadedFile('new.jpg', content),
        }
        return method(url, data, format='multipart')

    def assertBlue(self, recipe, size=(100, 100)):
        recipe.refresh_from_db()
        with recipe.image.open('rb') as photo:
            image = Image.open(photo).convert('RGB')
        self.assertEqual(image.size, size)
        red, _, blue = image.getpixel((size[0] // 2, size[1] // 2))
        self.assertGreater(blue, 200)
        self.assertLess(red, 50)

    def test_crops_the_saved_photo(self):
        recipe = self.make_recipe()
        self.assertEqual(self.update(recipe, RIGHT_HALF).status_code, 200)
        self.assertBlue(recipe)

    def test_crops_a_new_upload_while_editing(self):
        recipe = self.make_recipe()
        response = self.upload(f'/api/recipes/{recipe.pk}/update/', self.client.patch, photo_bytes('PNG', 'RGBA'), RIGHT_HALF)
        self.assertEqual(response.status_code, 200)
        self.assertBlue(recipe)

    def test_crops_a_photo_on_a_new_recipe(self):
        response = self.upload('/api/recipes/save/', self.client.post, photo_bytes(), RIGHT_HALF)
        self.assertEqual(response.status_code, 201)
        self.assertBlue(Recipe.objects.get())

    def test_crops_the_photo_as_it_looks_when_rotated(self):
        recipe = self.make_recipe(photo_bytes(orientation=6))
        self.update(recipe, {'x': 0, 'y': 0.5, 'width': 1, 'height': 0.5})
        self.assertBlue(recipe)

    def test_cropping_a_copy_leaves_the_original_alone(self):
        original = self.make_recipe(owner=User.objects.create_user('aunt'))
        data = {**FIELDS, 'ingredients': [], 'saved_from': original.pk, 'image_crop': RIGHT_HALF}
        self.assertEqual(self.client.post('/api/recipes/save/', data, format='json').status_code, 201)
        self.assertBlue(self.user.recipes.get())
        original.refresh_from_db()
        with original.image.open('rb') as photo:
            self.assertEqual(Image.open(photo).size, (200, 100))

    def test_rejects_an_invalid_crop(self):
        recipe = self.make_recipe()
        name = recipe.image.name
        for crop in ('nope', {'x': 0}, {**RIGHT_HALF, 'width': 2}, {**RIGHT_HALF, 'width': 0}, {**RIGHT_HALF, 'x': 'nan'}):
            with self.subTest(crop=crop):
                self.assertEqual(self.update(recipe, crop).status_code, 400)
        recipe.refresh_from_db()
        self.assertEqual(recipe.image.name, name)

    def test_an_unreadable_photo_saves_nothing(self):
        response = self.upload('/api/recipes/save/', self.client.post, b'not a photo', RIGHT_HALF)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Recipe.objects.exists())
