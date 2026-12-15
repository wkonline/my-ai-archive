"""项目级生产参数：柜体、安装/显示方式和多规格线缆。"""
from api.core import models


PROJECT_PARAMETER_DEFAULTS = {
    'cabinet_color': 'RAL7035(偏白)',
    'air_condition_direction': 'left',
    'water_port_direction': 'left',
    'display_mode': 'open',
    'display_device': '10inch',
    'cable_set_count': 1,
}
PARAMETER_FIELDS = tuple(PROJECT_PARAMETER_DEFAULTS)


def get_project_parameter(plan):
    """取计划所属项目的参数；无项目或已删除时返回 None。"""
    if plan.contract_id:
        parameter = getattr(plan.contract, 'plan_parameter', None)
    elif plan.reserve_batch_id:
        parameter = getattr(plan.reserve_batch, 'plan_parameter', None)
    else:
        parameter = None
    if parameter is not None and parameter.is_delete:
        return None
    return parameter


def get_contract_parameter(contract):
    parameter = getattr(contract, 'plan_parameter', None)
    if parameter is not None and parameter.is_delete:
        return None
    return parameter


def save_project_parameters(plan, data):
    """按计划所属项目保存一套参数，项目下所有产品共用。"""
    if data is None:
        return get_project_parameter(plan)
    contract_id = plan.contract_id
    reserve_batch_id = None if contract_id else plan.reserve_batch_id
    if not contract_id and not reserve_batch_id:
        return None

    parameter, _ = models.PlanProjectParameter.objects.get_or_create(
        contract_id=contract_id, reserve_batch_id=reserve_batch_id)
    parameter.is_delete = False
    for field in PARAMETER_FIELDS:
        setattr(parameter, field, data.get(field) or PROJECT_PARAMETER_DEFAULTS[field])
    parameter.save()

    cables = data.get('cables') or []
    parameter.cables.all().delete()
    models.PlanCable.objects.bulk_create([
        models.PlanCable(
            parameter=parameter,
            cable_type=cable.get('cable_type') or 'load',
            specification=cable.get('specification') or '',
            length=cable.get('length') or 0,
            count=cable.get('count') or 0,
            remark=cable.get('remark') or '',
        ) for cable in cables
    ])
    return parameter


def apply_parsed_parameters(parameter, parsed):
    """把备注识别结果补到项目参数上；已有非默认值不覆盖，缺失字段用默认值。"""
    changed = []
    for field in PROJECT_PARAMETER_DEFAULTS:
        if field == 'cable_set_count':
            continue
        value = parsed.get(field)
        default = PROJECT_PARAMETER_DEFAULTS[field]
        current = getattr(parameter, field)
        if value and (not current or current == default):
            if current != value:
                setattr(parameter, field, value)
                changed.append(field)
        elif not current:
            setattr(parameter, field, default)
            changed.append(field)

    parsed_sets = parsed.get('cable_set_count')
    current_sets = parameter.cable_set_count
    if parsed_sets and (not current_sets or current_sets == 1):
        if current_sets != parsed_sets:
            parameter.cable_set_count = parsed_sets
            changed.append('cable_set_count')
    elif not current_sets:
        parameter.cable_set_count = 1
        changed.append('cable_set_count')

    if parameter.is_delete:
        parameter.is_delete = False
        changed.append('is_delete')
    if changed:
        parameter.save()

    if parsed.get('cables') and not parameter.cables.exists():
        models.PlanCable.objects.bulk_create([
            models.PlanCable(
                parameter=parameter,
                cable_type=cable.get('cable_type') or 'load',
                specification=cable.get('specification') or '',
                length=cable.get('length') or 0,
                count=cable.get('count') or 0,
                remark=cable.get('remark') or '',
            ) for cable in parsed['cables']
        ])
        changed.append('cables')
    return changed


def merge_reserve_parameters(batch, contract):
    """备用编号关联合同后，把项目参数跟着挂到合同上。"""
    reserve_parameter = models.PlanProjectParameter.objects.filter(
        reserve_batch=batch, is_delete=False).first()
    if reserve_parameter is None:
        return
    contract_parameter = models.PlanProjectParameter.objects.filter(
        contract=contract).first()
    if contract_parameter is None:
        reserve_parameter.contract = contract
        reserve_parameter.reserve_batch = None
        reserve_parameter.save(update_fields=[
            'contract', 'reserve_batch', 'update_time'])
        return
    if contract_parameter.is_delete:
        contract_parameter.is_delete = False
        contract_parameter.save(update_fields=['is_delete', 'update_time'])

    changed = []
    for field in PARAMETER_FIELDS:
        contract_value = getattr(contract_parameter, field)
        reserve_value = getattr(reserve_parameter, field)
        if field == 'cable_set_count':
            if reserve_value and reserve_value != contract_value and contract_value in (None, 0, 1):
                setattr(contract_parameter, field, reserve_value)
                changed.append(field)
            continue
        if not contract_value and reserve_value:
            setattr(contract_parameter, field, reserve_value)
            changed.append(field)
    if changed:
        contract_parameter.save(update_fields=changed + ['update_time'])
    if not contract_parameter.cables.exists():
        reserve_parameter.cables.update(parameter=contract_parameter)
    reserve_parameter.delete()
