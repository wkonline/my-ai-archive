import pandas as pd
from django.shortcuts import render, redirect, HttpResponse
from cono import models
from cono.tools.pagination import Pagination
from django.http import JsonResponse
from cono.tools.form import TaskModelForm,TaskModelForm
from cono.tools import plan_status
from django.db.models import Q, Exists, OuterRef, Sum
import datetime
from io import BytesIO

def task_list(request):
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')
    contract_number = request.GET.get('contract_number')
    keyword = request.GET.get('keyword')
    q = Q()
    if start_date and end_date:
        q &= Q(date__range=(start_date, end_date))
    if contract_number:
        q &= Q(contract__contract__contract_number__icontains=contract_number.strip())
    if keyword:
        q &= Q(productcategory__icontains=keyword.strip()) | Q(product__icontains=keyword.strip())
    queryset = models.ProductionTask.objects.filter(q).select_related(
        'contract__contract__customer', 'production_man',
    ).order_by('-date')
    page_object = Pagination(request, queryset)
    title = "生产任务单下派"
    context = {
        'title': title,
        "queryset": page_object.page_queryset,  # 分完页的数据
        "page_string": page_object.html(),  # 页码
        'start_date': start_date,
        'end_date': end_date,
        'contract_number': contract_number,
        'keyword': keyword,
    }
    groups = {}
    for task in page_object.page_queryset:
        plan = task.contract
        contract = plan.contract
        # 无合同计划用备用编号分组，key 必须与合同分组区分开，否则 id 会撞
        key = ('contract', contract.id) if contract else ('reserve', plan.reserve_batch_id)
        group = groups.setdefault(key, {
            'contract_number': plan.plan_number,
            'is_temp': plan.is_temp_plan,
            'customer': contract.customer.company_name if contract else '',
            'rows': [],
        })
        group['rows'].append(task)
    context['task_groups'] = list(groups.values())
    return render(request, 'task/task_list.html', context)

RESERVE_PREFIX = 'reserve:'

def _plans_with_remaining():
    """还有剩余可派量的计划。

    不能按状态筛：计划量 3、先派 2 台后状态就是「生产中」，按
    completed_status=待排产 过滤会让该计划掉出候选，剩下 1 台永远派不出去。
    """
    tasked = dict(models.ProductionTask.objects.filter(
        is_delete=False).values('contract_id').annotate(total=Sum('quantity')
        ).values_list('contract_id', 'total'))
    qs = models.Plan.objects.filter(is_delete=False).exclude(
        completed_status=models.Plan.STATUS_COMPLETED)
    ids = [p.id for p in qs.only('id', 'quantity')
           if (p.quantity or 0) - (tasked.get(p.id) or 0) > 0]
    return models.Plan.objects.filter(id__in=ids)


def _reserve_plans():
    """可派工的临时计划（无合同）备用编号，按生效日期倒序。"""
    rows = _plans_with_remaining().filter(
        contract__isnull=True,
        reserve_batch__isnull=False,
    ).select_related('reserve_batch').order_by('-effective_date')
    reserves = []
    for row in rows:
        if row.reserve_batch.code not in reserves:
            reserves.append(row.reserve_batch.code)
    return reserves

