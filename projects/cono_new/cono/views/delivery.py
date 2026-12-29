import pandas as pd
import datetime
import json
from django.shortcuts import render, redirect
from django.db.models import OuterRef, Exists, Sum
from cono import models
from django.http import JsonResponse
from io import BytesIO
from cono.tools.form import DeliveryForm,UploadFileForm
from cono.tools.pagination import Pagination
from cono.tools.chart_data import monthly_series
from cono.tools.helper import save_receiver_as_contact
from cono.tools.plan_status import refresh_plan_status

def delivery_list(request):
    queryset = models.ProductDelivery.objects.filter(is_delete=False).select_related(
        'contract__contract', 'contract__contract__customer',
        'contract__reserve_batch', 'delivery_man',
    ).prefetch_related('contract__contract__customer__contacts').order_by('-date')
    page_object = Pagination(request, queryset)
    title = "发货流水单"

    today = datetime.date.today()
    chart_months = ['{}月'.format(month) for month in range(1, 13)]
    chart_values = [
        int(value) for value in monthly_series(
            models.ProductDelivery.objects.filter(is_delete=False), 'date', today.year, 'quantity')
    ]

    context = {
        'title': title,
        "queryset": page_object.page_queryset,  # 分完页的数据
        "page_string": page_object.html(),  # 页码
        'chart_months': json.dumps(chart_months, ensure_ascii=False),
        'chart_values': json.dumps(chart_values),
        'chart_total': sum(chart_values),
    }
    return render(request, 'delivery/delivery_list.html', context)

def delivery_add(request):
    customers = models.Customer.objects.filter(
        Exists(models.Contract.objects.filter(
            customer=OuterRef("pk"), payment_completed=False,
            shipping_completed=False))).order_by('company_name')
    if request.method == "GET":
        # 待排产也要保留：删掉发货记录后计划会退回待排产，合同必须重新出现在候选里。
        contracts = models.Plan.objects.filter(completed_status__in=(
            models.Plan.STATUS_PENDING, models.Plan.STATUS_PRODUCING,
            models.Plan.STATUS_PARTIAL),
        ).exclude(contract__shipping_completed=True)
        form= DeliveryForm()
        title = "新增发货单"
        context = {
            'form':form,
            'contracts': contracts,
            'customers': customers,
            'title': title,
        }
        return render(request, 'delivery/delivery_add.html', context)
    form = DeliveryForm(data=request.POST)
    plan = models.Plan.objects.filter(
        pk=request.POST.get('contract'),
    ).select_related('contract__customer').first()
    if plan is None:
        form.add_error(None, '请选择有效的项目编号')

    receiver = request.POST.get('receiver', '').strip()
    receiver_phone = request.POST.get('receiver_phone', '').strip()
    receiver_address = request.POST.get('receiver_address', '').strip()
    delivery_quantity = 0

    if plan and form.is_valid():
        try:
            delivery_quantity = int(request.POST.get('quantity') or 0)
        except (TypeError, ValueError):
            delivery_quantity = 0

        delivered_quantity = models.ProductDelivery.objects.filter(
            contract=plan,
        ).aggregate(total=Sum('quantity'))['total'] or 0
        remaining_quantity = max(plan.quantity - delivered_quantity, 0)

        if delivery_quantity <= 0:
            form.add_error(None, '发货数量必须大于 0')
        elif delivery_quantity > remaining_quantity:
            form.add_error(None, '发货数量不能大于剩余计划数量 {}'.format(remaining_quantity))

    customer = None
    if plan and form.is_valid():
        customer = plan.contract.customer if plan.contract else None
        if customer is None:
            form.add_error(None, '该项目未关联合同，无法从合同带出客户')

    if plan and customer and form.is_valid():
        instance = form.save(commit=False)
        instance.contract = plan
        instance.productcategory = request.POST.get('productcategory')
        instance.product = request.POST.get('product')
        instance.quantity = delivery_quantity
        instance.delivery_man_id = request.info_dict_useid
        if not receiver:
            receiver = customer.primary_contact_name
        if not receiver_phone:
            receiver_phone = customer.primary_contact_phone
        instance.receiver = receiver
        instance.receiver_phone = receiver_phone
        instance.receiver_address = receiver_address
        instance.save()

        if request.POST.get('save_as_contact'):
            save_receiver_as_contact(customer, receiver, receiver_phone)

        refresh_plan_status(plan)
        return redirect('/delivery/list/')

    title = "新增发货单"
    # 部分完成的计划还要继续发货，必须留在候选里
    contracts = models.Plan.objects.filter(completed_status__in=(
        models.Plan.STATUS_PRODUCING, models.Plan.STATUS_PARTIAL))
    return render(request, 'delivery/delivery_add.html', {
        'form': form,
        'contracts': contracts,
        'customers': customers,
        'title': title,
    })

