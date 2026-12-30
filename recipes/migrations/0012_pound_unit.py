from django.db import migrations, models

UNIT_CHOICES = [
    ('tsp', 'Teaspoon'),
    ('tbsp', 'Tablespoon'),
    ('cup', 'Cup'),
    ('fl_oz', 'Fluid Ounce'),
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


class Migration(migrations.Migration):

    dependencies = [
        ('recipes', '0009_accountrequest'),
    ]

    operations = [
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
