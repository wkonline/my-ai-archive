from django.db import migrations


def move_shipping_menu(apps, schema_editor):
    MenuColumn = apps.get_model('core', 'MenuColumn')
    MenuColumn.objects.filter(path='/shipping-docs').update(
        parent_path='group:production', sort=60)
    MenuColumn.objects.filter(path='/product-label').update(
        parent_path='group:master', sort=25)
    MenuColumn.objects.filter(path='group:shipping').delete()


def restore_shipping_menu(apps, schema_editor):
    MenuColumn = apps.get_model('core', 'MenuColumn')
    MenuColumn.objects.get_or_create(
        path='group:shipping',
        defaults={
            'parent_path': '', 'title': '发货资料', 'sort': 25,
            'is_visible': True,
        })
    MenuColumn.objects.filter(path='/shipping-docs').update(
        parent_path='group:shipping', sort=10)
    MenuColumn.objects.filter(path='/product-label').update(
        parent_path='group:shipping', sort=20)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0006_project_nameplate'),
    ]

    operations = [
        migrations.RunPython(move_shipping_menu, restore_shipping_menu),
    ]
