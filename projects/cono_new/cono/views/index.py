import json
from django.db.models import Q, Sum
from django.db.models import Count
from django.db.models.functions import TruncMonth
from cono import models
from django.shortcuts import render
from datetime import date
from cono.tools.auth_profile import (
    MENU_GROUPS,
    MENU_GROUP_ORDER,
    filter_allowed_menus,
    get_effective_menus,
    get_session_permissions,
    menu_entry_url,
)


def _amount(queryset, field='amount'):
    return queryset.aggregate(total=Sum(field))['total'] or 0




def home(request):
    permissions = get_session_permissions(request.info_dict_role, request.info_dict_useid)
    today = date.today()
    month_start = today.replace(day=1)
    next_month = date(today.year + 1, 1, 1) if today.month == 12 else date(today.year, today.month + 1, 1)
    quarter_month = ((today.month - 1) // 3) * 3 + 1
    quarter_start = date(today.year, quarter_month, 1)
    quarter_end = (
        date(today.year + 1, 1, 1)
        if quarter_month == 10
        else date(today.year, quarter_month + 3, 1)
    )
    year_start = date(today.year, 1, 1)
    next_year = date(today.year + 1, 1, 1)

    # 先按权限判定各模块是否可见，未授权的模块不做任何查询，
    # 避免无关数据被读取并写入模板上下文。
    can_contract = 'contract_list' in permissions
    can_quotation = 'quotation_list' in permissions
    can_collection = 'collection_list' in permissions
    can_invoice = 'invoice_list' in permissions
    can_delivery = 'delivery_list' in permissions
    can_plan = 'plan_list' in permissions
    can_customer = 'customer_list' in permissions
    can_service = 'service_list' in permissions
    can_servicedetail = 'servicedetail_list' in permissions
    can_return_product = 'return_product_list' in permissions
    can_chart = bool(
        {'chart_list', 'chart_bar', 'chart_bar2', 'chart_pie', 'chart_line', 'highcharts'} & permissions
    )

    contract_stats = {'total_count': 0, 'total_amount': 0}
    year_contract_stats = {'total_count': 0, 'total_amount': 0}
    month_collection_amount = month_collection_count = 0
    quarter_collection_amount = quarter_collection_count = 0
    month_invoice_amount = month_invoice_count = 0
    month_delivery_count = month_delivery_qty = 0
    pending_plans = 0
    customer_count = 0
    recent_contracts = []
    recent_quotations = []
    recent_collections = []
    recent_invoices = []
    recent_deliveries = []
    upcoming_plans = []
    recent_services = []
    recent_servicedetails = []
    recent_return_products = []
    monthly_labels = []
    monthly_collection_values = []
    monthly_invoice_values = []
    plan_status_labels = []
    plan_status_values = []
    category_sales_labels = []
    category_sales_values = []

    if can_contract:
        contract_stats = models.Contract.objects.filter(is_delete=False).aggregate(
            total_count=Count('id'),
            total_amount=Sum('total_price'),
        )
        year_contract_stats = models.Contract.objects.filter(
            is_delete=False,
            date__gte=year_start,
            date__lt=next_year,
        ).aggregate(
            total_count=Count('id'),
            total_amount=Sum('total_price'),
        )
        recent_contracts = models.Contract.objects.filter(is_delete=False).select_related(
            'customer',
            'customer__saler',
        ).order_by('-date', '-id')[:6]

    if can_quotation:
        recent_quotations = models.Quotation.objects.filter(is_delete=False).select_related(
            'customer',
        ).order_by('-date', '-id')[:6]

    if can_collection:
        month_collections = models.Collection.objects.filter(
            is_delete=False,
            date__gte=month_start,
            date__lt=next_month,
        )
        quarter_collections = models.Collection.objects.filter(
            is_delete=False,
            date__gte=quarter_start,
            date__lt=quarter_end,
        )
        month_collection_amount = _amount(month_collections)
        month_collection_count = month_collections.count()
        quarter_collection_amount = _amount(quarter_collections)
        quarter_collection_count = quarter_collections.count()
        recent_collections = models.Collection.objects.filter(is_delete=False).select_related(
            'contract__customer',
            'contract',
        ).order_by('-date', '-id')[:6]

    if can_invoice:
        month_invoices = models.Invoice.objects.filter(
            date__gte=month_start,
            date__lt=next_month,
        )
        month_invoice_amount = _amount(month_invoices)
        month_invoice_count = month_invoices.count()
        recent_invoices = models.Invoice.objects.select_related(
            'contract__customer',
            'contract',
        ).order_by('-date', '-id')[:6]

    if can_delivery:
        month_deliveries = models.ProductDelivery.objects.filter(
            is_delete=False,
            date__gte=month_start,
            date__lt=next_month,
        )
        month_delivery_count = month_deliveries.count()
        month_delivery_qty = month_deliveries.aggregate(total=Sum('quantity'))['total'] or 0
        recent_deliveries = models.ProductDelivery.objects.filter(is_delete=False).select_related(
            'contract__contract__customer',
            'contract',
            'delivery_man',
        ).order_by('-date', '-id')[:6]

    if can_plan:
        # 与新版 api/core/views/home.py 同一口径：以 completed_status 为准，
        # 并排除合同已软删的计划。completed 布尔值不跟手，不能用来计数。
        # 无合同计划（备用编号）也要算进来：contract 改可空后，裸的
        # contract__is_delete=False 会把 NULL 外键整批静默丢弃。
        pending_plan_qs = models.Plan.objects.filter(
            is_delete=False,
            completed_status__in=(
                models.Plan.STATUS_PENDING,
                models.Plan.STATUS_PRODUCING,
                models.Plan.STATUS_PARTIAL,
            ),
        ).filter(Q(contract__isnull=True) | Q(contract__is_delete=False))
        pending_plans = pending_plan_qs.count()
        upcoming_plans = pending_plan_qs.select_related(
            'contract',
            'productcategory',
            'product',
        ).order_by('delivery_date', 'id')[:6]
        status_counts = (
            models.Plan.objects.filter(is_delete=False)
            .filter(Q(contract__isnull=True) | Q(contract__is_delete=False))
            .values('completed_status')
            .annotate(total=Count('id'))
        )
        status_map = {row['completed_status']: row['total'] for row in status_counts}
        plan_status_labels = [label for _, label in models.Plan.STATUS_CHOICES]
        plan_status_values = [status_map.get(code, 0) for code, _ in models.Plan.STATUS_CHOICES]

    if can_service:
        recent_services = models.Service.objects.filter(is_delete=False).select_related(
            'customer',
            'productcategory',
            'product',
        ).order_by('-date', '-id')[:6]

    if can_servicedetail:
        recent_servicedetails = models.ServiceDetail.objects.filter(is_delete=False).select_related(
            'service__customer',
            'service',
            'productcategory',
            'product',
            'repairman',
        ).order_by('-repair_date', '-id')[:6]

    if can_return_product:
        recent_return_products = models.ReturnProduct.objects.filter(is_delete=False).select_related(
            'service__customer',
            'service',
            'user',
        ).order_by('-date', '-id')[:6]

    if can_customer:
        customer_count = models.Customer.objects.filter(is_delete=False).count()

    user = models.User.objects.filter(id=request.info_dict_useid).first()
    if user:
        menus = get_effective_menus(user)
    else:
        from django.conf import settings
        menus = settings.CONO_MENU.get(request.info_dict_role, [])

    # 只展示当前用户真正有权限访问的入口，避免出现点击后“无权访问”的链接。
    allowed_menus = filter_allowed_menus(menus, permissions)

    # 首页“全站栏目”沿用权限页的分组，避免首页和侧边栏/权限树各说各话。
    group_icons = {
        '业务单据': 'glyphicon-file',
        '生产交付': 'glyphicon-cog',
        '售后服务': 'glyphicon-wrench',
        '基础资料': 'glyphicon-book',
        '系统设置': 'glyphicon-lock',
    }
    menu_groups = []
    grouped_titles = set()
    for group_title in MENU_GROUP_ORDER:
        group_titles = set(MENU_GROUPS.get(group_title, ()))
        items = [
            {'title': item.get('title', ''), 'url': menu_entry_url(item)}
            for item in allowed_menus
            if item.get('title') in group_titles
        ]
        if not items:
            continue
        grouped_titles.update(item['title'] for item in items)
        menu_groups.append({
            'title': group_title,
            'icon': group_icons.get(group_title, 'glyphicon-th-large'),
            'items': items,
        })
    remaining_menus = [
        {'title': item.get('title', ''), 'url': menu_entry_url(item)}
        for item in allowed_menus
        if item.get('title') not in grouped_titles
    ]
    if remaining_menus:
        menu_groups.append({
            'title': '其他',
            'icon': 'glyphicon-th-large',
            'items': remaining_menus,
        })

    # 图表数据仅在具备统计权限时才查询
    year_labels = []
    year_amounts = []
    pie_labels = []
    pie_values = []
    if can_chart:
        # 全量年度合同业绩柱状图（从 2013 年开始）
        year_labels = [str(y) for y in range(2013, today.year + 1)]
        for year_label in year_labels:
            total = models.Contract.objects.filter(
                is_delete=False,
                date__year=int(year_label),
            ).aggregate(total=Sum('total_price'))['total'] or 0
            year_amounts.append(float(total))

        # 客户销售占比饼图（仅本年度，取前五名，其余合并为其他）
        customer_sales = models.Contract.objects.filter(
            is_delete=False,
            date__gte=year_start,
            date__lt=next_year,
        ).values(
            'customer__company_name',
        ).annotate(total=Sum('total_price')).order_by('-total')
        top_sales = list(customer_sales[:5])
        total_amount = sum(float(item['total'] or 0) for item in customer_sales)
        top_amount = sum(float(item['total'] or 0) for item in top_sales)
        pie_labels = [item['customer__company_name'] for item in top_sales]
        pie_values = [float(item['total'] or 0) for item in top_sales]
        if total_amount - top_amount > 0:
            pie_labels.append('其他')
            pie_values.append(round(total_amount - top_amount, 2))

        # 本年度产品分类销售 TOP6（横向柱状图）
        category_rows = (
            models.Contract_Product.objects.filter(
                contract__is_delete=False,
                contract__date__gte=year_start,
                contract__date__lt=next_year,
                contract_type='sale',
            ).values('category__name')
            .annotate(total=Sum('total_price'))
            .order_by('-total')[:6]
        )
        category_sales_labels = [row['category__name'] or '未分类' for row in category_rows]
        category_sales_values = [float(row['total'] or 0) for row in category_rows]

    if can_collection or can_invoice:
        month_points = []
        for offset in range(11, -1, -1):
            year = today.year
            month = today.month - offset
            while month <= 0:
                month += 12
                year -= 1
            monthly_labels.append('{}-{:02d}'.format(year, month))
            month_points.append((year, month))
        start_year, start_month = month_points[0]
        monthly_start = date(start_year, start_month, 1)
        monthly_collection_values = [0.0] * len(monthly_labels)
        monthly_invoice_values = [0.0] * len(monthly_labels)

        if can_collection:
            rows = models.Collection.objects.filter(
                is_delete=False,
                date__gte=monthly_start,
                date__lt=next_month,
            ).annotate(month=TruncMonth('date')).values('month').annotate(total=Sum('amount'))
            value_map = {
                row['month'].strftime('%Y-%m'): float(row['total'] or 0)
                for row in rows if row['month']
            }
            monthly_collection_values = [value_map.get(label, 0.0) for label in monthly_labels]

        if can_invoice:
            rows = models.Invoice.objects.filter(
                date__gte=monthly_start,
                date__lt=next_month,
            ).annotate(month=TruncMonth('date')).values('month').annotate(total=Sum('amount'))
            value_map = {
                row['month'].strftime('%Y-%m'): float(row['total'] or 0)
                for row in rows if row['month']
            }
            monthly_invoice_values = [value_map.get(label, 0.0) for label in monthly_labels]

    context = {
        'today': today,
        'permissions': permissions,
        'can_contract': can_contract,
        'can_quotation': can_quotation,
        'can_collection': can_collection,
        'can_invoice': can_invoice,
        'can_delivery': can_delivery,
        'can_plan': can_plan,
        'can_customer': can_customer,
        'can_service': can_service,
        'can_servicedetail': can_servicedetail,
        'can_return_product': can_return_product,
        'can_chart': can_chart,
        'customer_count': customer_count,
        'contract_count': contract_stats['total_count'] or 0,
        'contract_amount': contract_stats['total_amount'] or 0,
        'year_contract_count': year_contract_stats['total_count'] or 0,
        'year_contract_amount': year_contract_stats['total_amount'] or 0,
        'month_collection_amount': month_collection_amount,
        'month_collection_count': month_collection_count,
        'quarter_collection_amount': quarter_collection_amount,
        'quarter_collection_count': quarter_collection_count,
        'month_invoice_amount': month_invoice_amount,
        'month_invoice_count': month_invoice_count,
        'month_delivery_count': month_delivery_count,
        'month_delivery_qty': month_delivery_qty,
        'pending_plans': pending_plans,
        'recent_contracts': recent_contracts,
        'recent_quotations': recent_quotations,
        'recent_collections': recent_collections,
        'recent_invoices': recent_invoices,
        'recent_deliveries': recent_deliveries,
        'upcoming_plans': upcoming_plans,
        'recent_services': recent_services,
        'recent_servicedetails': recent_servicedetails,
        'recent_return_products': recent_return_products,
        'menu_groups': menu_groups,
        'menu_count': len(allowed_menus),
        'show_finance_chart': can_collection or can_invoice,
        'year_chart_labels': json.dumps(year_labels, ensure_ascii=False),
        'year_chart_values': json.dumps(year_amounts),
        'pie_chart_labels': json.dumps(pie_labels, ensure_ascii=False),
        'pie_chart_values': json.dumps(pie_values),
        'monthly_chart_labels': json.dumps(monthly_labels, ensure_ascii=False),
        'monthly_collection_values': json.dumps(monthly_collection_values),
        'monthly_invoice_values': json.dumps(monthly_invoice_values),
        'plan_status_labels': json.dumps(plan_status_labels, ensure_ascii=False),
        'plan_status_values': json.dumps(plan_status_values),
        'category_sales_labels': json.dumps(category_sales_labels, ensure_ascii=False),
        'category_sales_values': json.dumps(category_sales_values),
    }
    return render(request, 'index.html', context)

def page_not_found(request, exception=None):
    return render(request, '404.html',status=404)
def page_permission_denied(request, exception=None):
    return render(request, '403.html',status=403)
def pagindexter_error(request, exception=None):
    return render(request, '500.html',status=500)
