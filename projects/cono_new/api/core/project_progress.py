"""项目进度聚合：把生产计划、图纸、任务、铭牌、装箱清单和发货单
汇总成「项目 -> 阶段 -> 产品」结构。

这里不写业务数据：BOM、采购、入库都不建独立台账。BOM/采购自动通过，
入库以项目铭牌记录为准。
"""
from collections import defaultdict

from django.utils import timezone

from api.core import models
from api.core.project_files import (
    ELECTRICAL_FOLDER_KEYWORDS, ELECTRICAL_FOLDER_NAMES,
    MECHANICAL_FOLDER_KEYWORDS, MECHANICAL_FOLDER_NAMES,
    contract_folder, folder_files_info,
)

PHASES = (
    ('plan', '生产计划'),
    ('preparation', '项目筹备'),
    ('purchase', '采购'),
    ('production', '生产中'),
    ('packaging', '包装入库'),
    ('shipping', '客户发货'),
)

PHASE_LABELS = dict(PHASES)
PHASE_STATUS_DISPLAY = {
    'plan': '生产计划',
    'preparation': '项目筹备',
    'purchase': '待采购',
    'production': '生产中',
    'packaging': '包装入库',
    'shipping': '待发货',
    'completed': '已完成',
    'blocked': '阻塞',
}

PROJECT_STAGES = (
    ('plan', 'plan', '生产计划制定'),
    ('bom', 'preparation', '生产BOM'),
    ('electrical', 'preparation', '电气图纸'),
    ('mechanical', 'preparation', '机械图纸'),
    ('purchase', 'purchase', '采购确认'),
    ('accessory_task', 'production', '派附件生产任务单'),
    ('power_packing', 'shipping', '电源装箱清单'),
    ('accessory_packing', 'shipping', '附件装箱清单'),
)

PRODUCT_STAGES = (
    ('main_task', 'production', '派生产任务单'),
    ('nameplate', 'packaging', '包装入库完成'),
    ('shipment', 'shipping', '客户发货'),
)

# 只统计可管控节点；BOM/采购是自动节点，不参与完成度。
PROGRESS_WEIGHTS = {
    'plan': 10,
    'electrical': 15,
    'mechanical': 15,
    'accessory_task': 5,
    'main_task': 20,
    'nameplate': 15,
    'power_packing': 5,
    'accessory_packing': 5,
    'shipment': 10,
}


def project_key(plan):
    if plan.contract_id:
        return 'contract:%s' % plan.contract_id
    if plan.reserve_batch_id:
        return 'reserve:%s' % plan.reserve_batch_id
    return 'plan:%s' % plan.id


def _iso(value):
    return value.isoformat() if value else None


def _date(value):
    if not value:
        return None
    if hasattr(value, 'date'):
        return value.date()
    return value


def _stage(code, label, phase, done=False, date=None, auto=True, note='',
           evidence=None, sort=0, applicable=True):
    return {
        'code': code,
        'label': label,
        'phase': phase,
        'status': 'done' if done else 'pending',
        'done': bool(done),
        'applicable': bool(applicable),
        'auto': bool(auto),
        'source': 'auto',
        'date': _iso(date),
        'note': note,
        'evidence': evidence or {},
        'sort': sort,
    }


def _skipped_stage(code, label, phase, note, sort=0):
    stage = _stage(
        code, label, phase, done=True, note=note, sort=sort, applicable=False)
    stage['status'] = 'skipped'
    return stage


def _first_doc(docs, prefix):
    for doc in docs:
        if (doc.filename or '').startswith(prefix):
            return doc
    return None


def _docs_folder_info(contract, docs, folder_names, keywords=()):
    """从已批量加载的文件索引判断图纸目录，避免逐项目扫共享盘。"""
    names = set(folder_names)
    base = contract_folder(contract) if contract else ''
    has_files = False
    latest = None
    for doc in docs:
        relative = (doc.relative_path or '').replace('\\', '/')
        if base and relative.startswith(base + '/'):
            relative = relative[len(base) + 1:]
        dirs = relative.split('/')[:-1]
        matched = any(part in names for part in dirs)
        if not matched and keywords:
            matched = any(
                any(keyword in part for keyword in keywords)
                for part in dirs)
        if not matched:
            continue
        has_files = True
        if doc.mtime and (latest is None or doc.mtime > latest):
            latest = doc.mtime
    return has_files, latest


