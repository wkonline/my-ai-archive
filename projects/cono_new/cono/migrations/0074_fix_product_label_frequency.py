"""按型号代码修正产品铭牌库的电源频率。

型号中的 PD20 / SD20 / MD20 段表示 20kHz，PD50 表示 50kHz，
PD10 / SD10 表示 10kHz。只更新能识别出频率的型号。
"""
from django.db import migrations

from cono.tools.product_label import sync_product_label_frequencies


def fix_frequency(apps, schema_editor):
    ProductLabel = apps.get_model('cono', 'ProductLabel')
    updated = sync_product_label_frequencies(ProductLabel)
    if updated:
        print('产品铭牌电源频率修正：{} 条'.format(updated))


class Migration(migrations.Migration):

    dependencies = [
        ('cono', '0073_move_cable_set_count'),
    ]

    operations = [
        migrations.RunPython(fix_frequency, migrations.RunPython.noop),
    ]
