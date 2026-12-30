from django.db import migrations, models

UNIT_CHOICES = [
    ('tsp', 'Teaspoon'),
    ('tbsp', 'Tablespoon'),
    ('cup', 'Cup'),
    ('g', 'Gram'),
    ('oz', 'Ounce'),
    ('lb', 'Pound'),
    ('pinch', 'Pinch'),
    ('piece', 'Piece'),
    ('can', 'Can'),
    ('package', 'Package'),
    ('whole', 'Whole'),
    ('', 'N/A'),
]


def use_ounces(apps, schema_editor):
    for model_name in ('Ingredient', 'ShoppingListItem'):
        apps.get_model('recipes', model_name).objects.filter(unit='fl_oz').update(unit='oz')


class Migration(migrations.Migration):

    dependencies = [
        ('recipes', '0015_tag_owner_required'),
    ]

    operations = [
        migrations.RemoveField(model_name='recipe', name='is_meal_preppable'),
        migrations.RunPython(use_ounces, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='ingredient',
            name='unit',
            field=models.CharField(blank=True, choices=UNIT_CHOICES, max_length=20),
        ),
        migrations.AlterField(
            model_name='shoppinglistitem',
            name='unit',
            field=models.CharField(blank=True, choices=UNIT_CHOICES, max_length=20),
        ),
    ]
