from django.db import migrations


NEW_PERMISSIONS = [
    'quotation_list', 'quotation_add', 'quotation_edit', 'quotation_delete',
]

MENU_ITEM = {'title': '产品报价单', 'url': '/quotation/'}

# 销售、客户经理、售后服务都可能从售后记录转报价单。
TARGET_ROLES = ('saler', 'servicer', 'upkeeper')


def _grant(permissions):
    merged = set(permissions or [])
    merged.update(NEW_PERMISSIONS)
    return sorted(merged)


def _grant_menus(menus):
    items = list(menus or [])
    if not any(isinstance(m, dict) and m.get('title') == MENU_ITEM['title'] for m in items):
        items.append(dict(MENU_ITEM))
    return items


def grant_quotation_permissions(apps, schema_editor):
    AuthRole = apps.get_model('cono', 'AuthRole')
    AuthUserProfile = apps.get_model('cono', 'AuthUserProfile')

    for role in AuthRole.objects.filter(key__in=TARGET_ROLES):
        role.permissions = _grant(role.permissions)
        role.menus = _grant_menus(role.menus)
        role.save(update_fields=['permissions', 'menus'])

    profiles = AuthUserProfile.objects.select_related('user').filter(
        user__role__in=TARGET_ROLES)
    for profile in profiles:
        profile.extra_permissions = _grant(profile.extra_permissions)
        if profile.menu_customize:
            profile.menus = _grant_menus(profile.menus)
        profile.save(update_fields=['extra_permissions', 'menus'])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('cono', '0075_quotation_quotationitem'),
    ]

    operations = [
        migrations.RunPython(grant_quotation_permissions, noop),
    ]
