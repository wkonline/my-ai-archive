from django.db import migrations


def move_database_menu(apps, schema_editor):
    MenuColumn = apps.get_model('core', 'MenuColumn')
    old = MenuColumn.objects.filter(path='/backup').first()
    if not old:
        return
    if MenuColumn.objects.filter(path='/database').exists():
        old.delete()
        return
    old.path = '/database'
    old.title = '数据库管理'
    old.parent_path = 'group:system'
    old.sort = 70
    old.save(update_fields=['path', 'title', 'parent_path', 'sort'])


def restore_database_menu(apps, schema_editor):
    MenuColumn = apps.get_model('core', 'MenuColumn')
    MenuColumn.objects.filter(path='/database').update(
        path='/backup', title='数据备份', parent_path='group:system', sort=70)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0008_project_nameplate_power_frequency'),
    ]

    operations = [
        migrations.RunPython(move_database_menu, restore_database_menu),
    ]
