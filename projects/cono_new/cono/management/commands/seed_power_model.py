"""初始化电源型号选型的基础字典和默认规则。

命令是幂等的：已存在的编码不会被覆盖，避免上线后误把管理员改过的配置重置。
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from cono import models
from cono.tools.power_model import create_version


POWER_TYPES = [
    ('IGBT电源', 'I', 'IGBT逆变电源', 1),
    ('MOSFET电源', 'M', 'MOSFET电源', 2),
    ('可控硅电源', 'T', '可控硅电源', 3),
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

INDUSTRIES = [
    ('淬火热处理行业', 'H', 1),
    ('线材生产线行业', 'L', 2),
    ('晶体生长半导体行业', 'C', 3),
    ('冶金熔炼行业', 'M', 4),
    ('透热锻造行业', 'T', 5),
    ('钎焊行业', 'B', 6),
    ('焊接管道', 'W', 7),
    ('电镀电解行业', 'E', 8),
    ('管道加热行业', 'P', 9),
    ('轨道加热行业', 'R', 10),
]

RATINGS = [
    ('100', '100', 'kW', True, 1),
    ('150', '150', 'kW', True, 2),
    ('200', '200', 'kW', True, 3),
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


class Command(BaseCommand):
    help = '初始化电源型号选型的基础字典和默认规则'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='只统计，不写入数据库')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        stats = {}

        with transaction.atomic():
            for name, code, description, sort in POWER_TYPES:
                _, created = models.PowerType.objects.get_or_create(
                    code=code, defaults={
                        'name': name, 'description': description, 'sort': sort,
                    })
                stats['power_types'] = stats.get('power_types', 0) + int(created)

            _, created = models.PowerMultiRule.objects.get_or_create(
                name='一拖多',
                defaults={
                    'code_format': '{count}-', 'min_count': 1, 'max_count': 99,
                    'digit_length': 0, 'padding_char': '', 'omit_when_one': True,
                    'sort': 1,
                })
            stats['multi_rules'] = stats.get('multi_rules', 0) + int(created)

            for name, code, unit, allow_custom, sort in RATINGS:
                _, created = models.PowerRating.objects.get_or_create(
                    code=code, defaults={
                        'name': name, 'unit': unit,
                        'allow_custom': allow_custom, 'sort': sort,
                    })
                stats['ratings'] = stats.get('ratings', 0) + int(created)

            for name, code, description, sort in TOPOLOGIES:
                _, created = models.PowerTopology.objects.get_or_create(
                    code=code, defaults={
                        'name': name, 'description': description, 'sort': sort,
                    })
                stats['topologies'] = stats.get('topologies', 0) + int(created)

            for name, code, description, sort in CONTROL_MODES:
                _, created = models.PowerControlMode.objects.get_or_create(
                    code=code, defaults={
                        'name': name, 'description': description, 'sort': sort,
                    })
                stats['control_modes'] = stats.get('control_modes', 0) + int(created)

            for parameter_type, name, unit, description, sort in OUTPUT_PARAMETERS:
                _, created = models.PowerOutputParameter.objects.get_or_create(
                    parameter_type=parameter_type, name=name, defaults={
                        'unit': unit, 'description': description, 'sort': sort,
                        'allow_custom': True,
                    })
                stats['output_parameters'] = stats.get('output_parameters', 0) + int(created)

            for name, code, description, sort in REGULATION_MODES:
                _, created = models.PowerRegulationMode.objects.get_or_create(
                    code=code, defaults={
                        'name': name, 'description': description, 'sort': sort,
                    })
                stats['regulation_modes'] = stats.get('regulation_modes', 0) + int(created)

            for name, code, sort in INDUSTRIES:
                _, created = models.PowerIndustry.objects.get_or_create(
                    code=code, defaults={'name': name, 'sort': sort})
                stats['industries'] = stats.get('industries', 0) + int(created)

            for field_key, field_name, sequence, data_source, format_rule in RULES:
                _, created = models.PowerModelRule.objects.get_or_create(
                    field_key=field_key, defaults={
                        'field_name': field_name,
                        'sequence': sequence,
                        'is_encoded': True,
                        'data_source': data_source,
                        'is_required': True,
                        'format_rule': format_rule,
                    })
                stats['rules'] = stats.get('rules', 0) + int(created)

            if not models.PowerModelRuleVersion.objects.filter(is_current=True).exists():
                create_version(change_note='初始化电源型号规则')
                stats['versions'] = stats.get('versions', 0) + 1

            if dry_run:
                transaction.set_rollback(True)

        self.stdout.write(self.style.SUCCESS(
            '电源型号初始化{}：{}'.format(
                '预演' if dry_run else '完成',
                '，'.join('{}={}'.format(k, v) for k, v in stats.items()) or '无新增')))
