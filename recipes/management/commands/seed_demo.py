from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from recipes.demo_recipes import DEMO_RECIPES
from recipes.models import DemoAccount, Recipe
from recipes.serializers import RecipeSerializer


def _template_user(username):
    user = User.objects.filter(username=username).first()
    if user is None:
        user = User.objects.create_user(username=username)
        DemoAccount.objects.create(user=user, is_template=True)
    elif not DemoAccount.objects.filter(user=user, is_template=True).exists():
        raise CommandError(f"'{username}' already exists and is not a demo template account")
    return user


def _add_recipe(user, recipe):
    if Recipe.objects.filter(owner=user, title=recipe['title']).exists():
        return False
    serializer = RecipeSerializer(data={**recipe, 'steps': '\n'.join(recipe['steps'])})
    serializer.is_valid(raise_exception=True)
    serializer.save(owner=user)
    return True


class Command(BaseCommand):
    help = 'Creates demo template accounts with starter recipes and tags'

    @transaction.atomic
    def handle(self, *args, **options):
        added = 0
        for username, recipes in DEMO_RECIPES.items():
            user = _template_user(username)
            added += sum(_add_recipe(user, recipe) for recipe in recipes)
        self.stdout.write(self.style.SUCCESS(f'Added {added} demo recipes.'))
