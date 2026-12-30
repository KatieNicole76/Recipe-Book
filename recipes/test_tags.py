from django.contrib.auth.models import User
from rest_framework.test import APITestCase

from .models import DemoAccount, Recipe, Tag


class DeleteTagTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create(username='owner')
        self.relative = User.objects.create(username='relative')
        self.tag = Tag.objects.create(name='Chicken')

    def recipe(self, owner, *tags):
        recipe = Recipe.objects.create(title='Soup', steps='Stir', owner=owner)
        recipe.tags.set(tags)
        return recipe

    def delete_as(self, user):
        self.client.force_authenticate(user)
        return self.client.delete(f'/api/recipes/tags/{self.tag.id}/').status_code

    def test_only_removes_the_tag_from_own_recipes(self):
        other_tag = Tag.objects.create(name='Quick')
        mine = [self.recipe(self.owner, self.tag, other_tag), self.recipe(self.owner, self.tag)]
        theirs = self.recipe(self.relative, self.tag)

        self.assertEqual(self.delete_as(self.owner), 204)

        self.assertEqual(list(mine[0].tags.all()), [other_tag])
        self.assertEqual(list(mine[1].tags.all()), [])
        self.assertEqual(list(theirs.tags.all()), [self.tag])

    def test_demo_visitor_cannot_delete_a_family_tag(self):
        visitor = User.objects.create(username='demo_visitor')
        DemoAccount.objects.create(user=visitor)
        family_recipe = self.recipe(self.owner, self.tag)

        self.assertEqual(self.delete_as(visitor), 404)
        self.assertEqual(list(family_recipe.tags.all()), [self.tag])

        self.recipe(visitor, self.tag)
        self.assertEqual(self.delete_as(visitor), 204)
        self.assertEqual(list(family_recipe.tags.all()), [self.tag])

    def test_tag_is_deleted_once_no_recipe_uses_it(self):
        self.recipe(self.owner, self.tag)
        self.assertEqual(self.delete_as(self.owner), 204)
        self.assertFalse(Tag.objects.filter(pk=self.tag.pk).exists())

    def test_login_is_required(self):
        self.recipe(self.owner, self.tag)
        self.assertEqual(self.delete_as(None), 401)
        self.assertTrue(Tag.objects.filter(pk=self.tag.pk).exists())