def customer_info(request):
    """按客户 ID 返回收货信息，附带该客户的全部联系人。

    一个客户可能有多位联系人，前端据此让用户挑选收货人；只有一位时不显示
    选择器，直接用主联系人。已有发货单保留自己的快照，不被这里覆盖。
    """
    customer = models.Customer.objects.filter(
        pk=request.GET.get('customer') or None,
    ).prefetch_related('contacts').first()
    if not customer:
        return JsonResponse({'contact_person': '', 'phone': '', 'address': '', 'contacts': []})
    return JsonResponse({
        'contact_person': customer.primary_contact_name,
        'phone': customer.primary_contact_phone,
        'address': customer.address or '',
        'contacts': [
            {
                'name': contact.name,
                'phone': contact.phone or '',
                'title': contact.title or '',
                'is_primary': contact.is_primary,
            }
            for contact in customer.contacts.all()
        ],
    })

def _refresh_plan_delivery_status(plan):
    """按累计发货数量刷新生产计划的完结状态。"""
    refresh_plan_status(plan)


def _clear_stale_shipping_completed(contract):
    """发货减少后撤销已不成立的「发货完结」历史标记。"""
    if contract is None or not contract.shipping_completed:
        return
    from api.core.views.production import _delivery_product_rows
    if any(row['remaining'] > 0 for row in _delivery_product_rows(contract)):
        contract.shipping_completed = False
        contract.save(update_fields=['shipping_completed'])


def delivery_delete(request):
    nid = request.GET.get('nid')
    row_object = models.ProductDelivery.objects.get(id=nid)
    plan = row_object.contract
    row_object.is_delete = True
    row_object.save()
    _refresh_plan_delivery_status(plan)
    _clear_stale_shipping_completed(plan.contract if plan else None)
    return JsonResponse({'status': True})

def delivery_edit(request, nid):
    title = "编辑发货单"
    row_object = models.ProductDelivery.objects.filter(id=nid).select_related(
        'contract__contract__customer',
    ).prefetch_related('contract__contract__customer__contacts').first()
    if row_object is None:
        return redirect('/delivery/list/')
    customers = models.Customer.objects.filter(
        Exists(models.Contract.objects.filter(
            customer=OuterRef("pk"), payment_completed=False))).order_by('company_name')
    contracts = models.Plan.objects.filter(completed_status__in=(
        models.Plan.STATUS_PRODUCING, models.Plan.STATUS_PARTIAL))
    if request.method == "GET":
        form = DeliveryForm(instance=row_object)
        context = {
            'form': form,
            'row_object': row_object,
            'contracts': contracts,
            'customers': customers,
            'title': title,
        }
        return render(request, 'delivery/delivery_edit.html', context)

    form = DeliveryForm(data=request.POST, instance=row_object)
    receiver = request.POST.get('receiver', '').strip()
    receiver_phone = request.POST.get('receiver_phone', '').strip()
    receiver_address = request.POST.get('receiver_address', '').strip()
    delivery_quantity = 0
    try:
        delivery_quantity = int(request.POST.get('quantity') or 0)
    except (TypeError, ValueError):
        delivery_quantity = 0

    if row_object and form.is_valid():
        plan = models.Plan.objects.filter(
            pk=request.POST.get('contract'),
        ).select_related('contract__customer').first()
        if plan is None:
            form.add_error(None, '请选择有效的项目编号')
        else:
            # 已发货量 = 当前记录数量 + 其他记录数量
            other_delivered = (
                models.ProductDelivery.objects.filter(contract=plan, is_delete=False)
                .exclude(id=row_object.id).aggregate(total=Sum('quantity'))['total'] or 0
            )
            total_delivered = other_delivered + (row_object.quantity or 0)
            remaining_quantity = max(plan.quantity - total_delivered, 0)
            new_total = other_delivered + delivery_quantity
            if delivery_quantity <= 0:
                form.add_error(None, '发货数量必须大于 0')
            elif new_total > plan.quantity:
                form.add_error(None, '发货数量不能超出合同总数 {}'.format(plan.quantity))

    if row_object and form.is_valid() and not form.errors:
        plan = models.Plan.objects.filter(
            pk=request.POST.get('contract'),
        ).select_related('contract__customer').first()
        customer = plan.contract.customer if plan and plan.contract else None
        if customer is None:
            form.add_error(None, '该项目未关联合同，无法从合同带出客户')

    if row_object and form.is_valid() and not form.errors:
        instance = form.save(commit=False)
        instance.contract = plan
        instance.productcategory = request.POST.get('productcategory')
        instance.product = request.POST.get('product')
        instance.quantity = delivery_quantity
        if not receiver:
            receiver = customer.primary_contact_name
        if not receiver_phone:
            receiver_phone = customer.primary_contact_phone
        instance.receiver = receiver
        instance.receiver_phone = receiver_phone
        instance.receiver_address = receiver_address
        instance.save()

        if request.POST.get('save_as_contact'):
            save_receiver_as_contact(customer, receiver, receiver_phone)

        refresh_plan_status(plan)
        _clear_stale_shipping_completed(plan.contract if plan else None)
        return redirect('/delivery/list/')

    context = {
        'form': form,
        'row_object': row_object,
        'contracts': contracts,
        'customers': customers,
        'title': title,
    }
    return render(request, 'delivery/delivery_edit.html', context)

