import json
from decimal import Decimal
from importlib import import_module
from unittest import mock

from django.apps import apps
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from . import services
from .models import Ingredient, Recipe, ShoppingList
from .unit_conversion import convert_amount

POUND_OF_CHICKEN = {'name': 'chicken', 'amount': 1, 'unit': 'lb', 'notes': ''}
RECIPE = {
    'title': 'Roast chicken', 'recipe_type': 'dinner', 'ingredients': [POUND_OF_CHICKEN],
    'steps': 'Roast 1 lb chicken', 'tags': [],
}


class PoundConversionTests(SimpleTestCase):
    def test_pound_and_ounce(self):
        self.assertEqual(convert_amount(Decimal(1), 'lb', 'oz'), 16)
        self.assertEqual(convert_amount(Decimal(8), 'oz', 'lb'), Decimal('0.5'))

    def test_pound_to_gram(self):
        self.assertEqual(convert_amount(Decimal(2), 'lb', 'g'), Decimal('907.184'))

    def test_pound_does_not_convert_to_volume(self):
        self.assertIsNone(convert_amount(Decimal(1), 'lb', 'cup'))


class ExtractionUnitTests(SimpleTestCase):
    def test_extraction_offers_every_unit_a_recipe_can_store(self):
        self.assertEqual(services.UNIT_OPTIONS, [value for value, _ in Ingredient.UNIT_CHOICES])

    def test_prompt_keeps_pounds_as_pounds(self):
        prompt = services.build_extraction_prompt()
        self.assertIn(str(services.UNIT_OPTIONS), prompt)
        self.assertIn('"1 lb" is amount 1, unit "lb"', prompt)


    def test_prompt_turns_fluid_ounces_into_ounces(self):
        self.assertNotIn('fl_oz', services.UNIT_OPTIONS)
        self.assertIn('"8 fl oz" is amount 8, unit "oz"', services.build_extraction_prompt())


class FluidOunceMigrationTests(TestCase):
    def test_saved_fluid_ounces_become_ounces(self):
        user = User.objects.create_user('cook')
        recipe = Recipe.objects.create(owner=user, title='Punch')
        ingredient = Ingredient.objects.create(recipe=recipe, name='juice', amount=8, unit='fl_oz')
        item = ShoppingList.objects.create(owner=user, name='Party').items.create(name='juice', amount=4, unit='fl_oz')
        migration = import_module('recipes.migrations.0016_remove_meal_preppable_and_fluid_ounces')
        migration.use_ounces(apps, None)
        ingredient.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual((ingredient.amount, ingredient.unit), (8, 'oz'))
        self.assertEqual((item.amount, item.unit), (4, 'oz'))


class PoundApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('cook')
        self.api = APIClient()
        self.api.force_authenticate(self.user)
        self.list = ShoppingList.objects.create(owner=self.user, name='Groceries')
        categorize = mock.patch('recipes.views.get_shopping_item_category', return_value='meat_seafood')
        categorize.start()
        self.addCleanup(categorize.stop)

    def add(self, amount, unit):
        response = self.api.post(
            f'/api/recipes/shopping-lists/{self.list.pk}/add-ingredients/',
            {'ingredients': [{'name': 'Chicken', 'amount': amount, 'unit': unit}]}, format='json',
        )
        self.assertEqual(response.status_code, 200)
        return [(item['amount'], item['unit']) for item in response.json()['items']]

    def test_extracted_pound_is_saved_and_returned(self):
        reply = mock.MagicMock()
        reply.__enter__.return_value.text_stream = [json.dumps(RECIPE)]
        with mock.patch.object(services, 'client') as client:
            client.messages.stream.return_value = reply
            extracted = self.api.post(
                '/api/recipes/extract-prompt/', {'prompt': '1 lb chicken'}, format='json',
            ).json()
        self.assertEqual(extracted['ingredients'], [POUND_OF_CHICKEN])

        saved = self.api.post('/api/recipes/save/', {
            'title': extracted['title'], 'recipe_type': extracted['recipe_type'],
            'steps': extracted['steps'], 'ingredients': extracted['ingredients'], 'tag_names': [],
        }, format='json')
        self.assertEqual(saved.status_code, 201, saved.content)
        recipe = Recipe.objects.get(title='Roast chicken')
        ingredient = self.api.get(f'/api/recipes/{recipe.pk}/').json()['ingredients'][0]
        self.assertEqual((ingredient['amount'], ingredient['unit']), ('1.00', 'lb'))

    def test_pounds_add_up(self):
        self.add(1, 'lb')
        self.assertEqual(self.add(1.5, 'lb'), [('2.50', 'lb')])

    def test_ounces_merge_into_pounds(self):
        self.add(1, 'lb')
        self.assertEqual(self.add(8, 'oz'), [('1.50', 'lb')])

    def test_pounds_merge_into_ounces(self):
        self.add(8, 'oz')
        self.assertEqual(self.add(1, 'lb'), [('24.00', 'oz')])

    def test_pounds_stay_apart_from_cups(self):
        self.add(1, 'cup')
        self.assertCountEqual(self.add(1, 'lb'), [('1.00', 'cup'), ('1.00', 'lb')])
