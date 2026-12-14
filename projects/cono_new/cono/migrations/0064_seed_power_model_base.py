"""把电源型号规则配置的基础参数和默认规则写入数据库。

数据与 seed_power_model 命令保持一致；迁移执行后新库无需再手工初始化。
使用 get_or_create，已有配置不会被覆盖。
"""
import re

from django.db import migrations


POWER_TYPES = [
    ('IGBT电源', 'I', 'IGBT逆变电源', 1),
    ('MOSFET电源', 'M', 'MOSFET电源', 2),
    ('可控硅电源', 'T', '可控硅电源', 3),
]

MULTI_RULE = {
    'name': '一拖多',
    'code_format': '{count}-',
    'min_count': 1,
    'max_count': 99,
    'digit_length': 0,
    'padding_char': '',
    'omit_when_one': True,
    'sort': 1,
}

RATINGS = [
    ('100', '100', 'kW', True, 1),
    ('150', '150', 'kW', True, 2),
    ('200', '200', 'kW', True, 3),
]

TOPOLOGIES = [
    ('并联结构', 'P', '并联谐振结构', 1),
    ('串联结构', 'S', '串联谐振结构', 2),
    ('多区/多频结构', 'M', '多区或多频结构', 3),
    ('直流结构', 'D', '直流结构', 4),
    ('射频结构', 'R', '射频结构', 5),
]

CONTROL_MODES = [
    ('模拟控制', 'A', '模拟控制', 1),
    ('数字控制', 'D', '数字控制', 2),
]

OUTPUT_PARAMETERS = [
    ('frequency', '最高工作频率', 'kHz', '交流输出频率', 1),
    ('current', '最大输出电流', 'kA', '直流输出电流', 2),
]

REGULATION_MODES = [
    ('斩波调功', 'C', '斩波调功', 1),
    ('相控调功', 'P', '相控调功', 2),
    ('逆变调功', 'I', '逆变调功', 3),
]

RULES = [
    ('company_code', '公司代码', 1, 'constant', {'value': 'CN'}),
    ('power_type', '电源类型', 2, 'power_type', {}),
    ('multi_count', '一拖多数量', 3, 'multi_rule', {
        'type': 'count', 'separator': '-', 'omit_when_one': True, 'pad': False,
    }),
    ('rating', '额定功率', 4, 'rating', {
        'integer': True, 'allow_multiple': True, 'separator': '/',
    }),
    ('topology', '拓扑结构', 5, 'topology', {}),
    ('control_mode', '控制方式', 6, 'control_mode', {}),
    ('output_value', '最高工作频率/最大电流', 7, 'output_parameter', {'integer': True}),
    ('regulation_mode', '调功方式', 8, 'regulation_mode', {}),
    ('industry', '应用行业', 9, 'industry', {}),
    ('attachment', '附件编码', 10, 'industry_attachment', {'digits': 2, 'pad': '0'}),
]


def _row(obj, fields):
    result = {}
    for field in fields:
        value = getattr(obj, field, None)
        result[field] = value.isoformat() if hasattr(value, 'isoformat') else value
    return result


