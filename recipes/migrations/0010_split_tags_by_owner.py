from django.db import migrations


def split_tags_by_owner(apps, schema_editor):
    Tag = apps.get_model('recipes', 'Tag')
    owned_tags = {}
    for shared_tag in Tag.objects.filter(owner=None).order_by('pk'):
        for recipe in shared_tag.recipes.all():
            key = (recipe.owner_id, shared_tag.name.lower())
            if key not in owned_tags:
                owned_tags[key] = Tag.objects.create(owner_id=recipe.owner_id, name=shared_tag.name)
            recipe.tags.add(owned_tags[key])
        shared_tag.delete()


class Migration(migrations.Migration):

    dependencies = [
        ('recipes', '0009_tag_owner'),
    ]

    operations = [
        migrations.RunPython(split_tags_by_owner, migrations.RunPython.noop),
    ]
