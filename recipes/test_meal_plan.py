from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from .models import MealPlanEntry, Recipe

ADD_URL = '/api/recipes/meal-plan/add/'


class AddToMealPlanTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('member')
        self.recipe = Recipe.objects.create(owner=self.user, title='Pancakes')
        self.client.force_authenticate(self.user)

    def add(self, recipe=None, **extra):
        recipe_ids = [(recipe or self.recipe).id]
        return self.client.post(ADD_URL, {'recipe_ids': recipe_ids, **extra}, format='json')

    def test_adds_to_the_chosen_day(self):
        response = self.add(date='2027-01-08')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data[0]['date'], '2027-01-08')

    def test_stays_unplanned_without_a_date(self):
        for extra in ({}, {'date': None}):
            with self.subTest(extra=extra):
                response = self.add(**extra)
                self.assertEqual(response.status_code, 201)
                self.assertIsNone(response.data[0]['date'])

    def test_rejects_an_invalid_date(self):
        for date in ('soon', '2027-02-30', 5):
            with self.subTest(date=date):
                self.assertEqual(self.add(date=date).status_code, 400)
        self.assertFalse(MealPlanEntry.objects.exists())

    def test_ignores_recipes_owned_by_someone_else(self):
        other = Recipe.objects.create(owner=User.objects.create_user('other'), title='Soup')
        self.add(recipe=other, date='2027-01-08')
        self.assertFalse(MealPlanEntry.objects.exists())
