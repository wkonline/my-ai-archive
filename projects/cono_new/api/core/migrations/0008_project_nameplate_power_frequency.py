from django.db import migrations, models


def copy_power_frequency_from_label(apps, schema_editor):
    ProjectNameplate = apps.get_model('core', 'ProjectNameplate')
    ProductLabel = apps.get_model('cono', 'ProductLabel')
    db_alias = schema_editor.connection.alias
    rows = ProjectNameplate.objects.using(db_alias).select_related('plan')
    for nameplate in rows.iterator():
        if not nameplate.plan_id or not nameplate.plan.product_id:
            continue
        label = ProductLabel.objects.using(db_alias).filter(
            product_id=nameplate.plan.product_id, is_delete=False,
        ).order_by('-id').first()
        if label is None:
            continue
        ProjectNameplate.objects.using(db_alias).filter(
            pk=nameplate.pk).update(
            power=label.power or '', frequency=label.frequency or '')


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0007_move_shipping_menu'),
    ]

    operations = [
        migrations.AddField(
            model_name='projectnameplate',
            name='power',
            field=models.CharField(
                blank=True, default='', max_length=20,
                verbose_name='电源功率(kW)'),
        ),
        migrations.AddField(
            model_name='projectnameplate',
            name='frequency',
            field=models.CharField(
                blank=True, default='', max_length=20,
                verbose_name='电源频率(kHz)'),
        ),
        migrations.RunPython(
            copy_power_frequency_from_label, migrations.RunPython.noop),
    ]
