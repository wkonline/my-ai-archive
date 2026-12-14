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


def _format_multi_count(count, errors):
    rule = models.PowerMultiRule.objects.filter(
        is_active=True, min_count__lte=count, max_count__gte=count).order_by('sort', 'id').first()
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
