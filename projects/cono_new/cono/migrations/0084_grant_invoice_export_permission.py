from django.db import migrations


SOURCE_PERMISSION = 'invoice_list'
NEW_PERMISSION = 'invoice_download_excel'


def grant_invoice_export_permission(apps, schema_editor):
    AuthRole = apps.get_model('cono', 'AuthRole')
    AuthUserProfile = apps.get_model('cono', 'AuthUserProfile')

    for role in AuthRole.objects.all():
        permissions = set(role.permissions or [])
        if SOURCE_PERMISSION in permissions and NEW_PERMISSION not in permissions:
            permissions.add(NEW_PERMISSION)
            role.permissions = sorted(permissions)
            role.save(update_fields=['permissions'])

    for profile in AuthUserProfile.objects.all():
        permissions = set(profile.extra_permissions or [])
        if SOURCE_PERMISSION in permissions and NEW_PERMISSION not in permissions:
            permissions.add(NEW_PERMISSION)
            profile.extra_permissions = sorted(permissions)
            profile.save(update_fields=['extra_permissions'])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('cono', '0083_remove_product_delivery_customer'),
    ]

    operations = [
        migrations.RunPython(grant_invoice_export_permission, noop),
    ]