def _has_cables(contract):
    if contract is None:
        return False
    return models.PlanCable.objects.filter(
        parameter__contract=contract, is_delete=False).exists()


def _doc_date(doc):
    return _date(doc.mtime) if doc and doc.mtime else None


def _sum_delivered(deliveries):
    return sum((item.quantity or 0) for item in deliveries)


def _delivery_date(deliveries):
    dates = [item.date for item in deliveries if item.date]
    return max(dates) if dates else None


def _stage_done(stages, code):
    for stage in stages:
        if stage['code'] == code:
            return stage['done']
    return False


def _product_payload(plan, tasks, deliveries, nameplates):
    task_date = min((t.date for t in tasks if t.date), default=None)
    delivery_total = _sum_delivered(deliveries)
    delivered = plan.quantity and delivery_total >= plan.quantity
    delivery_date = _delivery_date(deliveries) if delivered else None
    nameplate = nameplates[0] if nameplates else None
    nameplate_date = _date(nameplate.create_time) if nameplate else None

    stages = [
        _stage(
            'main_task', '派生产任务单', 'production',
            done=bool(tasks), date=task_date,
            note='已派 %s 台/套' % sum((t.quantity or 0) for t in tasks) if tasks else '',
        ),
        _stage(
            'nameplate', '包装入库完成', 'packaging',
            done=bool(nameplate), date=nameplate_date,
            note='铭牌记录生成即视为包装入库完成' if nameplate else '',
            evidence={'nameplate_id': nameplate.id} if nameplate else {},
        ),
        _stage(
            'shipment', '客户发货', 'shipping',
            done=bool(delivered), date=delivery_date,
            note='已发 %s / %s' % (delivery_total, plan.quantity or 0),
        ),
    ]
    percent = 0
    percent += 40 if stages[0]['done'] else 0
    percent += 30 if stages[1]['done'] else 0
    percent += 30 if stages[2]['done'] else 0

    return {
        'id': plan.id,
        'plan_number': plan.plan_number,
        'productcategory_name': (
            plan.productcategory.name if plan.productcategory_id else ''),
        'product_model': plan.product.model if plan.product_id else '',
        'quantity': plan.quantity,
        'unit_display': plan.get_unit_display(),
        'production_man_name': (
            plan.production_man.username if plan.production_man_id else ''),
        'delivered_quantity': delivery_total,
        'is_delivered': bool(delivered),
        'progress_percent': percent,
        'has_main_task': bool(tasks),
        'has_nameplate': bool(nameplate),
        'has_delivery': bool(delivered),
        'stages': stages,
    }


def _phase_payload(key, label, stages, done, product_stages=None):
    return {
        'key': key,
        'label': label,
        'status': 'done' if done else ('in_progress' if any(
            item['done'] for item in stages) else 'pending'),
        'done': bool(done),
        'stages': stages,
        'products': product_stages or [],
    }


