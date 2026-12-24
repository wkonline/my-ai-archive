"""电源型号选型的配置快照、校验与拼接服务。

配置修改后立即生效：每次保存配置都会生成一个规则版本快照，型号记录
保存当时的版本，后续规则变化不影响历史记录。
"""
import re
from django.db import IntegrityError, transaction

from cono import models


INTEGER_RE = re.compile(r'^(0|[1-9]\d*)$')
ATTACHMENT_RE = re.compile(r'^\d{2}$')


class PowerModelValidationError(Exception):
    def __init__(self, errors, detail='型号参数不正确'):
        self.errors = errors
        self.detail = detail
        super().__init__(detail)


class PowerModelDuplicateError(Exception):
    def __init__(self, record):
        self.record = record
        super().__init__('型号已存在')


def _text(data, key):
    value = data.get(key)
    if value is None:
        return ''
    return str(value).strip()


def _int_text(value):
    text = str(value).strip()
    if not INTEGER_RE.match(text):
        raise ValueError
    return str(int(text))


def normalize_attachment_code(value):
    """附件编码统一为两位字符串；兼容 Excel 读出的数字 1。"""
    if value is None:
        raise ValueError
    if isinstance(value, float):
        value = int(value)
    text = str(value).strip()
    if text.isdigit():
        text = text.zfill(2)
    if not ATTACHMENT_RE.match(text):
        raise ValueError
    return text


def _serialize(obj, fields):
    result = {}
    for field in fields:
        value = getattr(obj, field, None)
        if value is None:
            result[field] = None
        elif hasattr(value, 'isoformat'):
            result[field] = value.isoformat()
        else:
            result[field] = value
    return result


