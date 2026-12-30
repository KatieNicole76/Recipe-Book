from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from .demo_recipes import DEMO_RECIPE_TITLES
from .models import Recipe


class DemoLoginTests(TestCase):
    def start_demo(self):
        client = APIClient()
        response = client.post('/api/demo-login/')
        self.assertEqual(response.status_code, 201)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['access']}")
        return client, User.objects.get(username=response.json()['username'])

    def test_new_demo_has_tagged_recipes(self):
        client, _ = self.start_demo()
        recipes = client.get('/api/recipes/').json()
        self.assertCountEqual([recipe['title'] for recipe in recipes], DEMO_RECIPE_TITLES)
        for recipe in recipes:
            self.assertTrue(recipe['tags'])
            self.assertTrue(recipe['ingredients'])
            self.assertIn('\n', recipe['steps'])

    def test_browse_hides_starter_recipes_but_shows_added_ones(self):
        _, other_guest = self.start_demo()
        Recipe.objects.create(owner=other_guest, title='Guest Chili', steps='Cook.')
        client, _ = self.start_demo()
        titles = [recipe['title'] for recipe in client.get('/api/recipes/browse/').json()]
        self.assertEqual(titles, ['Guest Chili'])

    def test_real_users_still_see_family_recipes_with_starter_titles(self):
        self.start_demo()
        family = User.objects.create_user('family')
        Recipe.objects.create(owner=family, title=DEMO_RECIPE_TITLES[0], steps='Cook.')
        client = APIClient()
        client.force_authenticate(User.objects.create_user('real'))
        recipes = client.get('/api/recipes/browse/').json()
        self.assertEqual([recipe['owner'] for recipe in recipes], ['family'])