def build_project_payload(plans, docs=None, tasks=None, deliveries=None,
                          nameplates=None, cable_contract_ids=None,
                          verify_files=False):
    """构建一个项目的进度数据。

    调用方应尽量批量传入 docs/tasks/deliveries/nameplates，避免逐项目查询。
    """
    plans = sorted(plans, key=lambda item: item.id)
    if not plans:
        return None
    contract = plans[0].contract
    reserve_batch = plans[0].reserve_batch
    project_number = (
        contract.contract_number if contract else
        reserve_batch.code if reserve_batch else plans[0].plan_number)
    customer = contract.customer if contract else None
    customer_name = (
        (customer.company_name if customer and customer.company_name
         else '客户 #%s' % customer.id) if customer else '')
    today = timezone.localdate()

    docs = list(docs or [])
    tasks_by_plan = tasks or {}
    deliveries_by_plan = deliveries or {}
    nameplates_by_plan = nameplates or {}

    electrical, electrical_at = (False, None)
    mechanical, mechanical_at = (False, None)
    if contract:
        if verify_files:
            electrical, electrical_at = folder_files_info(
                contract, ELECTRICAL_FOLDER_NAMES, ELECTRICAL_FOLDER_KEYWORDS)
            mechanical, mechanical_at = folder_files_info(
                contract, MECHANICAL_FOLDER_NAMES, MECHANICAL_FOLDER_KEYWORDS)
        else:
            electrical, electrical_at = _docs_folder_info(
                contract, docs, ELECTRICAL_FOLDER_NAMES,
                ELECTRICAL_FOLDER_KEYWORDS)
            mechanical, mechanical_at = _docs_folder_info(
                contract, docs, MECHANICAL_FOLDER_NAMES,
                MECHANICAL_FOLDER_KEYWORDS)

    accessory_task_doc = _first_doc(docs, '附件生产任务单-')
    power_packing_doc = _first_doc(docs, '电源装箱清单-')
    accessory_packing_doc = _first_doc(docs, '附件装箱清单-')
    accessory_required = (
        contract.id in cable_contract_ids
        if contract is not None and cable_contract_ids is not None
        else _has_cables(contract))

    all_tasks = [
        task for plan in plans for task in tasks_by_plan.get(plan.id, [])]
    main_task_date = min(
        (task.date for task in all_tasks if task.date), default=None)
    plan_date = min(
        (plan.effective_date for plan in plans if plan.effective_date),
        default=None)
    planned_delivery = min(
        (plan.delivery_date for plan in plans if plan.delivery_date),
        default=None)

    project_stages = [
        _stage('plan', '生产计划制定', 'plan', True, plan_date,
               note='已生成 %s 条生产计划' % len(plans), sort=10),
        _stage('bom', '生产BOM', 'preparation', True, plan_date,
               note='暂不管理，自动通过', sort=20),
        _stage('electrical', '电气图纸', 'preparation', electrical,
               _date(electrical_at), sort=30),
        _stage('mechanical', '机械图纸', 'preparation', mechanical,
               _date(mechanical_at), sort=40),
        _stage('purchase', '采购确认', 'purchase', bool(all_tasks),
               main_task_date, note='随主生产任务自动确认', sort=50),
        (_stage(
            'accessory_task', '派附件生产任务单', 'production',
            bool(accessory_task_doc), _doc_date(accessory_task_doc),
            note='附件任务单 PDF 已生成' if accessory_task_doc else '',
            sort=60,
        ) if accessory_required else _skipped_stage(
            'accessory_task', '派附件生产任务单', 'production',
            '无附件线缆，不适用', sort=60)),
        _stage('power_packing', '电源装箱清单', 'shipping',
               bool(power_packing_doc), _doc_date(power_packing_doc),
               note=power_packing_doc.filename if power_packing_doc else '',
               sort=70),
        (_stage(
            'accessory_packing', '附件装箱清单', 'shipping',
            bool(accessory_packing_doc), _doc_date(accessory_packing_doc),
            note=accessory_packing_doc.filename if accessory_packing_doc else '',
            sort=80,
        ) if accessory_required else _skipped_stage(
            'accessory_packing', '附件装箱清单', 'shipping',
            '无附件线缆，不适用', sort=80)),
    ]

    products = [
        _product_payload(
            plan,
            tasks_by_plan.get(plan.id, []),
            deliveries_by_plan.get(plan.id, []),
            nameplates_by_plan.get(plan.id, []),
        )
        for plan in plans
    ]

    def project_done(code):
        return _stage_done(project_stages, code)

    def product_done(code):
        return all(
            any(stage['code'] == code and stage['done']
                for stage in product['stages'])
            for product in products
        )

    prep_done = all(project_done(code) for code in (
        'bom', 'electrical', 'mechanical'))
    packaging_started = product_done('nameplate')
    shipping_started = bool(power_packing_doc or accessory_packing_doc)
    production_done = project_done('accessory_task') and product_done('main_task')
    packaging_done = packaging_started
    delivery_done = product_done('shipment')
    shipping_done = delivery_done
    phase_done = {
        'plan': project_done('plan'),
        'preparation': prep_done,
        'purchase': project_done('purchase'),
        'production': production_done,
        'packaging': packaging_done,
        'shipping': shipping_done,
    }

    phase_products = {
        'production': [
            {'id': product['id'], 'plan_number': product['plan_number'],
             'label': product['product_model'], 'done': any(
                 stage['code'] == 'main_task' and stage['done']
                 for stage in product['stages'])}
            for product in products
        ],
        'packaging': [
            {'id': product['id'], 'plan_number': product['plan_number'],
             'label': product['product_model'], 'done': any(
                 stage['code'] == 'nameplate' and stage['done']
                 for stage in product['stages'])}
            for product in products
        ],
        'shipping': [
            {'id': product['id'], 'plan_number': product['plan_number'],
             'label': product['product_model'], 'done': product['is_delivered']}
            for product in products
        ],
    }
    phases = [
        _phase_payload(
            'plan', PHASE_LABELS['plan'],
            [stage for stage in project_stages if stage['phase'] == 'plan'],
            phase_done['plan'],
        ),
        _phase_payload(
            'preparation', PHASE_LABELS['preparation'],
            [stage for stage in project_stages if stage['phase'] == 'preparation'],
            phase_done['preparation'],
        ),
        _phase_payload(
            'purchase', PHASE_LABELS['purchase'],
            [stage for stage in project_stages if stage['phase'] == 'purchase'],
            phase_done['purchase'],
        ),
        _phase_payload(
            'production', PHASE_LABELS['production'],
            [stage for stage in project_stages if stage['phase'] == 'production'],
            phase_done['production'], phase_products['production'],
        ),
        _phase_payload(
            'packaging', PHASE_LABELS['packaging'],
            [stage for stage in project_stages if stage['phase'] == 'packaging'],
            phase_done['packaging'], phase_products['packaging'],
        ),
        _phase_payload(
            'shipping', PHASE_LABELS['shipping'],
            [stage for stage in project_stages if stage['phase'] == 'shipping'],
            phase_done['shipping'], phase_products['shipping'],
        ),
    ]

    current_phase = 'completed'
    if not delivery_done:
        for key in ('plan', 'preparation', 'purchase'):
            if not phase_done[key]:
                current_phase = key
                break
        else:
            # 先有包装入库（铭牌）记录才进入待发货；只有装箱清单不算入库。
            if packaging_started and shipping_started:
                current_phase = 'shipping'
            elif packaging_started:
                current_phase = 'packaging'
            else:
                current_phase = 'production'

    def average_product_stage(code):
        if not products:
            return 0
        return sum(
            1 for product in products
            if any(stage['code'] == code and stage['done']
                   for stage in product['stages'])
        ) / len(products)

    weighted = 0.0
    total_weight = 0.0

    def add_project_stage(code):
        nonlocal weighted, total_weight
        stage = next(
            item for item in project_stages if item['code'] == code)
        if not stage['applicable']:
            return
        weight = PROGRESS_WEIGHTS[code]
        total_weight += weight
        if stage['done']:
            weighted += weight

    def add_product_stage(code):
        nonlocal weighted, total_weight
        weight = PROGRESS_WEIGHTS[code]
        total_weight += weight
        weighted += weight * average_product_stage(code)

    for code in (
            'plan', 'electrical', 'mechanical', 'accessory_task',
            'power_packing', 'accessory_packing'):
        add_project_stage(code)
    for code in ('main_task', 'nameplate', 'shipment'):
        add_product_stage(code)
    progress = (weighted / total_weight * 100) if total_weight else 0
    if delivery_done:
        progress = 100

    delivery_dates = [
        _delivery_date(deliveries_by_plan.get(plan.id, []))
        for plan in plans
        if deliveries_by_plan.get(plan.id)
    ]
    delivery_dates = [value for value in delivery_dates if value]
    actual_delivery = max(delivery_dates) if delivery_done and delivery_dates else None
    undelivered_dates = [
        plan.delivery_date for plan in plans
        if plan.delivery_date and not any(
            product['id'] == plan.id and product['is_delivered']
            for product in products)
    ]
    nearest_delivery = min(undelivered_dates) if undelivered_dates else None
    days_to_delivery = (
        (nearest_delivery - today).days if nearest_delivery else None)
    is_overdue = bool(nearest_delivery and nearest_delivery < today)

    missing_drawings = []
    if not electrical:
        missing_drawings.append('电气图纸')
    if not mechanical:
        missing_drawings.append('机械图纸')

    # 只展示当前阶段缺的内容，避免在“生产中”看到包装、发货等后续阶段事项。
    missing_by_phase = {
        'preparation': list(missing_drawings),
        'purchase': [],
        'production': [],
        'packaging': [],
        'shipping': [],
    }
    # 采购确认随主生产任务自动完成，所以派任务单是待采购阶段的缺失项。
    if not all(any(stage['code'] == 'main_task' and stage['done']
                   for stage in product['stages']) for product in products):
        missing_by_phase['purchase'].append('派生产任务单')
    if accessory_required and not accessory_task_doc:
        missing_by_phase['production'].append('派附件生产任务单')
    if not all(any(stage['code'] == 'nameplate' and stage['done']
                   for stage in product['stages']) for product in products):
        missing_by_phase['packaging'].append('包装入库完成')
    if not power_packing_doc:
        missing_by_phase['shipping'].append('电源装箱清单')
    if accessory_required and not accessory_packing_doc:
        missing_by_phase['shipping'].append('附件装箱清单')
    if not delivery_done:
        missing_by_phase['shipping'].append('客户发货')
    missing = missing_by_phase.get(current_phase, [])

    nameplate_dates = [
        stage['date']
        for product in products
        for stage in product['stages']
        if stage['code'] == 'nameplate' and stage['date']
    ]
    packaged_at = max(nameplate_dates) if nameplate_dates else None

    return {
        'id': project_key(plans[0]),
        'workflow_id': None,
        'project_number': project_number,
        'contract_id': contract.id if contract else None,
        'reserve_batch_id': reserve_batch.id if reserve_batch else None,
        'has_contract': bool(contract),
        'customer_id': customer.id if customer else None,
        'customer_name': customer_name,
        'product_count': len(plans),
        'plans_count': len(plans),
        'effective_date': _iso(plan_date),
        'delivery_date': _iso(planned_delivery),
        'production_man_name': (
            plans[0].production_man.username if plans[0].production_man_id else ''),
        'has_electrical': bool(electrical),
        'has_mechanical': bool(mechanical),
        'accessory_required': accessory_required,
        'has_task': bool(all_tasks),
        'has_delivery': delivery_done,
        'progress_status': current_phase,
        'progress_status_display': PHASE_STATUS_DISPLAY.get(
            current_phase, current_phase),
        'progress_percent': round(progress),
        'current_phase': current_phase,
        'current_phase_display': PHASE_STATUS_DISPLAY.get(
            current_phase, current_phase),
        'is_overdue': is_overdue,
        'days_to_delivery': days_to_delivery,
        'actual_delivery': _iso(actual_delivery),
        'missing_drawings': missing_drawings,
        'milestones': {
            'plan_created': _iso(plan_date),
            'bom_confirmed': _iso(plan_date),
            'electrical_uploaded': _iso(_date(electrical_at)),
            'mechanical_uploaded': _iso(_date(mechanical_at)),
            'purchase_confirmed': _iso(main_task_date),
            'task_created': _iso(main_task_date),
            'packaged': packaged_at,
            'delivery_created': _iso(actual_delivery),
        },
        'missing_items': missing,
        'stages': project_stages,
        'phases': phases,
        'products': products,
    }
