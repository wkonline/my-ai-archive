"""发货资料：项目铭牌。"""
from django.db.models import Exists, F, OuterRef, Q, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from rest_framework import filters
from rest_framework.decorators import action
from rest_framework.response import Response

from api.core import models
from api.core.nameplate_pdf import generate_contract_nameplate_pdf
from api.core.packing_pdf import (
    generate_accessory_packing_pdf,
    generate_accessory_task_pdf,
    generate_power_packing_pdf,
)
from api.core.project_files import project_order_number
from api.core.serializers.common import ProjectNameplateSerializer
from api.core.views.base import BaseModelViewSet
from cono.tools.plan_categories import production_plan_category_q


class ProjectNameplateViewSet(BaseModelViewSet):
    queryset = models.ProjectNameplate.objects.select_related(
        'plan', 'plan__contract', 'plan__contract__customer',
        'plan__product', 'plan__productcategory').all()
    serializer_class = ProjectNameplateSerializer
    permission_codes = 'projectnameplate_list'
    action_permission_codes = {
        'generate_pdf': ['projectnameplate_add', 'projectnameplate_edit'],
        'generate_accessory_packing': [
            'projectnameplate_add', 'projectnameplate_edit'],
        'generate_accessory_task': [
            'projectnameplate_add', 'projectnameplate_edit'],
        'generate_power_packing': [
            'projectnameplate_add', 'projectnameplate_edit'],
    }
    filter_backends = [filters.SearchFilter]
    search_fields = [
        'plan__contract__contract_number', 'plan__reserve_batch__code',
        'plan__product__model', 'plan__productcategory__name', 'order_number',
    ]

    def get_queryset(self):
        qs = super().get_queryset().filter(
            production_plan_category_q('plan__productcategory'))
        plan_id = self.request.query_params.get('plan')
        if plan_id:
            qs = qs.filter(plan_id=plan_id)
        return qs.order_by('-id')

    def _pdf_payload(self, instance, user):
        contract = instance.plan.contract if instance.plan_id else None
        return generate_contract_nameplate_pdf(contract, user).as_dict()

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        data = dict(serializer.data)
        data['pdf'] = self._pdf_payload(serializer.instance, request.user)
        return Response(
            data, status=201, headers=self.get_success_headers(data))

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        old_contract = instance.plan.contract if instance.plan_id else None
        serializer = self.get_serializer(
            instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        data = dict(serializer.data)
        data['pdf'] = self._pdf_payload(serializer.instance, request.user)
        new_contract = (
            serializer.instance.plan.contract
            if serializer.instance.plan_id else None)
        if old_contract is not None and (
                new_contract is None or old_contract.pk != new_contract.pk):
            generate_contract_nameplate_pdf(old_contract, request.user)
        return Response(data)

    def perform_destroy(self, instance):
        contract = instance.plan.contract if instance.plan_id else None
        super().perform_destroy(instance)
        if contract is not None:
            generate_contract_nameplate_pdf(contract, self.request.user)

    @action(detail=True, methods=['post'], url_path='generate-pdf')
    def generate_pdf(self, request, pk=None):
        instance = self.get_object()
        return Response({
            'pdf': self._pdf_payload(instance, request.user),
        })

    def _packing_contract(self, instance):
        if not instance.plan_id or not instance.plan.contract_id:
            return None
        return instance.plan.contract

    @action(detail=True, methods=['post'], url_path='generate-accessory-packing')
    def generate_accessory_packing(self, request, pk=None):
        instance = self.get_object()
        contract = self._packing_contract(instance)
        if contract is None:
            return Response({
                'detail': '项目未关联合同，无法生成附件装箱清单',
            }, status=400)
        packing = generate_accessory_packing_pdf(
            contract, instance.plan, request.user)
        return Response({'packing': packing.as_dict()})

    @action(detail=True, methods=['post'], url_path='generate-accessory-task')
    def generate_accessory_task(self, request, pk=None):
        instance = self.get_object()
        contract = self._packing_contract(instance)
        if contract is None:
            return Response({
                'detail': '项目未关联合同，无法生成附件生产任务单',
            }, status=400)
        task = generate_accessory_task_pdf(
            contract, instance.plan, request.user)
        return Response({'task': task.as_dict()})

    @action(detail=True, methods=['post'], url_path='generate-power-packing')
    def generate_power_packing(self, request, pk=None):
        instance = self.get_object()
        contract = self._packing_contract(instance)
        if contract is None:
            return Response({
                'detail': '项目未关联合同，无法生成电源装箱清单',
            }, status=400)
        packing = generate_power_packing_pdf(
            contract, instance.plan, request.user,
            order_number=instance.order_number)
        return Response({'packing': packing.as_dict()})

    @action(detail=False, methods=['get'], url_path='options')
    def options(self, request):
        """项目下拉：按项目号分组，返回项目下的产品列表。

        一个项目有多个产品时，前端按产品拆成多个 tab；产品是否已有铭牌库
        参数也在这里返回，避免表单逐项查询时把无铭牌产品漏掉。
        """
        qs = models.Plan.objects.filter(
            is_delete=False,
        ).filter(
            production_plan_category_q('productcategory'),
        ).select_related(
            'contract', 'contract__customer', 'reserve_batch',
            'product', 'productcategory').order_by('-effective_date', '-id')
        available = str(request.query_params.get('available') or '').lower() in (
            '1', 'true', 'yes', 'on')
        if available:
            qs = qs.annotate(
                delivered_total=Coalesce(Sum(
                    'productdelivery__quantity',
                    filter=Q(productdelivery__is_delete=False),
                ), 0),
            ).annotate(
                has_nameplate=Exists(models.ProjectNameplate.objects.filter(
                    plan=OuterRef('pk'), is_delete=False)),
            ).filter(
                has_nameplate=False,
                quantity__gt=F('delivered_total'),
            ).exclude(completed_status=models.Plan.STATUS_COMPLETED).exclude(
                contract__shipping_completed=True)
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
        for plan in qs:
            project_number = plan.plan_number
            if not project_number:
                continue
            project = projects.setdefault(project_number, {
                'project_number': project_number,
                'order_number': (
                    str(plan.contract.order_number)
                    if plan.contract_id else ''),
                'customer_name': (
                    plan.contract.customer.company_name
                    if plan.contract_id and plan.contract.customer_id else ''),
                'products': [],
            })
            # 同一项目重复排同一型号时只保留一个 tab；一个项目两种产品则保留两个。
            # 若重复计划中只有某一条已录铭牌，tab 要指向那条计划，否则编辑页找不到记录。
            nameplate_id = nameplate_by_plan.get(plan.id)
            existing = next(
                (item for item in project['products']
                 if item['product_id'] == plan.product_id), None)
            if existing is not None:
                if nameplate_id and not existing['nameplate_id']:
                    existing['plan_id'] = plan.id
                    existing['nameplate_id'] = nameplate_id
                continue
            project['products'].append({
                'plan_id': plan.id,
                'product_id': plan.product_id,
                'product_name': (
                    plan.productcategory.name if plan.productcategory_id else ''),
                'product_model': plan.product.model if plan.product_id else '',
                'has_label': plan.product_id in label_product_ids,
                'nameplate_id': nameplate_id,
            })
        return Response({'projects': list(projects.values())})

    @action(detail=False, methods=['get'], url_path='order-number')
    def order_number(self, request):
        """按项目读取订单号，避免下拉接口逐个扫描共享目录。"""
        plan_id = request.query_params.get('plan')
        if not plan_id:
            return Response({'detail': '缺少项目参数'}, status=400)
        plan = get_object_or_404(
            models.Plan.objects.select_related('contract'),
            pk=plan_id, is_delete=False)
        return Response({'order_number': project_order_number(plan.contract)})
