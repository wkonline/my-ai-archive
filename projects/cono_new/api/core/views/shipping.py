"""发货资料：项目铭牌。"""
from django.db.models import Q
from rest_framework import filters
from rest_framework.decorators import action
from rest_framework.response import Response

from api.core import models
from api.core.project_files import project_order_number
from api.core.serializers.common import ProjectNameplateSerializer
from api.core.views.base import BaseModelViewSet


class ProjectNameplateViewSet(BaseModelViewSet):
    queryset = models.ProjectNameplate.objects.select_related(
        'plan', 'plan__contract', 'plan__contract__customer',
        'plan__product', 'plan__productcategory').all()
    serializer_class = ProjectNameplateSerializer
    permission_codes = 'projectnameplate_list'
    filter_backends = [filters.SearchFilter]
    search_fields = [
        'plan__contract__contract_number', 'plan__reserve_batch__code',
        'plan__product__model', 'plan__productcategory__name', 'order_number',
    ]

    def get_queryset(self):
        qs = super().get_queryset()
        plan_id = self.request.query_params.get('plan')
        if plan_id:
            qs = qs.filter(plan_id=plan_id)
        return qs.order_by('-id')

    @action(detail=False, methods=['get'], url_path='options')
    def options(self, request):
        """项目下拉：按项目号分组，返回项目下的产品列表。

        一个项目有多个产品时，前端按产品拆成多个 tab；产品是否已有铭牌库
        参数也在这里返回，避免表单逐项查询时把无铭牌产品漏掉。
        """
        qs = models.Plan.objects.filter(is_delete=False).select_related(
            'contract', 'contract__customer', 'reserve_batch',
            'product', 'productcategory').order_by('-effective_date', '-id')
        keyword = (request.query_params.get('q') or '').strip()
        if keyword:
            qs = qs.filter(
                Q(contract__contract_number__icontains=keyword) |
                Q(reserve_batch__code__icontains=keyword) |
                Q(product__model__icontains=keyword) |
                Q(productcategory__name__icontains=keyword))
        label_product_ids = set(models.ProductLabel.objects.filter(
            is_delete=False).values_list('product_id', flat=True))
        nameplate_by_plan = dict(models.ProjectNameplate.objects.filter(
            is_delete=False).values_list('plan_id', 'id'))

        projects = {}
        order_numbers = {}
        for plan in qs:
            project_number = plan.plan_number
            if not project_number:
                continue
            if plan.contract_id not in order_numbers:
                order_numbers[plan.contract_id] = project_order_number(
                    plan.contract)
            project = projects.setdefault(project_number, {
                'project_number': project_number,
                'order_number': order_numbers[plan.contract_id],
                'customer_name': (
                    plan.contract.customer.company_name
                    if plan.contract_id and plan.contract.customer_id else ''),
                'products': [],
            })
            # 同一项目重复排同一型号时只保留一个 tab；一个项目两种产品则保留两个。
            if any(item['product_id'] == plan.product_id
                   for item in project['products']):
                continue
            project['products'].append({
                'plan_id': plan.id,
                'product_id': plan.product_id,
                'product_name': (
                    plan.productcategory.name if plan.productcategory_id else ''),
                'product_model': plan.product.model if plan.product_id else '',
                'has_label': plan.product_id in label_product_ids,
                'nameplate_id': nameplate_by_plan.get(plan.id),
            })
        return Response({'projects': list(projects.values())})
