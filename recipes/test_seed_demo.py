from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APIClient

from .demo import TEMPLATE_RECIPES_TO_COPY, provision_demo_account
from .demo_recipes import DEMO_RECIPES
from .models import Recipe

TITLES = {recipe['title'] for recipes in DEMO_RECIPES.values() for recipe in recipes}


def seed():
    call_command('seed_demo', stdout=StringIO())


def browse_titles(user):
    client = APIClient()
    client.force_authenticate(user)
    return {recipe['title'] for recipe in client.get('/api/recipes/browse/').json()}


class SeedDemoTests(TestCase):
    def test_guest_gets_tagged_recipes_and_can_browse_the_rest(self):
        seed()
        guest = provision_demo_account()
        self.assertEqual(guest.recipes.count(), TEMPLATE_RECIPES_TO_COPY)
        for recipe in guest.recipes.all():
            self.assertTrue(recipe.tags.exists())
            self.assertTrue(recipe.ingredients.exists())
        self.assertEqual(browse_titles(guest), TITLES)

    def test_real_users_do_not_see_demo_recipes(self):
        seed()
        self.assertEqual(browse_titles(User.objects.create_user('real')), set())

    def test_running_twice_adds_nothing(self):
        seed()
        seed()
        self.assertEqual(Recipe.objects.count(), len(TITLES))

    def test_refuses_to_take_over_a_real_account(self):
        User.objects.create_user('sam_demo')
        with self.assertRaises(CommandError):
            seed()
        self.assertFalse(Recipe.objects.exists())
