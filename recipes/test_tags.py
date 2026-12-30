from django.contrib.auth.models import User
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from .demo import provision_demo_account
from .models import DemoAccount, Recipe, Tag

TAGS_URL = '/api/recipes/tags/'


def make_recipe(owner, *tag_names):
    recipe = Recipe.objects.create(owner=owner, title='Eggs', steps='Boil')
    for name in tag_names:
        recipe.tags.add(Tag.objects.get_or_create(owner=owner, name=name)[0])
    return recipe


def recipe_tags(recipe):
    return sorted(recipe.tags.values_list('name', flat=True))


class TagTests(TestCase):
    def setUp(self):
        self.cook = User.objects.create_user('cook')
        self.other = User.objects.create_user('other')
        self.api = APIClient()
        self.api.force_authenticate(self.cook)

    def test_add_and_list_unused_tag(self):
        self.other.tags.create(name='Private')
        response = self.api.post(TAGS_URL, {'name': '  Quick '}, format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual([tag['name'] for tag in self.api.get(TAGS_URL).json()], ['Quick'])

    def test_rejects_blank_and_duplicate_names(self):
        self.cook.tags.create(name='Quick')
        spicy = self.cook.tags.create(name='Spicy')
        for name in ('', '   ', 'quick'):
            with self.subTest(name):
                self.assertEqual(self.api.post(TAGS_URL, {'name': name}, format='json').status_code, 400)
        response = self.api.patch(f'{TAGS_URL}{spicy.pk}/', {'name': 'QUICK'}, format='json')
        self.assertEqual(response.json(), {'name': ['You already have a tag called "QUICK"']})

    def test_two_users_can_have_the_same_tag(self):
        self.other.tags.create(name='Quick')
        self.assertEqual(self.api.post(TAGS_URL, {'name': 'Quick'}, format='json').status_code, 201)

    def test_rename_shows_on_own_recipes_only(self):
        mine = make_recipe(self.cook, 'Quick')
        theirs = make_recipe(self.other, 'Quick')
        url = f'{TAGS_URL}{self.cook.tags.get().pk}/'
        for name in ('quick', 'Fast'):
            self.assertEqual(self.api.patch(url, {'name': name}, format='json').status_code, 200)
            self.assertEqual(self.api.get(f'/api/recipes/{mine.pk}/').json()['tags'], [name])
        self.assertEqual(recipe_tags(theirs), ['Quick'])

    def test_delete_removes_it_from_own_recipes_only(self):
        mine = make_recipe(self.cook, 'Quick', 'Spicy')
        theirs = make_recipe(self.other, 'Quick')
        self.assertEqual(self.api.delete(f'{TAGS_URL}{self.cook.tags.get(name="Quick").pk}/').status_code, 204)
        self.assertEqual(recipe_tags(mine), ['Spicy'])
        self.assertEqual(recipe_tags(theirs), ['Quick'])

    def test_cannot_change_someone_elses_tag(self):
        url = f'{TAGS_URL}{self.other.tags.create(name="Quick").pk}/'
        self.assertEqual(self.api.patch(url, {'name': 'Mine'}, format='json').status_code, 404)
        self.assertEqual(self.api.delete(url).status_code, 404)
        self.assertEqual(self.other.tags.get().name, 'Quick')

    def test_login_is_required(self):
        url = f'{TAGS_URL}{self.cook.tags.create(name="Quick").pk}/'
        self.api.force_authenticate(None)
        for response in (self.api.get(TAGS_URL), self.api.post(TAGS_URL, {'name': 'New'}), self.api.delete(url)):
            self.assertEqual(response.status_code, 401)
        self.assertEqual(self.cook.tags.get().name, 'Quick')

    def test_saving_a_recipe_uses_own_tags(self):
        quick = self.cook.tags.create(name='Quick')
        self.other.tags.create(name='New')
        data = {
            'title': 'Eggs', 'steps': 'Boil', 'recipe_type': 'other', 'is_meal_preppable': False,
            'ingredients': [], 'tag_names': ['quick', 'New'],
        }
        saved = self.api.post('/api/recipes/save/', data, format='json').json()
        self.assertEqual(sorted(saved['tags']), ['New', 'Quick'])
        updated = self.api.patch(f'/api/recipes/{saved["id"]}/update/', {**data, 'tag_names': ['quick']}, format='json')
        self.assertEqual(updated.json()['tags'], ['Quick'])
        self.assertEqual(Recipe.objects.get().tags.get(), quick)
        self.assertEqual(self.other.tags.count(), 1)

    def test_copying_a_recipe_keeps_only_tags_you_already_have(self):
        self.cook.tags.create(name='quick')
        original = make_recipe(self.other, 'Quick', 'Spicy')
        copy = self.api.post(f'/api/recipes/{original.pk}/save-copy/').json()
        self.assertEqual(copy['tags'], ['quick'])
        self.assertEqual(self.cook.tags.count(), 1)

    def test_demo_accounts_start_with_the_template_tags(self):
        DemoAccount.objects.create(user=self.other, is_template=True)
        make_recipe(self.other, 'Quick')
        demo = provision_demo_account()
        self.assertEqual(recipe_tags(demo.recipes.get()), ['Quick'])
        self.assertEqual(demo.tags.count(), 1)


class SplitTagsMigrationTests(TransactionTestCase):
    def migrate(self, name):
        executor = MigrationExecutor(connection)
        executor.migrate([('recipes', name)])
        return MigrationExecutor(connection).loader.project_state([('recipes', name)]).apps

    def tearDown(self):
        self.migrate('0015_tag_owner_required')

    def test_shared_tags_become_one_per_owner(self):
        old = self.migrate('0012_pound_unit')
        users = [old.get_model('auth', 'User').objects.create(username=name) for name in ('cook', 'other')]
        OldTag = old.get_model('recipes', 'Tag')
        upper, lower, _ = [OldTag.objects.create(name=name) for name in ('Quick', 'quick', 'Unused')]
        OldRecipe = old.get_model('recipes', 'Recipe')
        recipes = [OldRecipe.objects.create(owner=user, title='Eggs', steps='Boil') for user in (users[0], *users)]
        for recipe, tag in zip(recipes, (upper, lower, upper)):
            recipe.tags.add(tag)

        self.migrate('0015_tag_owner_required')
        self.assertEqual(
            sorted(Tag.objects.values_list('owner__username', 'name')), [('cook', 'Quick'), ('other', 'Quick')],
        )
        for recipe in Recipe.objects.all():
            self.assertEqual(recipe.tags.get().owner_id, recipe.owner_id)
