from django.db import migrations, models


POWER_CATEGORY_NAMES = ('感应加热电源', '感应斩波电源')
DEFAULT_UNIT = 'Pic'
POWER_UNIT = '台'


def fill_product_units(apps, schema_editor):
    Product = apps.get_model('cono', 'Product')
    Product.objects.filter(
        productcategory__name__in=POWER_CATEGORY_NAMES,
    ).update(unit=POWER_UNIT)
    Product.objects.exclude(
        productcategory__name__in=POWER_CATEGORY_NAMES,
    ).update(unit=DEFAULT_UNIT)


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('cono', '0084_grant_invoice_export_permission'),
    ]

    operations = [
        migrations.AddField(
            model_name='product',
            name='unit',
            field=models.CharField(
                blank=True, default='', max_length=16, verbose_name='单位'),
        ),
        migrations.RunPython(fill_product_units, noop),
    ]