def _snapshot(apps):
    PowerType = apps.get_model('cono', 'PowerType')
    PowerMultiRule = apps.get_model('cono', 'PowerMultiRule')
    PowerRating = apps.get_model('cono', 'PowerRating')
    PowerTopology = apps.get_model('cono', 'PowerTopology')
    PowerControlMode = apps.get_model('cono', 'PowerControlMode')
    PowerOutputParameter = apps.get_model('cono', 'PowerOutputParameter')
    PowerRegulationMode = apps.get_model('cono', 'PowerRegulationMode')
    PowerIndustry = apps.get_model('cono', 'PowerIndustry')
    PowerModelRule = apps.get_model('cono', 'PowerModelRule')
    PowerIndustryAttachment = apps.get_model('cono', 'PowerIndustryAttachment')

    data = {
        'power_types': [
            _row(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in PowerType.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'multi_rules': [
            _row(row, ('id', 'name', 'code_format', 'min_count', 'max_count',
                       'digit_length', 'padding_char', 'omit_when_one', 'sort', 'is_active'))
            for row in PowerMultiRule.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'ratings': [
            _row(row, ('id', 'name', 'code', 'unit', 'allow_custom', 'sort', 'is_active'))
            for row in PowerRating.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'topologies': [
            _row(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in PowerTopology.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'control_modes': [
            _row(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in PowerControlMode.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'output_parameters': [
            _row(row, ('id', 'parameter_type', 'name', 'unit', 'allow_custom',
                       'description', 'sort', 'is_active'))
            for row in PowerOutputParameter.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'regulation_modes': [
            _row(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in PowerRegulationMode.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'industries': [
            _row(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in PowerIndustry.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'rules': [
            _row(row, ('id', 'field_key', 'field_name', 'sequence', 'is_encoded',
                       'data_source', 'is_required', 'format_rule', 'condition',
                       'placeholder', 'help_text', 'is_active'))
            for row in PowerModelRule.objects.filter(is_active=True).order_by('sequence', 'id')
        ],
        'attachments': [],
    }
    for row in PowerIndustryAttachment.objects.filter(
            is_active=True).select_related('industry').order_by('industry__sort', 'sort', 'id'):
        data['attachments'].append({
            'id': row.id,
            'industry': row.industry.code,
            'industry_name': row.industry.name,
            'code': row.code,
            'name': row.name,
            'description': row.description or '',
            'sort': row.sort,
            'is_active': row.is_active,
        })
    return data


def _create_initial_version(apps):
    PowerModelRuleVersion = apps.get_model('cono', 'PowerModelRuleVersion')
    if PowerModelRuleVersion.objects.filter(is_current=True).exists():
        return
    latest = PowerModelRuleVersion.objects.order_by('-id').first()
    number = 1
    if latest is not None:
        match = re.search(r'(\d+)$', latest.version_no or '')
        if match:
            number = int(match.group(1)) + 1
    version_no = 'V{}'.format(number)
    while PowerModelRuleVersion.objects.filter(version_no=version_no).exists():
        number += 1
        version_no = 'V{}'.format(number)
    PowerModelRuleVersion.objects.create(
        version_no=version_no,
        is_current=True,
        rule_snapshot=_snapshot(apps),
        change_note='初始化电源型号规则',
    )


def seed_power_model_base(apps, schema_editor):
    PowerType = apps.get_model('cono', 'PowerType')
    PowerMultiRule = apps.get_model('cono', 'PowerMultiRule')
    PowerRating = apps.get_model('cono', 'PowerRating')
    PowerTopology = apps.get_model('cono', 'PowerTopology')
    PowerControlMode = apps.get_model('cono', 'PowerControlMode')
    PowerOutputParameter = apps.get_model('cono', 'PowerOutputParameter')
    PowerRegulationMode = apps.get_model('cono', 'PowerRegulationMode')
    PowerModelRule = apps.get_model('cono', 'PowerModelRule')

    for name, code, description, sort in POWER_TYPES:
        PowerType.objects.get_or_create(
            code=code, defaults={'name': name, 'description': description, 'sort': sort})
    PowerMultiRule.objects.get_or_create(
        name=MULTI_RULE['name'], defaults={
            key: value for key, value in MULTI_RULE.items() if key != 'name'})
    for name, code, unit, allow_custom, sort in RATINGS:
        PowerRating.objects.get_or_create(
            code=code, defaults={
                'name': name, 'unit': unit, 'allow_custom': allow_custom, 'sort': sort})
    for name, code, description, sort in TOPOLOGIES:
        PowerTopology.objects.get_or_create(
            code=code, defaults={'name': name, 'description': description, 'sort': sort})
    for name, code, description, sort in CONTROL_MODES:
        PowerControlMode.objects.get_or_create(
            code=code, defaults={'name': name, 'description': description, 'sort': sort})
    for parameter_type, name, unit, description, sort in OUTPUT_PARAMETERS:
        PowerOutputParameter.objects.get_or_create(
            parameter_type=parameter_type, name=name, defaults={
                'unit': unit, 'description': description, 'sort': sort, 'allow_custom': True})
    for name, code, description, sort in REGULATION_MODES:
        PowerRegulationMode.objects.get_or_create(
            code=code, defaults={'name': name, 'description': description, 'sort': sort})
    for field_key, field_name, sequence, data_source, format_rule in RULES:
        PowerModelRule.objects.get_or_create(
            field_key=field_key, defaults={
                'field_name': field_name, 'sequence': sequence, 'is_encoded': True,
                'data_source': data_source, 'is_required': True,
                'format_rule': format_rule})
    _create_initial_version(apps)


class Migration(migrations.Migration):

    dependencies = [
        ('cono', '0063_seed_power_attachments'),
    ]

    operations = [
        migrations.RunPython(seed_power_model_base, migrations.RunPython.noop),
    ]