def delivery_multi(request):

    if request.method == 'POST':
        form = UploadFileForm(request.POST, request.FILES)
        title = "文件上传成功，数据已保存到数据库！"
        if form.is_valid():
            uploaded_file = request.FILES['file']
            df = pd.read_excel(uploaded_file)
            contract_dict = {
                s.plan_number: s for s in models.Plan.objects.select_related(
                    'contract', 'reserve_batch') if s.plan_number}
            productcategory_dict = {s.name: s for s in models.ProductCategory.objects.all()}
            product_dict = {s.model: s for s in models.Product.objects.all()}
            for index, row in df.iterrows():
                contract = row['合同编号'],
                contract = contract[0]
                productcategory=row['产品名称'],
                productcategory = productcategory[0]
                product=row['规格型号'],
                product = product[0]
                data = {
                    'date':row['交货日期'],
                }
                form = DeliveryForm(data)
                print( form.errors)
                if form.is_valid():
                    plan = contract_dict[contract]
                    form.instance.contract = plan
                    form.instance.productcategory = productcategory_dict[productcategory]
                    form.instance.product = product_dict[product]
                    form.instance.quantity = row['数量']
                    form.instance.delivery_man_id = 17
                    form.save()
            return render(request, 'success.html', {'title': title, 'url_path': '/delivery/list/'})
    return redirect("/delivery/list/")

def delivery_download_excel(request):
    deliveries = models.ProductDelivery.objects.select_related(
        'contract__contract__customer', 'contract', 'delivery_man',
    ).prefetch_related('contract__contract__customer__contacts').all().order_by('-date')
    data = []
    for delivery in deliveries:
        contract = delivery.contract.contract if delivery.contract else None
        customer = contract.customer if contract else None
        data.append({
            '客户名称': customer.company_name if customer else '',
            '发货日期': delivery.date,
            '项目编号': delivery.contract.plan_number if delivery.contract else '',
            '产品名称': delivery.productcategory,
            '产品型号': delivery.product,
            '数量': delivery.quantity,
            '收货人': delivery.receiver or (
                customer.primary_contact_name if customer else ''),
            '收货人联系电话': delivery.receiver_phone or (
                customer.primary_contact_phone if customer else ''),
            '收货地址等': delivery.receiver_address or (
                customer.address if customer else ''),
            '发货人': delivery.delivery_man.username,
        })
    df = pd.DataFrame(data)
    output = BytesIO()
    df.to_excel(output, index=False, engine='openpyxl')
    output.seek(0)
    response = HttpResponse(
        output.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    import datetime
    filename = f"delivery_data_{datetime.datetime.now().strftime('%Y%m%d')}.xlsx"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
