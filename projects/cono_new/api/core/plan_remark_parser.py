"""从生产计划备注中识别项目级参数。

备注是自由文本，这里只做保守识别：命中明确的关键词或标签才取值，
识别不到的字段由调用方按默认值处理。
"""
import re
from decimal import Decimal, InvalidOperation


CABLE_TYPES = {
    '负载线': 'load',
    '通讯线': 'communication',
    '反馈线': 'feedback',
}

CABLE_RE = re.compile(
    r'(负载线|通讯线|反馈线)\s*:?\s*([^;,\n]*?)\s*,?\s*'
    r'(\d+(?:\.\d+)?)\s*米\s*[×xX*]\s*(\d+)\s*根'
)
CABLE_SET_RE = re.compile(r'总套数\s*:?\s*(\d+)\s*套')

MAX_SPEC_LENGTH = 50
MAX_LENGTH = Decimal('999999.99')
MAX_COUNT = 32767
MAX_SET_COUNT = 32767


def _normalize(text):
    return (text or '').replace(
        '：', ':').replace('；', ';').replace('，', ',').replace(
        '（', '(').replace('）', ')').replace('\x00', '').replace('\r', '\n')


def _direction(value):
    if '左' in value:
        return 'left'
    if '右' in value:
        return 'right'
    return ''


def _parse_cabinet_color(text):
    if re.search(r'RAL\s*7035', text, re.I):
        return 'RAL7035(偏白)'
    if re.search(r'RAL\s*7045', text, re.I):
        return 'RAL7045-灰'
    if re.search(r'(?:柜体|颜色)[^;\n]{0,12}(?:偏白|白色)', text):
        return 'RAL7035(偏白)'
    if re.search(r'(?:柜体|颜色)[^;\n]{0,12}(?:灰色|灰)', text):
        return 'RAL7045-灰'
    return ''


def _parse_air_direction(text):
    match = re.search(r'空调(?:安装)?方向\s*:\s*([^;,\n]+)', text)
    if match:
        return _direction(match.group(1))
    match = re.search(r'空调[^;,\n]{0,12}?(左|右)', text)
    return _direction(match.group(1)) if match else ''


def _parse_water_direction(text):
    match = re.search(r'(?:进出水口?|进水口?|出水口?)(?:方向)?\s*:\s*([^;,\n]+)', text)
    if match:
        return _direction(match.group(1))
    match = re.search(r'(?:进出水口?|进水口?|出水口?)[^;,\n]{0,12}?(左|右)', text)
    return _direction(match.group(1)) if match else ''


def _parse_display_mode(text):
    match = re.search(r'显示方式\s*:\s*([^;,\n]+)', text)
    if match:
        value = match.group(1)
        if '不开孔' in value:
            return 'closed'
        if '开孔' in value:
            return 'open'
    if re.search(r'柜门不开孔|不开孔', text):
        return 'closed'
    if re.search(r'柜门开孔|开孔', text):
        return 'open'
    return ''


def _parse_display_device(text):
    match = re.search(r'显示设备\s*:\s*([^;,\n]+)', text)
    if match:
        value = match.group(1)
        if '12' in value or '工控机' in value:
            return '12inch'
        if '10' in value or '触摸屏' in value:
            return '10inch'
    has_12 = bool(re.search(r'12\s*寸|工控机', text))
    has_10 = bool(re.search(r'10\s*寸|触摸屏', text))
    if has_12 and not has_10:
        return '12inch'
    if has_10 and not has_12:
        return '10inch'
    return ''


def _parse_cables(text):
    cables = []
    seen = set()
    for match in CABLE_RE.finditer(text):
        cable_type, specification, length, count = match.groups()
        try:
            length_value = Decimal(length)
            count_value = int(count)
        except (InvalidOperation, ValueError):
            continue
        if not 0 < length_value <= MAX_LENGTH:
            continue
        if not 0 < count_value <= MAX_COUNT:
            continue
        specification = specification.replace('\x00', '').strip(' :')[:MAX_SPEC_LENGTH]
        key = (cable_type, specification, length_value, count_value)
        if key in seen:
            continue
        seen.add(key)
        cables.append({
            'cable_type': CABLE_TYPES[cable_type],
            'specification': specification,
            'length': length_value,
            'count': count_value,
            'remark': '',
        })
    return cables


def parse_project_parameters(text):
    """解析单条备注，返回识别到的字段；未识别到的字段不会出现在结果中。"""
    normalized = _normalize(text)
    if not normalized.strip():
        return {}
    result = {}
    cabinet_color = _parse_cabinet_color(normalized)
    if cabinet_color:
        result['cabinet_color'] = cabinet_color
    air_direction = _parse_air_direction(normalized)
    if air_direction:
        result['air_condition_direction'] = air_direction
    water_direction = _parse_water_direction(normalized)
    if water_direction:
        result['water_port_direction'] = water_direction
    display_mode = _parse_display_mode(normalized)
    if display_mode:
        result['display_mode'] = display_mode
    display_device = _parse_display_device(normalized)
    if display_device:
        result['display_device'] = display_device
    cables = _parse_cables(normalized)
    if cables:
        result['cables'] = cables
    set_match = CABLE_SET_RE.search(normalized)
    if set_match:
        set_count = int(set_match.group(1))
        if 0 < set_count <= MAX_SET_COUNT:
            result['cable_set_count'] = set_count
    return result


def merge_parsed_parameters(parsed_list):
    """合并同一项目多条计划的识别结果，先识别到的值优先，线缆去重。"""
    merged = {}
    cables = []
    seen_cables = set()
    for parsed in parsed_list:
        for field in (
            'cabinet_color', 'air_condition_direction', 'water_port_direction',
            'display_mode', 'display_device',
        ):
            if field not in merged and parsed.get(field):
                merged[field] = parsed[field]
        if parsed.get('cable_set_count'):
            merged['cable_set_count'] = max(
                merged.get('cable_set_count', 0), parsed['cable_set_count'])
        for cable in parsed.get('cables', []):
            key = (
                cable['cable_type'], cable['specification'],
                cable['length'], cable['count'],
            )
            if key not in seen_cables:
                seen_cables.add(key)
                cables.append(cable)
    if cables:
        merged['cables'] = cables
    return merged