def _config_rows():
    return {
        'power_types': [
            _serialize(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in models.PowerType.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'multi_rules': [
            _serialize(row, (
                'id', 'name', 'code_format', 'min_count', 'max_count',
                'digit_length', 'padding_char', 'omit_when_one', 'sort', 'is_active'))
            for row in models.PowerMultiRule.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'ratings': [
            _serialize(row, ('id', 'name', 'code', 'unit', 'allow_custom', 'sort', 'is_active'))
            for row in models.PowerRating.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'topologies': [
            _serialize(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in models.PowerTopology.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'control_modes': [
            _serialize(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in models.PowerControlMode.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'output_parameters': [
            _serialize(row, (
                'id', 'parameter_type', 'name', 'unit', 'allow_custom',
                'description', 'sort', 'is_active'))
            for row in models.PowerOutputParameter.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'regulation_modes': [
            _serialize(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in models.PowerRegulationMode.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'industries': [
            _serialize(row, ('id', 'name', 'code', 'description', 'sort', 'is_active'))
            for row in models.PowerIndustry.objects.filter(is_active=True).order_by('sort', 'id')
        ],
        'rules': [
            _serialize(row, (
                'id', 'field_key', 'field_name', 'sequence', 'is_encoded',
                'data_source', 'is_required', 'format_rule', 'condition',
                'placeholder', 'help_text', 'is_active'))
            for row in models.PowerModelRule.objects.filter(is_active=True).order_by('sequence', 'id')
        ],
    }


def _attachment_rows():
    rows = []
    queryset = models.PowerIndustryAttachment.objects.filter(
        is_active=True).select_related('industry').order_by('industry__sort', 'sort', 'id')
    for row in queryset:
        rows.append({
            'id': row.id,
            'industry': row.industry.code,
            'industry_name': row.industry.name,
            'code': row.code,
            'name': row.name,
            'description': row.description or '',
            'sort': row.sort,
            'is_active': row.is_active,
        })
    return rows


def build_snapshot():
    """生成完整配置快照；不含时间字段，保证 JSON 可序列化。"""
    data = _config_rows()
    data['attachments'] = _attachment_rows()
    return data


def _next_version_no():
    latest = models.PowerModelRuleVersion.objects.order_by('-id').first()
    number = 1
    if latest is not None:
        match = re.search(r'(\d+)$', latest.version_no or '')
        if match:
            number = int(match.group(1)) + 1
    while models.PowerModelRuleVersion.objects.filter(
            version_no='V{}'.format(number)).exists():
        number += 1
    return 'V{}'.format(number)


def create_version(created_by=None, change_note=''):
    """把当前配置保存为新版本，并将旧版本标记为历史版本。"""
    with transaction.atomic():
        models.PowerModelRuleVersion.objects.filter(is_current=True).update(is_current=False)
        return models.PowerModelRuleVersion.objects.create(
            version_no=_next_version_no(),
            is_current=True,
            rule_snapshot=build_snapshot(),
            change_note=(change_note or '')[:255],
            created_by=created_by,
        )


def get_current_version():
    version = models.PowerModelRuleVersion.objects.filter(is_current=True).order_by('-id').first()
    if version is None:
        raise PowerModelValidationError(
            {'version': ['管理员尚未保存电源型号规则']}, '管理员尚未保存电源型号规则')
    return version


def bootstrap_data():
    version = get_current_version()
    data = _config_rows()
    data['version'] = {
        'id': version.id,
        'version_no': version.version_no,
        'created_at': version.created_at.isoformat() if version.created_at else '',
    }
    return data


def attachment_options(industry_code):
    industry = models.PowerIndustry.objects.filter(code=industry_code, is_active=True).first()
    if industry is None:
        return []
    return _attachment_rows_for_industry(industry)


def _attachment_rows_for_industry(industry):
    return [
        {
            'id': row.id,
            'code': row.code,
            'name': row.name,
            'description': row.description or '',
            'sort': row.sort,
        }
        for row in models.PowerIndustryAttachment.objects.filter(
            industry=industry, is_active=True).order_by('sort', 'id')
    ]


def _find_active(model, code):
    return model.objects.filter(code=code, is_active=True).first()


def _resolve_choice(model, code, label, errors):
    if not code:
        errors[label] = ['请选择{}'.format(label)]
        return None
    row = _find_active(model, code)
    if row is None:
        errors[label] = ['{}不存在或已停用'.format(label)]
    return row


def _format_multi_count(count, errors, rules=None):
    if rules is None:
        rules = list(models.PowerMultiRule.objects.filter(is_active=True).order_by('sort', 'id'))
    rule = next(
        (row for row in rules if row.min_count <= count <= row.max_count), None)
    if rule is None:
        errors['multi_count'] = ['一拖多数量不在允许范围内']
        return '', ''
    if count == 1 and rule.omit_when_one:
        return '', ''
    count_text = str(count)
    try:
        formatted = (rule.code_format or '{count}-').format(count=count_text)
    except (KeyError, ValueError):
        formatted = count_text + '-'
    return formatted, formatted


def _validate_rating(value, errors):
    if not value:
        errors['rating'] = ['请选择或填写额定功率']
        return ''
    parts = [part.strip() for part in value.split('/')]
    if not parts or any(not part for part in parts):
        errors['rating'] = ['额定功率格式不正确']
        return ''
    for part in parts:
        if not INTEGER_RE.match(part):
            errors['rating'] = ['额定功率只允许整数，多功率用 / 分隔']
            return ''
    active = list(models.PowerRating.objects.filter(is_active=True))
    if not active:
        errors['rating'] = ['额定功率字典尚未配置']
        return ''
    allow_custom = any(row.allow_custom for row in active)
    codes = {row.code for row in active}
    if not allow_custom and any(part not in codes for part in parts):
        errors['rating'] = ['额定功率不在可选范围内']
        return ''
    return '/'.join(str(int(part)) for part in parts)


def _resolve_output(value, errors):
    if not value:
        errors['output_value'] = ['请填写最高工作频率/最大电流']
        return ''
    if not INTEGER_RE.match(str(value).strip()):
        errors['output_value'] = ['最高工作频率/最大电流只允许整数']
        return ''
    return str(int(str(value).strip()))


def _condition_matches(condition, resolved):
    if not condition:
        return True
    for key, allowed in condition.items():
        if not isinstance(allowed, (list, tuple, set)):
            allowed = [allowed]
        current = resolved.get(key, {}).get('code') if isinstance(resolved.get(key), dict) else resolved.get(key)
        if current not in [str(item) for item in allowed]:
            return False
    return True


def preview_payload(payload):
    """校验请求参数并生成型号预览；所有校验都在后端完成。"""
    data = payload or {}
    errors = {}

    power_type = _resolve_choice(models.PowerType, _text(data, 'power_type'), '电源类型', errors)
    topology = _resolve_choice(models.PowerTopology, _text(data, 'topology'), '拓扑结构', errors)
    control_mode = _resolve_choice(
        models.PowerControlMode, _text(data, 'control_mode'), '控制方式', errors)
    regulation_mode = _resolve_choice(
        models.PowerRegulationMode, _text(data, 'regulation_mode'), '调功方式', errors)
    industry = _resolve_choice(models.PowerIndustry, _text(data, 'industry'), '应用行业', errors)

    raw_count = _text(data, 'multi_count')
    try:
        multi_count = int(raw_count)
        if multi_count < 1:
            raise ValueError
    except (TypeError, ValueError):
        errors['multi_count'] = ['一拖多数量必须是正整数']
        multi_count = 1
    multi_code, multi_display = _format_multi_count(multi_count, errors)

    rating = _validate_rating(_text(data, 'rating'), errors)
    output_value = _resolve_output(_text(data, 'output_value'), errors)

    attachment = None
    attachment_code = _text(data, 'attachment')
    if industry is not None:
        try:
            attachment_code = normalize_attachment_code(attachment_code)
        except ValueError:
            errors['attachment'] = ['请选择附件编码']
            attachment_code = ''
        if attachment_code:
            attachment = models.PowerIndustryAttachment.objects.filter(
                industry=industry, code=attachment_code, is_active=True).first()
            if attachment is None:
                errors['attachment'] = ['附件不属于当前行业或已停用']
    else:
        errors['attachment'] = ['请先选择应用行业']

    if errors:
        raise PowerModelValidationError(errors)

    output_parameter = models.PowerOutputParameter.objects.filter(
        is_active=True).order_by('sort', 'id').first()
    resolved = {
        'power_type': {'code': power_type.code, 'name': power_type.name},
        'multi_count': {'code': multi_code, 'name': multi_display},
        'rating': {'code': rating, 'name': rating},
        'topology': {'code': topology.code, 'name': topology.name},
        'control_mode': {'code': control_mode.code, 'name': control_mode.name},
        'output_parameter': {
            'code': output_value,
            'name': output_value,
            'unit': output_parameter.unit if output_parameter else '',
        },
        'regulation_mode': {'code': regulation_mode.code, 'name': regulation_mode.name},
        'industry': {'code': industry.code, 'name': industry.name},
        'industry_attachment': {
            'code': attachment.code if attachment else '',
            'name': attachment.name if attachment else '',
        },
    }

    rules = list(models.PowerModelRule.objects.filter(
        is_active=True).order_by('sequence', 'id'))
    if not rules:
        raise PowerModelValidationError({'rules': ['型号规则尚未配置']})

    segments = []
    model_code_parts = []
    for rule in rules:
        if not _condition_matches(rule.condition, resolved):
            continue
        source = rule.data_source
        item = {'code': '', 'name': '', 'unit': ''}
        if source == 'constant':
            value = str((rule.format_rule or {}).get('value', '') or '')
            item = {'code': value, 'name': value, 'unit': ''}
        elif source == 'power_type':
            item = resolved['power_type']
        elif source == 'multi_rule':
            item = resolved['multi_count']
        elif source == 'rating':
            item = resolved['rating']
        elif source == 'topology':
            item = resolved['topology']
        elif source == 'control_mode':
            item = resolved['control_mode']
        elif source == 'output_parameter':
            item = resolved['output_parameter']
        elif source == 'regulation_mode':
            item = resolved['regulation_mode']
        elif source == 'industry':
            item = resolved['industry']
        elif source == 'industry_attachment':
            item = resolved['industry_attachment']
        elif source == 'manual':
            value = _text(data, rule.field_key)
            item = {'code': value, 'name': value, 'unit': ''}
        else:
            item = {'code': '', 'name': '', 'unit': ''}

        code = str(item.get('code') or '')
        format_rule = rule.format_rule or {}
        if format_rule.get('uppercase'):
            code = code.upper()
        code = '{}{}{}'.format(
            format_rule.get('prefix', '') or '',
            code,
            format_rule.get('suffix', '') or '')
        if rule.is_required and not code and not (rule.data_source == 'multi_rule' and multi_count == 1):
            errors[rule.field_key] = ['{}不能为空'.format(rule.field_name)]
            continue
        segment = {
            'field_key': rule.field_key,
            'field_name': rule.field_name,
            'code': code,
            'display': item.get('name') or code,
            'unit': item.get('unit') or '',
            'sequence': rule.sequence,
            'encoded': rule.is_encoded,
        }
        segments.append(segment)
        if rule.is_encoded:
            model_code_parts.append(code)

    if errors:
        raise PowerModelValidationError(errors)

    model_code = ''.join(model_code_parts)
    if not model_code:
        raise PowerModelValidationError({'model_code': ['生成的型号为空']})
    if len(model_code) > 64:
        raise PowerModelValidationError({'model_code': ['生成的型号超过 64 个字符']})

    version = get_current_version()
    return {
        'valid': True,
        'model_code': model_code,
        'industry_code': resolved['industry']['code'],
        'rule_version': {'id': version.id, 'version_no': version.version_no},
        'segments': segments,
        'warnings': [],
    }


def _apply_rule_format(code, rule):
    format_rule = rule.format_rule or {}
    if format_rule.get('uppercase'):
        code = code.upper()
    return '{}{}{}'.format(
        format_rule.get('prefix', '') or '',
        code,
        format_rule.get('suffix', '') or '')


def _decorate_pattern(pattern, rule):
    format_rule = rule.format_rule or {}
    return '{}{}{}'.format(
        re.escape(format_rule.get('prefix', '') or ''),
        pattern,
        re.escape(format_rule.get('suffix', '') or ''))


def _choice_pattern(rows, rule):
    formatted = {}
    for row in rows:
        code = str(row.code or '')
        if code:
            formatted.setdefault(_apply_rule_format(code, rule), row)
    if not formatted:
        return None, None
    alternatives = sorted(formatted, key=len, reverse=True)
    pattern = '(?:{})'.format('|'.join(re.escape(item) for item in alternatives))
    return pattern, lambda value: formatted.get(value)


def _multi_pattern(rule):
    multi_rules = list(models.PowerMultiRule.objects.filter(
        is_active=True).order_by('sort', 'id'))
    counts = set()
    for multi_rule in multi_rules:
        counts.update(range(multi_rule.min_count, multi_rule.max_count + 1))
    formatted = {}
    for count in sorted(counts):
        errors = {}
        code, display = _format_multi_count(count, errors, rules=multi_rules)
        if errors:
            continue
        code = _apply_rule_format(code, rule)
        formatted.setdefault(code, {'code': code, 'name': display})
    if not formatted:
        return None, None
    alternatives = sorted((item for item in formatted if item), key=len, reverse=True)
    if '' in formatted:
        pattern = '(?:{})?'.format('|'.join(re.escape(item) for item in alternatives))
    else:
        pattern = '(?:{})'.format('|'.join(re.escape(item) for item in alternatives))
    return pattern, lambda value: formatted.get(value or '')


def _numeric_pattern(rule, allow_multiple=False):
    separator = str((rule.format_rule or {}).get('separator') or '/')
    pattern = r'\d+'
    if allow_multiple:
        pattern = r'\d+(?:{}\d+)*'.format(re.escape(separator))
    return _decorate_pattern(pattern, rule)


def _constant_value(rule):
    return _apply_rule_format(
        str((rule.format_rule or {}).get('value', '') or ''), rule)


def parse_model_code(model_code, version=None):
    """按当前启用的规则把已有型号反解为参数快照。

    只处理进入型号的字段；规则条件在解析完成后校验，避免把不符合条件的
    型号误认成另一套配置。
    """
    model_code = str(model_code or '').strip()
    if not model_code:
        return None
    rules = list(models.PowerModelRule.objects.filter(
        is_active=True).order_by('sequence', 'id'))
    if not rules:
        return None

    choice_sources = {
        'power_type': models.PowerType,
        'topology': models.PowerTopology,
        'control_mode': models.PowerControlMode,
        'regulation_mode': models.PowerRegulationMode,
        'industry': models.PowerIndustry,
    }
    output_parameter = models.PowerOutputParameter.objects.filter(
        is_active=True).order_by('sort', 'id').first()

    parts = ['^']
    handlers = []
    for index, rule in enumerate(rules):
        source = rule.data_source
        handler = None
        if source == 'constant':
            pattern = re.escape(_constant_value(rule))
            handler = lambda value, rule=rule: {
                'code': _constant_value(rule), 'name': _constant_value(rule)}
        elif source in choice_sources:
            model = choice_sources[source]
            rows = list(model.objects.filter(is_active=True).order_by('sort', 'id'))
            pattern, finder = _choice_pattern(rows, rule)
            if pattern is None:
                return None
            handler = lambda value, finder=finder: (
                {'code': finder(value).code, 'name': finder(value).name}
                if finder(value) else None)
        elif source == 'multi_rule':
            pattern, finder = _multi_pattern(rule)
            if pattern is None:
                return None
            handler = lambda value, finder=finder: finder(value)
        elif source == 'rating':
            pattern = _numeric_pattern(
                rule, allow_multiple=bool((rule.format_rule or {}).get('allow_multiple')))
            handler = lambda value: {'code': value, 'name': value}
        elif source == 'output_parameter':
            pattern = _numeric_pattern(rule)
            handler = lambda value: {
                'code': value, 'name': value,
                'unit': output_parameter.unit if output_parameter else '',
            }
        elif source == 'industry_attachment':
            pattern = _decorate_pattern(r'\d{2}', rule)
            handler = lambda value: {'code': value, 'name': value}
        elif source == 'manual':
            pattern = _decorate_pattern(r'.+?', rule)
            handler = lambda value: {'code': value, 'name': value}
        else:
            return None
        parts.append('(?P<r{}>{})'.format(index, pattern))
        handlers.append((rule, handler))
    parts.append('$')

    match = re.match(''.join(parts), model_code, re.DOTALL)
    if match is None:
        return None

    resolved = {}
    segments = []
    encoded_parts = []
    for index, (rule, handler) in enumerate(handlers):
        value = match.group('r{}'.format(index)) or ''
        item = handler(value)
        if item is None:
            return None
        code = str(item.get('code') or '')
        display = item.get('name') or code
        segment = {
            'field_key': rule.field_key,
            'field_name': rule.field_name,
            'code': code,
            'display': display,
            'unit': item.get('unit') or '',
            'sequence': rule.sequence,
            'encoded': rule.is_encoded,
        }
        segments.append(segment)
        if rule.is_encoded:
            encoded_parts.append(code)
        resolved_key = 'multi_count' if rule.data_source == 'multi_rule' else rule.data_source
        if rule.data_source in {
                'power_type', 'multi_rule', 'rating', 'topology', 'control_mode',
                'output_parameter', 'regulation_mode', 'industry'}:
            resolved[resolved_key] = {'code': code, 'name': display}
        elif rule.data_source == 'industry_attachment':
            resolved['industry_attachment'] = {'code': code, 'name': display}

    if ''.join(encoded_parts) != model_code:
        return None
    if any(not _condition_matches(rule.condition, resolved)
           for rule, _ in handlers):
        return None

    industry_code = resolved.get('industry', {}).get('code', '')
    attachment = resolved.get('industry_attachment', {}).get('code', '')
    if attachment:
        row = models.PowerIndustryAttachment.objects.filter(
            industry__code=industry_code, code=attachment, is_active=True).first()
        if row is not None:
            resolved['industry_attachment']['name'] = row.name
            for segment in segments:
                if segment['field_key'] == 'industry_attachment':
                    segment['display'] = row.name
                    break

    version = version or get_current_version()
    return {
        'model_code': model_code,
        'industry_code': industry_code,
        'segments': segments,
        'rule_version': version,
    }


def attachment_from_snapshot(snapshot):
    """从型号快照里取行业附件编码、名称和行业信息。"""
    segments = (snapshot or {}).get('segments') or []
    attachment = next((
        segment for segment in segments
        if segment.get('field_key') == 'attachment'
        or '附件' in (segment.get('field_name') or '')
    ), {})
    industry = next((
        segment for segment in segments
        if segment.get('field_key') == 'industry'
    ), {})
    return {
        'industry_attachment_name': attachment.get('display') or '',
        'industry_attachment_code': attachment.get('code') or '',
        'industry_name': industry.get('display') or '',
        'industry_code': industry.get('code') or '',
    }


def _current_attachment_name(industry_code, attachment_code):
    if not industry_code or not attachment_code:
        return ''
    attachment = models.PowerIndustryAttachment.objects.filter(
        industry__code=industry_code, code=attachment_code).only('name').first()
    return attachment.name if attachment else ''


def attachment_info_from_record(record, attachment_names=None):
    """从已取出的型号记录生成行业附件信息。

    attachment_names 可传入预先批量查好的 {(行业编码, 附件编码): 名称}，
    避免列表/导出逐条查询行业附件表。
    """
    info = attachment_from_snapshot(record.parameter_snapshot if record else None)
    if record and record.industry_code:
        info['industry_code'] = record.industry_code
    if attachment_names is None:
        current_name = _current_attachment_name(
            info['industry_code'], info['industry_attachment_code'])
    else:
        current_name = attachment_names.get(
            (info['industry_code'], info['industry_attachment_code']), '')
    if current_name:
        info['industry_attachment_name'] = current_name
    return info


def attachment_info(model_code):
    """按产品型号读取电源选型历史里的行业附件，名称以行业附件表为准。"""
    if not model_code:
        return {
            'industry_attachment_name': '', 'industry_attachment_code': '',
            'industry_name': '', 'industry_code': '',
        }
    record = models.PowerModelRecord.objects.filter(
        model_code=model_code).only(
            'parameter_snapshot', 'industry_code').first()
    return attachment_info_from_record(record)


def _empty_power_model_info(model_code=''):
    return {
        'model_code': model_code or '',
        'rated_power': '',
        'topology': '',
        'control_mode': '',
        'output_value': '',
        'regulation_mode': '',
        'industry': '',
        'industry_code': '',
        'attachment_code': '',
        'attachment_name': '',
    }


def attachment_names_for_records(records):
    """批量读取型号记录对应的行业附件名称，返回 {(行业编码, 附件编码): 名称}。"""
    keys = set()
    for record in records:
        info = attachment_from_snapshot(record.parameter_snapshot)
        industry_code = record.industry_code or info['industry_code']
        attachment_code = info['industry_attachment_code']
        if industry_code and attachment_code:
            keys.add((industry_code, attachment_code))
    if not keys:
        return {}
    return {
        (attachment.industry.code, attachment.code): attachment.name
        for attachment in models.PowerIndustryAttachment.objects.filter(
            industry__code__in={key[0] for key in keys},
            code__in={key[1] for key in keys},
        ).select_related('industry')
    }


def power_model_info_from_record(record, attachment_names=None):
    if record is None:
        return _empty_power_model_info()

    segments = (record.parameter_snapshot or {}).get('segments') or []
    values = {item.get('field_key'): item for item in segments}

    def text(key):
        segment = values.get(key) or {}
        return segment.get('display') or segment.get('code') or ''

    def text_with_unit(key, default_unit=''):
        segment = values.get(key) or {}
        value = segment.get('display') or segment.get('code') or ''
        unit = segment.get('unit') or default_unit
        if value and unit and unit not in value:
            return value + unit
        return value

    industry = values.get('industry') or {}
    attachment = values.get('attachment') or {}
    industry_code = record.industry_code or industry.get('code') or ''
    attachment_code = attachment.get('code') or ''
    attachment_name = attachment.get('display') or ''
    if attachment_names is None:
        current_name = _current_attachment_name(industry_code, attachment_code)
    else:
        current_name = attachment_names.get(
            (industry_code, attachment_code), '')
    if current_name:
        attachment_name = current_name

    return {
        'model_code': record.model_code,
        'rated_power': text_with_unit('rating', 'kW'),
        'topology': text('topology'),
        'control_mode': text('control_mode'),
        'output_value': text_with_unit('output_value'),
        'regulation_mode': text('regulation_mode'),
        'industry': text('industry'),
        'industry_code': industry_code,
        'attachment_code': attachment_code,
        'attachment_name': attachment_name,
    }


def power_model_info(model_code):
    """读取型号记录里的完整电源配置，供生产计划列表展示。"""
    if not model_code:
        return _empty_power_model_info()
    record = models.PowerModelRecord.objects.filter(
        model_code=model_code).only(
            'parameter_snapshot', 'industry_code', 'model_code').first()
    return power_model_info_from_record(record)


def power_model_info_map(model_codes):
    """批量读取多个型号的电源配置，返回 {型号: 配置}；缺失型号也返回空结构。"""
    codes = {code for code in model_codes if code}
    if not codes:
        return {}
    records = list(models.PowerModelRecord.objects.filter(
        model_code__in=codes).only(
            'model_code', 'parameter_snapshot', 'industry_code'))
    attachment_names = attachment_names_for_records(records)
    result = {code: _empty_power_model_info(code) for code in codes}
    for record in records:
        result[record.model_code] = power_model_info_from_record(
            record, attachment_names)
    return result


def attachment_display_from_info(info, code='', name=''):
    """用已取出的附件信息生成列表/导出文本。"""
    info = info or {}
    resolved_code = info.get('industry_attachment_code') or code
    resolved_name = info.get('industry_attachment_name') or name
    if not resolved_name and not resolved_code:
        return ''
    return '{} · {}'.format(resolved_code, resolved_name) if resolved_code else resolved_name


def attachment_display(model_code, code='', name=''):
    """生成列表/导出用的行业附件文本，型号记录优先，名称再以附件表为准。"""
    return attachment_display_from_info(attachment_info(model_code), code, name)


def backfill_records_from_plans(user=None, dry_run=False):
    """把生产计划里出现的产品型号反解后写入电源型号历史。"""
    version = get_current_version()
    plan_rows = models.Plan.objects.filter(is_delete=False).exclude(
        product__model='').select_related('product', 'production_man').order_by('id')
    plans_by_model = {}
    for plan in plan_rows:
        model_code = str(plan.product.model or '').strip()
        if model_code:
            plans_by_model.setdefault(model_code, plan)

    created = []
    existing = []
    unmatched = []
    for model_code, plan in plans_by_model.items():
        if models.PowerModelRecord.objects.filter(model_code=model_code).exists():
            existing.append(model_code)
            continue
        parsed = parse_model_code(model_code, version=version)
        if parsed is None:
            unmatched.append(model_code)
            continue
        if not dry_run:
            try:
                models.PowerModelRecord.objects.create(
                    model_code=model_code,
                    industry_code=parsed.get('industry_code', ''),
                    parameter_snapshot={
                        'model_code': model_code,
                        'version_no': version.version_no,
                        'segments': parsed['segments'],
                        'warnings': [],
                    },
                    rule_version=version,
                    created_by=user or plan.production_man,
                    remark='生产计划产品匹配生成',
                    source='plan',
                )
            except IntegrityError:
                existing.append(model_code)
                continue
        created.append(model_code)

    return {
        'total': len(plans_by_model),
        'created': len(created),
        'existing': len(existing),
        'unmatched_count': len(unmatched),
        'unmatched': unmatched,
    }


def create_record(payload, user=None, remark='', source='wizard'):
    result = preview_payload(payload)
    version = get_current_version()
    snapshot = {
        'model_code': result['model_code'],
        'version_no': result['rule_version']['version_no'],
        'segments': result['segments'],
        'warnings': result['warnings'],
    }
    try:
        with transaction.atomic():
            record = models.PowerModelRecord.objects.create(
                model_code=result['model_code'],
                industry_code=result.get('industry_code', ''),
                parameter_snapshot=snapshot,
                rule_version=version,
                created_by=user,
                remark=(remark or '')[:255],
                source=source,
            )
            return record, result
    except IntegrityError:
        existing = models.PowerModelRecord.objects.filter(model_code=result['model_code']).first()
        raise PowerModelDuplicateError(existing)


def log_audit(operator, operation_type, target_type, target_id='', before=None, after=None,
              remark='', ip=''):
    models.PowerModelAuditLog.objects.create(
        operator=operator,
        operation_type=operation_type,
        target_type=target_type,
        target_id=str(target_id or '')[:64],
        before_data=before or {},
        after_data=after or {},
        remark=(remark or '')[:255],
        ip=(ip or '')[:64],
    )


def instance_data(instance):
    """把配置对象转成可写入审计 JSON 的简单数据。"""
    data = {}
    for field in instance._meta.fields:
        value = getattr(instance, field.name, None)
        if hasattr(value, 'isoformat'):
            value = value.isoformat()
        elif hasattr(value, 'pk'):
            value = value.pk
        data[field.name] = value
    return data
