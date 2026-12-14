"""把铭牌标牌参数汇总写入产品铭牌库。

只匹配产品管理里已存在的型号；找不到型号的记录跳过，不自动创建产品。
已有铭牌按最新一条更新，没有铭牌则新建。
"""
from django.db import migrations


LABEL_FIELDS = [
    'power', 'frequency', 'sup_capacity', 'sup_voltage', 'sup_frequency',
    'sup_current', 'max_in_temp', 'max_pressure', 'min_flow', 'min_pressure',
]

# Excel 中部分空单元格被写成了单位，导入时按空值处理。
UNIT_MARKERS = {'℃', 'MPa', 'L/min'}

LABELS = [
    ('CNI75PD20CC02', '75', '50', '65', '380', '50', '150', '35', '0.4', '64', '0.25'),
    ('CNI200PD50CL06', '200', '50', '260', '3*380', '50', '400', '35', '0.6', '60', '0.15'),
    ('CNI100PD50CL05', '100', '50', '130', '3*380', '50', '200', '35', '0.6', '40', '0.15'),
    ('CNI100PD50CL06', '100', '50', '130', '3*380', '50', '200', '35', '0.6', '40', '0.15'),
    ('CNI250PD20PH08', '250', '50', '330', '3*380', '50', '500', '35', '0.6', '70', '0.15'),
    ('CNI250PD20PH13', '250', '50', '330', '3*380', '50', '500', '35', '0.6', '70', '0.15'),
    ('CNI50SD20-ACE', '50', '50', '100', '3*380', '50', '150', '', '', '', ''),
    ('CNI80SD20IR03', '80', '20', '100', '3*380', '20', '150', '', '', '', ''),
    ('CNI12-35PD50C', '12-35', '50', '700', '3*380', '50', '1000', '35', '0.6', '140', '0.15'),
    ('CNI2-30/60MD20CC03', '30/60', '50', '120', '380', '50', '152', '35', '0.6', '60', '0.4'),
    ('CNI500PD20PH05', '500', '50', '700', '3*380', '50', '1000', '35', '0.6', '110', '0.15'),
    ('CNI300PD20PH13', '300', '50', '400', '3*380', '50', '600', '35', '0.6', '80', '0.15'),
    ('CNI500PD20PH13', '500', '50', '700', '3*380', '50', '1000', '35', '0.6', '110', '0.15'),
    ('CNI400PD50CL05', '400', '50', '500', '3*380', '50', '800', '35', '0.6', '90', '0.15'),
    ('CNI200PD20PH13', '200', '50', '260', '3*380', '50', '400', '35', '0.6', '60', '0.15'),
    ('CNI300PD50CL05', '400', '50', '500', '3*380', '50', '800', '35', '0.6', '90', '0.15'),
    ('IP120kW*1N', '120', '50', '150', '3*380/3*480', '50', '400', '30', '0.5', '41', '0.3'),
    ('CNI80SD10PP01', '1-25', '20', '100', '3*380', '20', '150', '', '', '', ''),
    ('CNI250PD20PH01', '250', '50', '330', '3*380', '50', '500', '35', '0.6', '70', '0.15'),
    ('CNI300PD20PH15', '300', '50', '400', '3*380', '50', '600', '35', '0.6', '80', '0.15'),
    ('CNI2-30/60MD20CC02', '30/60', '50', '120', '380', '50', '152', '30', '0.6', '60', '0.4'),
    ('CNI1200PD10PH02', '1200', '50', '1400', '3*380', '50', '2000', '35', '0.6', '150', '0.15'),
    ('IP120kW*2N', '2*120', '50', '310', '3*380/3*480', '50', '400', '30', '0.5', '41', '0.3'),
]


def _clean(value):
    return '' if value in UNIT_MARKERS else value


def seed_product_labels(apps, schema_editor):
    Product = apps.get_model('cono', 'Product')
    ProductLabel = apps.get_model('cono', 'ProductLabel')

    created = updated = 0
    skipped = []
    for row in LABELS:
        model = row[0].strip()
        product = Product.objects.filter(model=model).first()
        if product is None:
            product = Product.objects.filter(model__iexact=model).first()
        if product is None:
            skipped.append(model)
            continue

        defaults = {
            field: _clean(value)
            for field, value in zip(LABEL_FIELDS, row[1:])
        }
        label = ProductLabel.objects.filter(
            product_id=product.id).order_by('-update_time', '-id').first()
        if label is None:
            ProductLabel.objects.create(product_id=product.id, **defaults)
            created += 1
        else:
            for field, value in defaults.items():
                setattr(label, field, value)
            label.save()
            updated += 1

    print('产品铭牌导入完成：新增 {}，更新 {}，跳过未匹配型号 {}'.format(
        created, updated, len(skipped)))
    if skipped:
        print('产品管理中未找到以下型号：{}'.format('、'.join(skipped)))


class Migration(migrations.Migration):

    dependencies = [
        ('cono', '0064_seed_power_model_base'),
    ]

    operations = [
        migrations.RunPython(seed_product_labels, migrations.RunPython.noop),
    ]