def task_add(request):
    now = datetime.datetime.now()
    plan_contract_ids = _plans_with_remaining().filter(
        contract__isnull=False,
    ).values_list('contract_id', flat=True).distinct()
    contracts = models.Contract.objects.filter(
        id__in=plan_contract_ids,
    ).order_by('-date')
    reserve_plans = _reserve_plans()
    title = "新派任务单"
    if request.method == "GET":
        context = {
            'contracts': contracts,
            'reserve_plans': reserve_plans,
            'title': title,
            'form_data': {
                'date': now.strftime('%Y-%m-%d'),
            },
        }
        return render(request, 'task/task_add_dynamic.html', context)

    selection = (request.POST.get('contract') or '').strip()
    reserve = selection[len(RESERVE_PREFIX):].strip() if selection.startswith(RESERVE_PREFIX) else ''
    plan = None
    if reserve:
        plan = models.Plan.objects.filter(
            reserve_batch__code=reserve, is_delete=False).first()
    elif selection:
        plan = models.Plan.objects.filter(contract_id=selection).first()
    task_date = request.POST.get('date') or now.strftime('%Y-%m-%d')
    productcategories = request.POST.getlist('productcategory')
    products = request.POST.getlist('product')
    order_quantities = request.POST.getlist('order_quantity')
    error = ''
    if plan is None:
        error = '请选择有效的项目编号'
    elif not any(p for p in products):
        error = '该项目未获取到产品明细，请先确认合同产品信息'

    if not error:
        created = 0
        touched_plans = {}
        for index, product in enumerate(products):
            if not product:
                continue
            try:
                quantity = int(order_quantities[index]) if index < len(order_quantities) else 0
            except (TypeError, ValueError):
                quantity = 0
            if quantity <= 0:
                error = '下单数量必须大于 0'
                break
            if reserve:
                task_plan = models.Plan.objects.filter(
                    reserve_batch__code=reserve,
                    is_delete=False,
                    product__model=product,
                ).first() or plan
            else:
                task_plan = models.Plan.objects.filter(
                    contract_id=selection,
                    product__model=product,
                ).first() or plan
            # 下单量不能超过该计划行的剩余可派量，否则「已派单」会大于「计划量」
            remaining = task_plan.quantity - plan_status.tasked_quantity(task_plan)
            if quantity > remaining:
                error = '{} 的下单数量 {} 超过剩余可派数量 {}'.format(
                    product, quantity, max(remaining, 0))
                break
            models.ProductionTask.objects.create(
                contract=task_plan,
                date=task_date,
                productcategory=productcategories[index] if index < len(productcategories) else '',
                product=product,
                quantity=quantity,
                production_man_id=request.info_dict_useid,
            )
            touched_plans[task_plan.id] = task_plan
            created += 1
        if not error and created:
            # 只重算真正被派到的那几行，不能按合同批量刷：同一合同下
            # 可能还有尚未派工的计划行，批量刷会把它们一起改成生产中。
            for plan_row in touched_plans.values():
                plan_status.refresh_plan_status(plan_row, allow_regress_from_completed=False)
            return redirect('/task/list/')

    return render(request, 'task/task_add_dynamic.html', {
        'contracts': contracts,
        'reserve_plans': reserve_plans,
        'title': title,
        'error': error,
        'form_data': request.POST,
    })
def task_delete(request):

    nid = request.GET.get('nid')
    row_object = models.ProductionTask.objects.get(id=nid)
    plan = row_object.contract
    row_object.is_delete = True
    row_object.save()
    # 不能无条件回退到「待排产」：该计划可能已经发过货，
    # 硬写 1 会让「部分完成」的计划状态与实际发货记录矛盾。
    plan_status.refresh_plan_status(plan, allow_regress_from_completed=False)
    return JsonResponse({'status': True})

def task_edit(request, nid):
    row_object = models.ProductionTask.objects.filter(pk=nid).first()
    if row_object is None:
        return redirect('/task/list/')
    if request.method == "GET":
        form = TaskModelForm(instance=row_object)
        return render(request, 'task/task_edit.html', {"form": form, "row_object": row_object, "title": "生产任务单编辑"})
    old_plan = row_object.contract
    form = TaskModelForm(data=request.POST, instance=row_object)
    if form.is_valid():
        task = form.save()
        plan_status.refresh_plan_status(old_plan, allow_regress_from_completed=False)
        if task.contract_id != old_plan.id:
            plan_status.refresh_plan_status(task.contract, allow_regress_from_completed=False)
        return redirect('/task/list/')

    return render(request, 'task/task_edit.html', {"form": form, "row_object": row_object, "title": "生产任务单编辑"})

def task_download_excel(request):
    tasks = models.ProductionTask.objects.all()
    data = [{
        '客户名称': task.customer,
        '服务编号': task.service,
        '维修人': task.repairman,
        '故障现象': task.fault_text,
        '故障原因': task.fault_reason,
        '维修方法': task.repair_method,
        '维修完成时间': task.repair_date,
    } for task in tasks]
    # 将数据转换为DataFrame
    df = pd.DataFrame(data)
    output = BytesIO()
    # 使用Pandas的to_excel方法将数据写入BytesIO对象
    # 这里使用了openpyxl作为Excel文件的写入引擎
    df.to_excel(output, index=False, engine='openpyxl')
    # 将BytesIO对象的指针回到起始位置
    output.seek(0)
    # 设置HTTP响应的内容类型为Excel文件
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    datetime_now = datetime.datetime.now().strftime("%Y%m%d")
    filename = f"task_data_{datetime_now}.xlsx"
    # filename = f"contract_data_2024.xlsx"
    # 提示下载文件而不是在浏览器中打开
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    # 返回响应对象给客户端
    return response