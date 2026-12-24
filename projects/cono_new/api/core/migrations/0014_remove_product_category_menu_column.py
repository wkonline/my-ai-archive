from django.db import migrations


def remove_product_category_column(apps, schema_editor):
    MenuColumn = apps.get_model('core', 'MenuColumn')
    MenuColumn.objects.filter(path='/product-category').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0013_apicredential_allowed_ips_and_more'),
    ]

    operations = [
        migrations.RunPython(
            remove_product_category_column, migrations.RunPython.noop),
    ]
