"""生产模块：生产计划/派任务单/项目资料/产品铭牌/发货信息"""
import datetime
import logging
from collections import defaultdict

from django.db import DatabaseError, transaction
from django.utils import timezone
from django.db.models import (
    Sum, Count, Q, OuterRef, Subquery, Value, IntegerField, F, Exists,
)
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from io import BytesIO
from rest_framework import filters
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from api.core import models
from api.core.excel_safety import safe_excel_frame
from api.core.chart_utils import monthly_sums
from api.core.serializers.common import (
    PlanSerializer, PlanProjectParameterSerializer, ProductionTaskSerializer,
    ContractFileSerializer, ProductLabelSerializer, ProductDeliverySerializer,
    ProjectProgressSerializer, CustomerSerializer,
)
from api.core.views.base import BaseModelViewSet
from api.core.project_files import ensure_contract_folder
from api.core.plan_parameters import (
    apply_parsed_parameters, get_contract_parameter, get_project_parameter,
    merge_reserve_parameters, save_project_parameters,
)
from api.core.plan_remark_parser import (
    merge_parsed_parameters, parse_project_parameters as parse_remark_parameters,
)
from api.core.project_progress import build_project_payload, project_key
from api.core.packing_pdf import generate_accessory_task_pdf
from api.core.task_instruction_pdf import (
    delete_contract_task_instruction_pdf,
    generate_contract_task_instruction_pdf,
)
from cono.tools import plan_status
from cono.tools.plan_categories import (
    production_plan_category_q,
    production_power_record_category_q,
)
from cono.tools.helper import save_receiver_as_contact
from cono.tools.power_model import (
    attachment_from_snapshot as _attachment_from_snapshot,
    attachment_display_from_info as _attachment_display_from_info,
    attachment_info as _power_model_attachment_info,
    attachment_info_from_record as _attachment_info_from_record,
    attachment_names_for_records as _attachment_names_for_records,
    power_model_info_map,
)

logger = logging.getLogger(__name__)


def _ensure_project_folder(contract):
    try:
        ensure_contract_folder(contract)
    except Exception:
        logger.exception('创建合同项目目录失败: %s', contract.pk)


def _delivered_quantity(plan):
    return plan_status.delivered_quantity(plan)


def _tasked_quantity(plan):
    return plan_status.tasked_quantity(plan)


def _parse_year(raw, today=None):
    """解析统计年份，非法或缺失时回落到当前年份。"""
    today = today or datetime.date.today()
    try:
        year = int(raw)
    except (TypeError, ValueError):
        return today.year
    return year if 1970 <= year <= 2999 else today.year


def _derive_plan_status(plan):
    """按已派单量与已发量推导计划应处的 (completed_status, completed)。

    规则定义在 cono/tools/plan_status.py，老系统调用同一份实现。
    """
    return plan_status.derive_plan_status(plan)


def _apply_plan_status(plan, status, completed):
    if (plan.completed_status, plan.completed) != (status, completed):
        plan.completed_status = status
        plan.completed = completed
        plan.save(update_fields=['completed_status', 'completed', 'update_time'])


def _refresh_plan_delivery_status(plan):
    """发货增删后刷新状态。"""
    if plan is None:
        return
    _apply_plan_status(plan, *_derive_plan_status(plan))
    _refresh_contract_shipping_status(plan.contract)


def _refresh_contract_shipping_status(contract):
    """发货记录变化后撤销已不成立的「发货完结」历史标记。"""
    if contract is None or not contract.shipping_completed:
        return
    if any(row['remaining'] > 0 for row in _delivery_product_rows(contract)):
        contract.shipping_completed = False
        contract.save(update_fields=['shipping_completed'])


def _refresh_plan_task_status(plan):
    """派单/改单/删单后刷新生产状态。

    已完成的计划不回退：发货完结的记录不应因为删任务单被改回生产中。
    """
    if plan is None or plan.completed_status == models.Plan.STATUS_COMPLETED:
        return
    _apply_plan_status(plan, *_derive_plan_status(plan))


def _truthy(value):
    """前端可能传 true/'true'/'1'/1，统一归一化。"""
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ('1', 'true', 'yes', 'on')


def _is_plan_completed(status):
    """completed_status 为 3（已完成）时，冗余的 completed 布尔值才为 True。"""
    return status == 3


def _format_decimal(value):
    if value is None:
        return ''
    return ('{:f}'.format(value)).rstrip('0').rstrip('.')


def _cable_summary(parameter):
    if parameter is None:
        return ''
    summary = '；'.join(
        ' '.join(part for part in (
            cable.get_cable_type_display(), (cable.specification or '').strip(),
            '{}米×{}根'.format(_format_decimal(cable.length), cable.count)) if part)
        for cable in parameter.cables.all() if not cable.is_delete
    )
    if summary:
        summary += '；线缆配置总套数：{}套'.format(parameter.cable_set_count or 1)
    return summary


def _power_model_attachment_map(model_codes):
    records = list(models.PowerModelRecord.objects.filter(
        model_code__in=set(model_codes)).only(
            'model_code', 'parameter_snapshot', 'industry_code'))
    names = _attachment_names_for_records(records)
    return {
        record.model_code: _attachment_info_from_record(record, names)
        for record in records
    }


class PowerModelInfoListMixin:
    """列表序列化前批量加载电源型号配置，避免每个型号查一次。"""

    def _power_model_code(self, obj):
        raise NotImplementedError

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)
        objects = page if page is not None else list(queryset)
        context = self.get_serializer_context()
        context['power_model_info_map'] = power_model_info_map(
            self._power_model_code(obj) for obj in objects)
        serializer = self.get_serializer(objects, many=True, context=context)
        if page is not None:
            return self.get_paginated_response(serializer.data)
        return Response(serializer.data)


class PlanViewSet(PowerModelInfoListMixin, BaseModelViewSet):
    queryset = models.Plan.objects.select_related(
        'contract', 'contract__customer', 'reserve_batch',
        'productcategory', 'product', 'production_man').prefetch_related(
        'contract__plan_parameter__cables',
        'reserve_batch__plan_parameter__cables').all()
    serializer_class = PlanSerializer
    permission_codes = 'plan_list'
    filter_backends = [filters.SearchFilter]
    search_fields = [
        'contract__contract_number', 'reserve_batch__code',
        'product__model', 'productcategory__name', 'contract_reserve',
    ]
    action_permission_codes = {
        'pending_contracts': ['plan_list', 'task_list', 'task_add'],
        'pending_products': ['plan_list', 'task_list', 'task_add'],
        'reserve_available': ['plan_add', 'plan_edit'],
        'link_contract': ['plan_edit'],
        'contract_products': ['plan_add', 'plan_edit', 'plan_list'],
        'project_options': ['plan_add', 'plan_edit', 'plan_list'],
        'project_parameters': ['plan_add', 'plan_edit', 'plan_list'],
        'parse_project_parameters': ['plan_edit'],
        'product_power_info': ['plan_add', 'plan_edit', 'plan_list'],
        'bulk_create': ['plan_add'],
        'copy': ['plan_add'],
        'project_detail': ['plan_edit', 'plan_list'],
        'project_bulk_update': ['plan_edit'],
        'project_copy': ['plan_add'],
        'project_delete': ['plan_delete'],
        'export': ['plan_download_excel'],
        'stats': ['plan_list'],
    }

    def perform_create(self, serializer):
        # completed 是 completed_status 的冗余布尔值，老代码多处直接读它。
        plan = serializer.save(completed=_is_plan_completed(
            serializer.validated_data.get('completed_status', 1)))
        # 无合同的备用编号计划暂不建目录；建目录失败不能影响计划保存。
        if plan.contract_id:
            transaction.on_commit(
                lambda: _ensure_project_folder(plan.contract))

    def perform_update(self, serializer):
        old_quantity = serializer.instance.quantity
        new_quantity = serializer.validated_data.get('quantity', old_quantity)
        reason = ''
        if new_quantity != old_quantity:
            reason = (self.request.data.get('quantity_reason') or '').strip()
            if not reason:
                raise ValidationError({'quantity_reason': '修改计划数量必须填写变更原因'})
        plan = serializer.save()
        if reason:
            models.PlanQuantityLog.objects.create(
                plan=plan, old_quantity=old_quantity, new_quantity=new_quantity,
                reason=reason, operator=self.request.user)
        # 计划量变化会让计划在「部分完成 / 已完成」之间迁移，必须重算
        _apply_plan_status(plan, *_derive_plan_status(plan))

    def _power_model_code(self, obj):
        return obj.product.model if obj.product_id else ''

    def get_queryset(self):
        qs = super().get_queryset().filter(
            production_plan_category_q('productcategory'))
        # 列表直接展示「已派单 / 已发」缺口，用子查询一次算出来，避免逐行 N+1
        tasked = models.ProductionTask.objects.filter(
            contract=OuterRef('pk'), is_delete=False,
        ).values('contract').annotate(total=Sum('quantity')).values('total')
        delivered = models.ProductDelivery.objects.filter(
            contract=OuterRef('pk'), is_delete=False,
        ).values('contract').annotate(total=Sum('quantity')).values('total')
        qs = qs.annotate(
            tasked_total=Coalesce(Subquery(tasked, output_field=IntegerField()),
                                  Value(0), output_field=IntegerField()),
            delivered_total=Coalesce(Subquery(delivered, output_field=IntegerField()),
                                     Value(0), output_field=IntegerField()),
        )
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            qs = qs.filter(effective_date__range=(start_date, end_date))
        contract = self.request.query_params.get('contract_number')
        if contract:
            qs = qs.filter(
                Q(contract__contract_number__icontains=contract.strip()) |
                Q(reserve_batch__code__icontains=contract.strip()))
        completed = self.request.query_params.get('completed')
        if completed:
            qs = qs.filter(completed=(completed == 'True'))
        # 生产状态筛选：待排产(1)、生产中(2)、部分完成(4)、已完成(3)
        production_status = self.request.query_params.get('completed_status')
        if production_status:
            try:
                qs = qs.filter(completed_status=int(production_status))
            except (ValueError, TypeError):
                pass
        keyword = self.request.query_params.get('keyword')
        if keyword:
            qs = qs.filter(
                Q(product__model__icontains=keyword.strip()) |
                Q(productcategory__name__icontains=keyword.strip()) |
                Q(contract__contract_number__icontains=keyword.strip()) |
                Q(reserve_batch__code__icontains=keyword.strip()))
        # 默认按新增时间倒序，前端可通过 ?ordering= 覆盖
        ordering = self.request.query_params.get('ordering', '-id')
        return qs.order_by(ordering)

    def _unassigned_pending_plans(self):
        """还有剩余可派量的计划。

        不能按状态筛：计划量 3、先派 2 台后状态就变成「生产中」，若按
        completed_status=待排产 过滤，这条计划会整个掉出候选，剩下的 1 台
        永远派不出去。改为比较已派量与计划量，只要还差就继续可选。
        已发满的计划（已完成）不再出现在派单候选里。
        """
        tasked = models.ProductionTask.objects.filter(
            contract=OuterRef('pk'), is_delete=False,
        ).values('contract').annotate(total=Sum('quantity')).values('total')
        qs = models.Plan.objects.filter(
            is_delete=False,
        ).filter(
            production_plan_category_q('productcategory'),
        ).exclude(
            completed_status=models.Plan.STATUS_COMPLETED,
        ).annotate(
            tasked_total=Coalesce(Subquery(tasked, output_field=IntegerField()),
                                  Value(0), output_field=IntegerField()),
        )
        return qs.filter(quantity__gt=F('tasked_total'))

    @action(detail=False, methods=['get'], url_path='pending-contracts')
    def pending_contracts(self, request):
        """新派任务单的项目编号候选。

        筛选必须在服务端完成：前端原先拉 /plan/?page_size=2000 再在浏览器里
        过滤，但分页上限是 200，计划总数一超就截断，目标项目会整批消失。
        """
        qs = self._unassigned_pending_plans()
        keyword = (request.query_params.get('keyword') or '').strip()
        if keyword:
            qs = qs.filter(
                Q(contract__contract_number__icontains=keyword) |
                Q(reserve_batch__code__icontains=keyword))

        rows = qs.values(
            'contract_id', 'contract__contract_number',
            'contract__customer__company_name',
            'reserve_batch_id', 'reserve_batch__code',
        ).annotate(plan_count=Count('id'))

        contracts, reserves = {}, {}
        for row in rows:
            if row['contract_id'] is None:
                code = (row['reserve_batch__code'] or '').strip()
                if not code:
                    continue
                reserves[row['reserve_batch_id']] = {
                    'value': 'reserve:' + code,
                    'label': code,
                    'is_temp': True,
                    'customer_name': '',
                    'plan_count': row['plan_count'],
                }
            else:
                contracts[row['contract_id']] = {
                    'value': row['contract_id'],
                    'label': row['contract__contract_number'] or '',
                    'is_temp': False,
                    'customer_name': row['contract__customer__company_name'] or '',
                    'plan_count': row['plan_count'],
                }

        # 真实合同按编号倒序在前，临时计划（无合同）单独排在后面
        data = sorted(contracts.values(), key=lambda e: str(e['label']), reverse=True)
        data += sorted(reserves.values(), key=lambda e: str(e['label']), reverse=True)
        return Response({'results': data, 'total': len(data)})

    @action(detail=False, methods=['get'], url_path='pending-products')
    def pending_products(self, request):
        """选定项目编号后展开的可下单产品行（按计划行，一行一个产品）。"""
        qs = self._unassigned_pending_plans().select_related('productcategory', 'product')
        reserve = (request.query_params.get('reserve') or '').strip()
        if reserve:
            qs = qs.filter(reserve_batch__code=reserve)
        else:
            contract_id = request.query_params.get('contract')
            if not contract_id:
                return Response({'results': []})
            qs = qs.filter(contract_id=contract_id)

        return Response({'results': [{
            'plan_id': plan.id,
            'productcategory': plan.productcategory.name if plan.productcategory else '',
            'product': plan.product.model if plan.product else '',
            'plan_quantity': plan.quantity,
            # 已派过一部分的计划还要能继续派，前端默认下单量取剩余量而不是计划量，
            # 否则一进来就填满，保存时必然超量
            'tasked_quantity': plan.tasked_total,
            'remaining_quantity': max((plan.quantity or 0) - plan.tasked_total, 0),
        } for plan in qs.order_by('id')]})

    @action(detail=False, methods=['get'], url_path='project-options')
    def project_options(self, request):
        """新增计划的项目候选：只保留感应加热/斩波电源，或分类 id 10/20。"""
        contract_ids = models.Contract_Product.objects.filter(
            production_plan_category_q('category'),
        ).values_list('contract_id', flat=True).distinct()
        planned_contract_ids = models.Plan.objects.filter(
            is_delete=False, contract_id__isnull=False,
        ).filter(
            production_plan_category_q('productcategory'),
        ).values_list('contract_id', flat=True)
        contracts = models.Contract.objects.filter(
            pk__in=contract_ids, is_delete=False,
        ).exclude(pk__in=planned_contract_ids).select_related(
            'customer').order_by('-contract_number')
        return Response({'results': [{
            'id': contract.id,
            'contract_number': contract.contract_number,
            'customer_name': (
                contract.customer.company_name if contract.customer_id else ''),
        } for contract in contracts]})

    @action(detail=False, methods=['get'], url_path='project-parameters')
    def project_parameters(self, request):
        """按合同或备用编号读取项目级参数，新增计划时复用已有配置。"""
        parameter = None
        contract_id = request.query_params.get('contract')
        reserve_code = (request.query_params.get('reserve') or '').strip()
        if contract_id:
            contract = models.Contract.objects.filter(
                pk=contract_id, is_delete=False).first()
            if contract is not None:
                parameter = get_contract_parameter(contract)
        elif reserve_code:
            batch = models.ReserveBatch.objects.filter(
                code=reserve_code, is_delete=False).first()
            if batch is not None:
                parameter = get_project_parameter(
                    models.Plan(contract=None, reserve_batch=batch))
        return Response({
            'project_parameters': (
                PlanProjectParameterSerializer(parameter).data if parameter else None)
        })

    @action(detail=False, methods=['post'], url_path='parse-project-parameters')
    def parse_project_parameters(self, request):
        """按项目汇总生产计划备注，批量识别并补全项目参数。"""
        try:
            return self._parse_project_parameters(request)
        except DatabaseError:
            logger.exception('批量识别备注失败：数据库错误')
            return Response({
                'detail': '识别失败：数据库结构可能未更新，请先执行数据库迁移。',
            }, status=500)
        except Exception as exc:
            logger.exception('批量识别备注失败')
            return Response({
                'detail': '识别失败：{}'.format(str(exc)[:200]),
            }, status=500)

    def _parse_project_parameters(self, request):
        plans = models.Plan.objects.filter(
            is_delete=False).order_by('id').values_list(
            'contract_id', 'reserve_batch_id', 'configuration')
        data = request.data if isinstance(request.data, dict) else {}
        contract_id = data.get('contract')
        reserve_batch_id = data.get('reserve_batch')
        if contract_id:
            plans = plans.filter(contract_id=contract_id)
        if reserve_batch_id:
            plans = plans.filter(
                contract_id__isnull=True, reserve_batch_id=reserve_batch_id)

        groups = {}
        for plan_contract_id, plan_reserve_id, configuration in plans.iterator():
            if plan_contract_id:
                key = ('contract', plan_contract_id)
            elif plan_reserve_id:
                key = ('reserve', plan_reserve_id)
            else:
                continue
            groups.setdefault(key, []).append(configuration)

        created = updated = skipped = failed = 0
        errors = []
        for (kind, project_id), remarks in groups.items():
            try:
                parsed = merge_parsed_parameters(
                    [parse_remark_parameters(remark) for remark in remarks])
                defaults = (
                    {'contract_id': project_id} if kind == 'contract'
                    else {'reserve_batch_id': project_id})
                parameter, is_created = models.PlanProjectParameter.objects.get_or_create(
                    **defaults)
                changed = apply_parsed_parameters(parameter, parsed)
                if is_created:
                    created += 1
                elif changed:
                    updated += 1
                else:
                    skipped += 1
            except DatabaseError:
                raise
            except Exception as exc:
                failed += 1
                logger.exception('项目 %s 识别备注失败', project_id)
                errors.append({
                    'project': '{}:{}'.format(kind, project_id),
                    'error': str(exc)[:200],
                })
        return Response({
            'processed': len(groups),
            'created': created,
            'updated': updated,
            'skipped': skipped,
            'failed': failed,
            'errors': errors[:20],
        })

    @action(detail=False, methods=['get'], url_path='product-power-info')
    def product_power_info(self, request):
        """产品型号对应的电源选型行业附件信息。"""
        try:
            product_id = int(request.query_params.get('product') or 0)
        except (TypeError, ValueError):
            product_id = 0
        product = models.Product.objects.filter(pk=product_id).only('id', 'model').first()
        if product is None:
            return Response({'product': None, 'model_code': '',
                             'industry_attachment_name': '',
                             'industry_attachment_code': '', 'industry_name': ''})
        info = _power_model_attachment_info(product.model)
        return Response({
            'product': product.id,
            'model_code': product.model,
            **info,
        })

    @action(detail=False, methods=['get'], url_path='contract-products')
    def contract_products(self, request):
        """新增计划时按项目读取合同产品，前端据此自动生成计划行。"""
        try:
            contract_id = int(request.query_params.get('contract') or 0)
        except (TypeError, ValueError):
            return Response({'results': []})
        contract = models.Contract.objects.filter(
            pk=contract_id, is_delete=False).first()
        if contract is None:
            return Response({'results': [], 'project_parameters': None})
        rows = list(models.Contract_Product.objects.filter(
            contract_id=contract_id,
        ).filter(
            production_plan_category_q('category'),
        ).select_related('category', 'product').order_by('id'))
        attachments = _power_model_attachment_map(
            row.product.model for row in rows if row.product_id)
        parameter = get_contract_parameter(contract)
        return Response({
            'project_parameters': (
                PlanProjectParameterSerializer(parameter).data if parameter else None),
            'results': [{
                'category_id': row.category_id,
                'category_name': row.category.name if row.category_id else '',
                'product_id': row.product_id,
                'product_model': row.product.model if row.product_id else '',
                'quantity': row.quantity,
                'contract_type': row.contract_type,
                **(attachments.get(row.product.model if row.product_id else '')
                   or _attachment_from_snapshot(None)),
            } for row in rows],
        })

    @action(detail=False, methods=['post'], url_path='bulk-create')
    def bulk_create(self, request):
        """一次保存项目下多个产品的生产计划，任一校验失败整批回滚。"""
        items = request.data.get('items')
        if not isinstance(items, list) or not items:
            raise ValidationError({'items': '请至少提交一条生产计划'})
        if len(items) > 200:
            raise ValidationError({'items': '一次最多提交 200 条生产计划'})

        serializers = []
        errors = {}
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                errors[index] = {'detail': '格式不正确'}
                continue
            serializer = self.get_serializer(data=item)
            if serializer.is_valid():
                serializers.append(serializer)
            else:
                errors[index] = serializer.errors
        if errors:
            raise ValidationError({'items': errors})

        project_parameters = request.data.get('project_parameters')
        nested = None
        if project_parameters is not None:
            nested = PlanProjectParameterSerializer(data=project_parameters)
            if not nested.is_valid():
                raise ValidationError({'project_parameters': nested.errors})

        with transaction.atomic():
            plans = []
            for serializer in serializers:
                self.perform_create(serializer)
                plans.append(serializer.instance)
            if nested is not None and plans:
                save_project_parameters(plans[0], nested.validated_data)
            created = [serializer.data for serializer in serializers]
        return Response({'created': created, 'count': len(created)}, status=201)

    def _resolve_project(self, contract_id=None, reserve_batch_id=None,
                         reserve_code=''):
        if contract_id:
            contract = models.Contract.objects.filter(
                pk=contract_id, is_delete=False).first()
            if contract is None:
                raise ValidationError({'contract': '项目不存在'})
            return contract, None
        if reserve_batch_id:
            batch = models.ReserveBatch.objects.filter(
                pk=reserve_batch_id, is_delete=False).first()
        elif reserve_code:
            batch = models.ReserveBatch.objects.filter(
                code=reserve_code, is_delete=False).first()
        else:
            batch = None
        if batch is None:
            raise ValidationError({'detail': '请指定项目'})
        return None, batch

    def _project_plans(self, contract, batch):
        qs = self.queryset.filter(
            is_delete=False,
        ).filter(
            production_plan_category_q('productcategory'),
        )
        if contract is not None:
            return qs.filter(contract=contract)
        return qs.filter(contract__isnull=True, reserve_batch=batch)

    def _project_parameter(self, contract, batch):
        if contract is not None:
            return get_contract_parameter(contract)
        return get_project_parameter(
            models.Plan(contract=None, reserve_batch=batch))

    @action(detail=False, methods=['get'], url_path='project-detail')
    def project_detail(self, request):
        contract, batch = self._resolve_project(
            request.query_params.get('contract'),
            request.query_params.get('reserve_batch'),
            (request.query_params.get('reserve') or '').strip().upper(),
        )
        plans = list(self._project_plans(contract, batch).order_by('id'))
        parameter = self._project_parameter(contract, batch)
        first = plans[0] if plans else None
        return Response({
            'project': {
                'contract': contract.pk if contract is not None else None,
                'reserve_batch': batch.pk if batch is not None else None,
                'reserve_code': batch.code if batch is not None else '',
                'project_number': (
                    contract.contract_number if contract is not None
                    else batch.code),
                'customer_name': (
                    contract.customer.company_name
                    if contract is not None and contract.customer_id else ''),
            },
            'effective_date': first.effective_date if first else None,
            'delivery_date': first.delivery_date if first else None,
            'project_parameters': (
                PlanProjectParameterSerializer(parameter).data
                if parameter else None),
            'results': self.get_serializer(plans, many=True).data,
        })

    @action(detail=False, methods=['post'], url_path='project-bulk-update')
    def project_bulk_update(self, request):
        contract, batch = self._resolve_project(
            request.data.get('contract'),
            request.data.get('reserve_batch'),
            (request.data.get('reserve') or '').strip().upper(),
        )
        items = request.data.get('items')
        if not isinstance(items, list) or not items:
            raise ValidationError({'items': '请至少保留一条产品计划'})
        if len(items) > 200:
            raise ValidationError({'items': '一次最多提交 200 条生产计划'})
        removed_ids = request.data.get('removed_ids') or []
        if not isinstance(removed_ids, list):
            raise ValidationError({'removed_ids': '格式不正确'})
        removed_ids = list(dict.fromkeys(removed_ids))

        project_plans = list(self._project_plans(contract, batch))
        project_plan_map = {plan.pk: plan for plan in project_plans}
        requested_ids = [item.get('id') for item in items if item.get('id')]
        if len(requested_ids) != len(set(requested_ids)):
            raise ValidationError({'items': '产品计划重复提交'})
        if any(plan_id not in project_plan_map for plan_id in requested_ids):
            raise ValidationError({'items': '存在不属于当前项目的产品计划'})
        if any(plan_id not in project_plan_map for plan_id in removed_ids):
            raise ValidationError({'removed_ids': '存在不属于当前项目的产品计划'})
        if set(requested_ids) & set(removed_ids):
            raise ValidationError({'removed_ids': '同一产品计划不能同时保留和删除'})

        errors = {}
        prepared = []
        quantity_changed = False
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                errors[index] = {'detail': '格式不正确'}
                continue
            plan_id = item.get('id')
            plan = project_plan_map.get(plan_id) if plan_id else None
            data = {
                'productcategory': item.get('productcategory'),
                'product': item.get('product'),
                'quantity': item.get('quantity'),
                'unit': item.get('unit'),
                'configuration': item.get('configuration', ''),
                'industry_attachment_name': item.get(
                    'industry_attachment_name', ''),
                'industry_attachment_code': item.get(
                    'industry_attachment_code', ''),
                'effective_date': request.data.get('effective_date'),
                'delivery_date': request.data.get('delivery_date'),
            }
            if contract is not None:
                data['contract'] = contract.pk
            else:
                data['reserve_batch'] = batch.pk
            if plan is not None:
                if plan.quantity != item.get('quantity'):
                    quantity_changed = True
                serializer = self.get_serializer(plan, data=data, partial=True)
            else:
                serializer = self.get_serializer(data=data)
            if serializer.is_valid():
                prepared.append((serializer, plan is not None))
            else:
                errors[index] = serializer.errors
        if errors:
            raise ValidationError({'items': errors})

        reason = (request.data.get('quantity_reason') or '').strip()
        if quantity_changed and not reason:
            raise ValidationError({'quantity_reason': '修改计划数量必须填写变更原因'})

        removed_plans = [project_plan_map[plan_id] for plan_id in removed_ids]
        for plan in removed_plans:
            tasked = models.ProductionTask.objects.filter(
                contract=plan, is_delete=False,
            ).aggregate(total=Sum('quantity'))['total'] or 0
            delivered = models.ProductDelivery.objects.filter(
                contract=plan, is_delete=False,
            ).aggregate(total=Sum('quantity'))['total'] or 0
            if tasked or delivered:
                raise ValidationError({
                    'items': '产品 {} 已有派单或发货，不能删除'.format(
                        plan.product.model if plan.product_id else plan.pk)})

        project_parameters = request.data.get('project_parameters')
        nested = None
        if project_parameters is not None:
            nested = PlanProjectParameterSerializer(data=project_parameters)
            if not nested.is_valid():
                raise ValidationError({'project_parameters': nested.errors})

        with transaction.atomic():
            updated = created = 0
            for serializer, is_update in prepared:
                if is_update:
                    self.perform_update(serializer)
                    updated += 1
                else:
                    self.perform_create(serializer)
                    created += 1
            for plan in removed_plans:
                plan.is_delete = True
                plan.save(update_fields=['is_delete'])
            if nested is not None:
                save_project_parameters(
                    prepared[0][0].instance, nested.validated_data)
        return Response({
            'updated': updated,
            'created': created,
            'removed': len(removed_plans),
        })

    def _copy_plan_to_project(self, source, project_number, contract):
        data = {
            'contract': contract.pk if contract else None,
            'productcategory': source.productcategory_id,
            'product': source.product_id,
            'quantity': source.quantity,
            'unit': source.unit,
            'configuration': source.configuration,
            'industry_attachment_name': source.industry_attachment_name,
            'industry_attachment_code': source.industry_attachment_code,
            'effective_date': source.effective_date,
            'delivery_date': source.delivery_date,
        }
        if contract is None:
            data['reserve_code_input'] = project_number

        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        plan = serializer.instance
        if get_project_parameter(plan) is None:
            source_parameter = get_project_parameter(source)
            if source_parameter is not None:
                parameter_data = PlanProjectParameterSerializer(
                    source_parameter).data
                parameter_data['cables'] = [{
                    'cable_type': cable.cable_type,
                    'specification': cable.specification,
                    'length': cable.length,
                    'count': cable.count,
                    'remark': cable.remark,
                } for cable in source_parameter.cables.filter(is_delete=False)]
                save_project_parameters(plan, parameter_data)
        return plan

    @action(detail=True, methods=['post'], url_path='copy')
    def copy(self, request, pk=None):
        """复制一条生产计划到新的项目编号。"""
        source = self.get_object()
        project_number = str(request.data.get('project_number') or '').strip().upper()
        if not project_number:
            raise ValidationError({'project_number': '请填写新的项目编号'})
        if project_number == (source.plan_number or '').upper():
            raise ValidationError({'project_number': '新项目编号不能与原项目相同'})

        contract = models.Contract.objects.filter(
            contract_number__iexact=project_number, is_delete=False).first()
        with transaction.atomic():
            plan = self._copy_plan_to_project(source, project_number, contract)
        return Response(self.get_serializer(plan).data, status=201)

    @action(detail=False, methods=['post'], url_path='project-copy')
    def project_copy(self, request):
        """复制整个项目下的产品计划和项目参数。"""
        contract, batch = self._resolve_project(
            request.data.get('contract'),
            request.data.get('reserve_batch'),
            (request.data.get('reserve') or '').strip().upper(),
        )
        source_plans = list(self._project_plans(contract, batch).order_by('id'))
        if not source_plans:
            raise ValidationError({'detail': '该项目暂无生产计划'})

        project_number = str(request.data.get('project_number') or '').strip().upper()
        if not project_number:
            raise ValidationError({'project_number': '请填写新的项目编号'})
        source_number = contract.contract_number if contract is not None else batch.code
        if project_number == (source_number or '').upper():
            raise ValidationError({'project_number': '新项目编号不能与原项目相同'})

        target_contract = models.Contract.objects.filter(
            contract_number__iexact=project_number, is_delete=False).first()
        with transaction.atomic():
            for source in source_plans:
                self._copy_plan_to_project(source, project_number, target_contract)
        return Response({
            'created': len(source_plans),
            'project_number': project_number,
        }, status=201)

    @action(detail=False, methods=['post'], url_path='project-delete')
    def project_delete(self, request):
        """删除整个项目下的生产计划。"""
        contract, batch = self._resolve_project(
            request.data.get('contract'),
            request.data.get('reserve_batch'),
            (request.data.get('reserve') or '').strip().upper(),
        )
        plans = list(self._project_plans(contract, batch))
        for plan in plans:
            tasked = models.ProductionTask.objects.filter(
                contract=plan, is_delete=False,
            ).aggregate(total=Sum('quantity'))['total'] or 0
            delivered = models.ProductDelivery.objects.filter(
                contract=plan, is_delete=False,
            ).aggregate(total=Sum('quantity'))['total'] or 0
            if tasked or delivered:
                raise ValidationError({
                    'detail': '产品 {} 已有派单或发货，不能删除项目'.format(
                        plan.product.model if plan.product_id else plan.pk)})
        with transaction.atomic():
            for plan in plans:
                self.perform_destroy(plan)
        return Response({'removed': len(plans)})

    @action(detail=False, methods=['get'])
    def stats(self, request):
        # 卡片是"本年度总览"，不能跟随列表筛选：
        # 走 self.get_queryset() 会把 completed_status/日期/关键词一起带上，
        # 点"待排产"后卡片会同时塌缩成筛选结果，看起来像数据丢了。
        # 用 super().get_queryset() 跳过本类的请求参数过滤，只保留软删除过滤。
        qs = super().get_queryset()
        year = _parse_year(request.query_params.get('year'))
        year_start = datetime.date(year, 1, 1)
        next_year = datetime.date(year + 1, 1, 1)
        year_qs = qs.filter(
            production_plan_category_q('productcategory'),
            effective_date__gte=year_start, effective_date__lt=next_year,
        )
        # 卡片按"电源台数"统计，且四个数互不重叠、合计等于总量。
        # 不能按状态把整条计划量塞进一张卡：计划 3 台派了 2 台后状态就是
        # 「生产中」，3 台会全部算进生产中，没派的 1 台在任何卡片上都看不到。
        # 这里按台数拆开：已发→已完成；已派未发→生产中；未派→待排产。
        tasked = models.ProductionTask.objects.filter(
            contract=OuterRef('pk'), is_delete=False,
        ).values('contract').annotate(total=Sum('quantity')).values('total')
        delivered = models.ProductDelivery.objects.filter(
            contract=OuterRef('pk'), is_delete=False,
        ).values('contract').annotate(total=Sum('quantity')).values('total')
        rows = year_qs.annotate(
            tasked_total=Coalesce(Subquery(tasked, output_field=IntegerField()),
                                  Value(0), output_field=IntegerField()),
            delivered_total=Coalesce(Subquery(delivered, output_field=IntegerField()),
                                     Value(0), output_field=IntegerField()),
        ).values('quantity', 'completed_status', 'tasked_total', 'delivered_total')

        P = models.Plan
        total_qty = pending = in_production = partial = completed = 0
        for row in rows:
            quantity = row['quantity'] or 0
            # 历史数据里派单/发货可能超过计划量，逐段夹紧避免负数与重复计数
            tasked_q = min(row['tasked_total'] or 0, quantity)
            delivered_q = min(row['delivered_total'] or 0, quantity)
            total_qty += quantity
            status = row['completed_status']
            if status == P.STATUS_COMPLETED:
                completed += quantity
            elif status == P.STATUS_PARTIAL:
                # 已发部分算完成，未发满的差额留在「部分完成」等处理
                completed += delivered_q
                partial += quantity - delivered_q
            else:
                # 生产中与待排产都按派单量切分，未派的那部分归待排产
                in_production += tasked_q
                pending += quantity - tasked_q

        monthly_values = [
            int(total or 0) for total in monthly_sums(
                year_qs, 'effective_date', 'quantity', year)
        ]
        model_rows = (
            year_qs.values('product__model')
            .annotate(total=Sum('quantity'))
            .order_by('-total')[:5]
        )
        top_models = [
            {'name': row['product__model'] or '未指定型号', 'value': row['total'] or 0}
            for row in model_rows
        ]

        return Response({
            'year': year,
            'total_qty': total_qty,
            'in_production': in_production,
            'partial': partial,
            'completed': completed,
            'pending': pending,
            'months': ['{}月'.format(month) for month in range(1, 13)],
            'monthly_values': monthly_values,
            'top_models': top_models,
        })

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """生产计划数据导出 Excel（与原版 plan_download_excel 一致）"""
        import pandas as pd
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        items = list(qs)
        attachment_map = _power_model_attachment_map(
            item.product.model for item in items if item.product_id)
        data = []
        for item in items:
            parameter = get_project_parameter(item)
            model_code = item.product.model if item.product_id else ''
            data.append({
                '合同编号': item.plan_number,
                '产品名称': item.productcategory.name if item.productcategory else '',
                '产品型号': item.product.model if item.product else '',
                '数量': item.quantity,
                '备注': item.configuration,
                '单位': item.get_unit_display(),
                '柜体颜色': parameter.get_cabinet_color_display() if parameter else '',
                '空调安装方向': (
                    parameter.get_air_condition_direction_display() if parameter else ''),
                '进出水口方向': (
                    parameter.get_water_port_direction_display() if parameter else ''),
                '显示方式': (
                    parameter.get_display_mode_display() if parameter else ''),
                '显示设备': (
                    parameter.get_display_device_display() if parameter else ''),
                '线缆配置': _cable_summary(parameter),
                '行业附件': _attachment_display_from_info(
                    attachment_map.get(model_code),
                    item.industry_attachment_code,
                    item.industry_attachment_name),
                '生效日期': item.effective_date,
                '交货日期': item.delivery_date,
            })
        df = pd.DataFrame(data)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'plan_data_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response

    @action(detail=False, methods=['get'], url_path='reserve-available')
    def reserve_available(self, request):
        """备用编号可用性检测。

        备用编号与合同编号共用列表上的「项目编号」展示位，所以必须跨表查重：
        取成 T-001 会出现两个 T-001 分组，用户无法分辨。
        """
        code = (request.query_params.get('code') or '').strip().upper()
        exclude = request.query_params.get('exclude')
        if not code:
            return Response({'available': False, 'reason': '请填写备用编号'})
        if len(code) > 20:
            return Response({'available': False, 'reason': '备用编号不能超过 20 个字符'})

        # code 全库唯一，软删批次也占着编号，查重不能带 is_delete 过滤
        qs = models.ReserveBatch.objects.filter(code=code)
        if exclude:
            try:
                qs = qs.exclude(pk=int(exclude))
            except (TypeError, ValueError):
                pass
        batch = qs.first()
        # 软删批次在保存时会被复用恢复（见 PlanSerializer._resolve_reserve_batch），
        # 这里也要放行，否则界面提示「已被使用」而保存却成功。
        if batch and not batch.is_delete:
            return Response({
                'available': False,
                'reason': '该备用编号已被使用',
                'batch': {
                    'id': batch.id,
                    'code': batch.code,
                    'plan_rows': batch.plans.filter(is_delete=False).count(),
                    'contract': batch.contract.contract_number if batch.contract else '',
                },
            })

        if models.Contract.objects.filter(
                contract_number__iexact=code, is_delete=False).exists():
            return Response({
                'available': False,
                'reason': '该编号已被合同使用，请换一个',
            })
        return Response({'available': True, 'code': code})

    @action(detail=False, methods=['post'], url_path='link-contract')
    def link_contract(self, request):
        """把备用编号批次整体关联到正式合同。

        一备一合同：批次已关联过就拒绝，避免同一批货被分到两个合同下。
        数量对不上只警告不拦截——现实里计划常按预估先下，合同是后到的。
        """
        batch_id = request.data.get('batch')
        contract_id = request.data.get('contract')
        if not batch_id or not contract_id:
            raise ValidationError({'detail': '请提供备用编号批次与合同'})

        with transaction.atomic():
            batch = models.ReserveBatch.objects.select_for_update().filter(
                pk=batch_id, is_delete=False).first()
            if batch is None:
                raise ValidationError({'detail': '备用编号不存在'})
            if batch.contract_id:
                raise ValidationError({
                    'detail': '该备用编号已关联合同 {}，不能重复关联'.format(
                        batch.contract.contract_number)})

            contract = models.Contract.objects.filter(
                pk=contract_id, is_delete=False).first()
            if contract is None:
                raise ValidationError({'detail': '合同不存在'})
            if contract.payment_completed:
                raise ValidationError({'detail': '该合同已付款完结，不能再关联新计划'})

            plans = list(batch.plans.filter(is_delete=False))
            if not plans:
                raise ValidationError({'detail': '该备用编号下没有生产计划'})
            # 无合同的计划本来就发不了货，真出现发货记录说明数据已异常
            shipped = models.ProductDelivery.objects.filter(
                contract__in=plans, is_delete=False).exists()
            if shipped:
                raise ValidationError({
                    'detail': '该备用编号下的计划已有发货记录，不能改挂合同'})

            models.Plan.objects.filter(pk__in=[p.id for p in plans]).update(
                contract=contract, update_time=timezone.now())
            batch.contract = contract
            batch.linked_at = timezone.now()
            batch.linked_by = request.user
            batch.save(update_fields=['contract', 'linked_at', 'linked_by', 'update_time'])
            merge_reserve_parameters(batch, contract)

            for plan in plans:
                plan.refresh_from_db()
                _apply_plan_status(plan, *_derive_plan_status(plan))

        return Response({
            'linked': len(plans),
            'batch': batch.code,
            'contract': contract.contract_number,
        })


class ProjectProgressViewSet(BaseModelViewSet):
    """项目进度表：按项目汇总共享节点，再展开到产品级节点。

    默认按 ProjectDocument 索引计算图纸/装箱状态，避免逐项目扫共享盘；
    需要确认文件实际存在时可传 ?verify=1（较慢）。
    """

    queryset = models.Plan.objects.select_related(
        'contract', 'contract__customer', 'reserve_batch',
        'productcategory', 'product', 'production_man').all()
    serializer_class = ProjectProgressSerializer
    permission_codes = 'plan_list'
    http_method_names = ['get', 'head', 'options']

    STATUS_KEYS = (
        'plan', 'preparation', 'purchase', 'production',
        'shipping', 'completed',
    )
    STATUS_ALIASES = {
        'pending': 'plan',
        'electrical': 'preparation',
        'mechanical': 'preparation',
        'producing': 'production',
        'packaging': 'shipping',
    }

    def get_queryset(self):
        qs = super().get_queryset().filter(
            production_plan_category_q('productcategory'))
        year = _parse_year(self.request.query_params.get('year'))
        qs = qs.filter(effective_date__year=year)
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            qs = qs.filter(effective_date__range=(start_date, end_date))
        keyword = (self.request.query_params.get('keyword') or '').strip()
        if keyword:
            qs = qs.filter(
                Q(contract__contract_number__icontains=keyword) |
                Q(contract__customer__company_name__icontains=keyword) |
                Q(reserve_batch__code__icontains=keyword) |
                Q(product__model__icontains=keyword) |
                Q(productcategory__name__icontains=keyword))
        return qs.order_by('-id')

    def _load_context(self, plans):
        contract_ids = {plan.contract_id for plan in plans if plan.contract_id}
        plan_ids = [plan.id for plan in plans]

        docs_by_contract = defaultdict(list)
        if contract_ids:
            doc_filter = (
                Q(relative_path__contains='电气') |
                Q(relative_path__contains='机械') |
                Q(relative_path__contains='机构') |
                Q(filename__startswith='附件生产任务单-') |
                Q(filename__startswith='电源装箱清单-') |
                Q(filename__startswith='附件装箱清单-')
            )
            docs = models.ProjectDocument.objects.filter(
                doc_filter, contract_id__in=contract_ids, is_delete=False,
                missing=False,
            ).only('contract_id', 'relative_path', 'filename', 'mtime').order_by(
                'mtime', 'id')
            for doc in docs:
                docs_by_contract[doc.contract_id].append(doc)

        tasks_by_plan = defaultdict(list)
        for task in models.ProductionTask.objects.filter(
                contract_id__in=plan_ids, is_delete=False,
        ).filter(
            production_power_record_category_q(),
        ).only('contract_id', 'date', 'quantity').order_by('date', 'id'):
            tasks_by_plan[task.contract_id].append(task)

        deliveries_by_plan = defaultdict(list)
        for delivery in models.ProductDelivery.objects.filter(
                contract_id__in=plan_ids, is_delete=False,
        ).filter(
            production_power_record_category_q(),
        ).only('contract_id', 'date', 'quantity').order_by('date', 'id'):
            deliveries_by_plan[delivery.contract_id].append(delivery)

        nameplates_by_plan = defaultdict(list)
        for nameplate in models.ProjectNameplate.objects.filter(
                plan_id__in=plan_ids, is_delete=False,
        ).filter(
            production_plan_category_q('plan__productcategory'),
        ).only('plan_id', 'create_time').order_by('create_time', 'id'):
            nameplates_by_plan[nameplate.plan_id].append(nameplate)

        cable_contract_ids = set()
        if contract_ids:
            cable_contract_ids = set(models.PlanCable.objects.filter(
                parameter__contract_id__in=contract_ids, is_delete=False,
            ).values_list('parameter__contract_id', flat=True).distinct())

        return (docs_by_contract, tasks_by_plan, deliveries_by_plan,
                nameplates_by_plan, cable_contract_ids)

    def _build_projects(self, plans, verify_files=False):
        groups = {}
        for plan in plans:
            groups.setdefault(project_key(plan), []).append(plan)
        (docs, tasks, deliveries, nameplates,
         cable_contract_ids) = self._load_context(plans)

        projects = []
        for group in groups.values():
            contract_id = group[0].contract_id
            project = build_project_payload(
                group,
                docs=docs.get(contract_id, []) if contract_id else [],
                tasks=tasks,
                deliveries=deliveries,
                nameplates=nameplates,
                cable_contract_ids=cable_contract_ids,
                verify_files=verify_files,
            )
            if project is not None:
                projects.append((max(plan.id for plan in group), project))

        # 最新生产计划所在项目排在最前面。
        projects.sort(key=lambda item: item[0], reverse=True)
        return [project for _plan_id, project in projects]

    def _summary(self, rows):
        by_status = {key: 0 for key in self.STATUS_KEYS}
        overdue = 0
        missing_drawings = 0
        missing = 0
        for row in rows:
            by_status[row['progress_status']] = by_status.get(
                row['progress_status'], 0) + 1
            if row['is_overdue']:
                overdue += 1
            if not (row['has_electrical'] and row['has_mechanical']):
                missing_drawings += 1
            if row['missing_items']:
                missing += 1
        return {
            'year': _parse_year(self.request.query_params.get('year')),
            'total': len(rows),
            'by_status': by_status,
            'overdue': overdue,
            'missing_drawings': missing_drawings,
            'missing': missing,
        }

    def list(self, request, *args, **kwargs):
        plans = list(self.filter_queryset(self.get_queryset()))
        rows = self._build_projects(
            plans, verify_files=_truthy(request.query_params.get('verify')))
        summary = self._summary(rows)

        statuses = {
            item.strip() for item in
            (request.query_params.get('status') or '').split(',')
            if item.strip()
        }
        statuses = {self.STATUS_ALIASES.get(item, item) for item in statuses}

        include_delivered = _truthy(request.query_params.get('include_delivered'))
        if not include_delivered and 'completed' not in statuses:
            rows = [row for row in rows if not row['has_delivery']]
        if _truthy(request.query_params.get('overdue')):
            rows = [row for row in rows if row['is_overdue']]
        if _truthy(request.query_params.get('missing')):
            rows = [row for row in rows if row['missing_items']]
        if statuses:
            rows = [row for row in rows if row['progress_status'] in statuses]

        if _truthy(request.query_params.get('all')):
            return Response({
                'count': len(rows), 'results': rows, 'summary': summary,
            })
        page = self.paginate_queryset(rows)
        if page is not None:
            response = self.get_paginated_response(page)
            response.data['summary'] = summary
            return response
        return Response({
            'count': len(rows), 'results': rows, 'summary': summary,
        })


class ProductionTaskViewSet(PowerModelInfoListMixin, BaseModelViewSet):
    queryset = models.ProductionTask.objects.select_related(
        'contract', 'contract__contract', 'contract__contract__customer',
        'contract__contract__plan_parameter',
        'contract__reserve_batch', 'contract__reserve_batch__plan_parameter',
        'contract__productcategory', 'contract__product', 'production_man',
    ).prefetch_related(
        'contract__contract__plan_parameter__cables',
        'contract__reserve_batch__plan_parameter__cables',
    ).all()
    serializer_class = ProductionTaskSerializer
    permission_codes = 'task_list'
    action_permission_codes = {
        'generate_instruction': ['task_add', 'task_edit'],
        'generate_accessory_task': ['task_add', 'task_edit'],
    }

    def _power_model_code(self, obj):
        plan = obj.contract
        return plan.product.model if plan and plan.product_id else ''

    def perform_create(self, serializer):
        # 负责人由 ProductionTaskSerializer 统一取当前登录用户
        serializer.save()
        _refresh_plan_task_status(serializer.instance.contract)

    def perform_update(self, serializer):
        old_plan = serializer.instance.contract
        task = serializer.save()
        _refresh_plan_task_status(task.contract)
        # 改挂到别的计划时，原计划也要重算
        if old_plan and old_plan.pk != task.contract_id:
            _refresh_plan_task_status(old_plan)

    def perform_destroy(self, instance):
        plan = instance.contract
        super().perform_destroy(instance)
        _refresh_plan_task_status(plan)
        if plan is None or models.ProductionTask.objects.filter(
                contract=plan, is_delete=False).exists():
            return
        contract = plan.contract if plan.contract_id else None
        if contract is not None:
            delete_contract_task_instruction_pdf(contract, task=instance)

    @action(detail=True, methods=['post'], url_path='generate-instruction')
    def generate_instruction(self, request, pk=None):
        """生成当前任务单对应的生产任务单技术说明 PDF。"""
        task = self.get_object()
        contract = task.contract.contract if task.contract_id else None
        if contract is None:
            return Response({
                'detail': '备用编号未关联合同，无法生成生产任务单技术说明',
            }, status=400)
        result = generate_contract_task_instruction_pdf(
            contract, task=task, user=request.user)
        return Response({'pdf': result.as_dict()})

    @action(detail=True, methods=['post'], url_path='generate-accessory-task')
    def generate_accessory_task(self, request, pk=None):
        """按当前任务单的生产计划生成附件生产任务单 PDF。"""
        task = self.get_object()
        plan = task.contract
        contract = plan.contract if plan and plan.contract_id else None
        if contract is None:
            return Response({
                'detail': '备用编号未关联合同，无法生成附件生产任务单',
            }, status=400)
        result = generate_accessory_task_pdf(
            contract, plan, request.user)
        return Response({'pdf': result.as_dict()})

    def get_queryset(self):
        qs = super().get_queryset().filter(
            production_power_record_category_q())
        # 同一计划可能分多次派单，列表要显示计划已派总量和剩余可派量。
        tasked = models.ProductionTask.objects.filter(
            contract=OuterRef('contract_id'), is_delete=False,
        ).values('contract_id').annotate(total=Sum('quantity')).values('total')
        qs = qs.annotate(
            plan_tasked_total=Coalesce(
                Subquery(tasked, output_field=IntegerField()),
                Value(0), output_field=IntegerField()))
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            qs = qs.filter(date__range=(start_date, end_date))
        contract_number = self.request.query_params.get('contract_number')
        if contract_number:
            qs = qs.filter(
                Q(contract__contract__contract_number__icontains=contract_number.strip()) |
                Q(contract__contract_reserve__icontains=contract_number.strip()))
        keyword = self.request.query_params.get('keyword')
        if keyword:
            qs = qs.filter(
                Q(productcategory__icontains=keyword.strip()) |
                Q(product__icontains=keyword.strip()))
        return qs.order_by('-date')

    @action(detail=False, methods=['get'])
    def stats(self, request):
        qs = self.get_queryset().filter(production_power_record_category_q())
        data = qs.aggregate(total_qty=Sum('quantity'), task_count=Count('id'))
        model_rows = (
            qs.order_by().values('product')
            .annotate(total=Sum('quantity'))
            .order_by('-total')[:5]
        )
        today = datetime.date.today()
        return Response({
            'task_count': data['task_count'],
            'total_qty': data['total_qty'] or 0,
            'top_models': [
                {'name': row['product'] or '未指定型号', 'value': row['total'] or 0}
                for row in model_rows
            ],
            'months': ['{}月'.format(month) for month in range(1, 13)],
            'monthly_values': [
                int(total or 0) for total in monthly_sums(
                    qs, 'date', 'quantity', today.year)
            ],
        })

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """派任务单数据导出"""
        import pandas as pd
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        data = []
        for t in qs:
            plan = t.contract
            # 无合同计划（备用编号）的 contract 为空，不能直接取 .contract_number
            contract = plan.contract
            plan_quantity = plan.quantity or 0
            tasked = getattr(t, 'plan_tasked_total', None)
            if tasked is None:
                tasked = models.ProductionTask.objects.filter(
                    contract=plan, is_delete=False,
                ).aggregate(total=Sum('quantity'))['total'] or 0
            data.append({
                '项目编号': plan.plan_number,
                '客户编号': (f'#{contract.customer_id}'
                             if contract and contract.customer_id else ''),
                '产品名称': (plan.productcategory.name
                             if plan.productcategory_id else t.productcategory or ''),
                '产品型号': (plan.product.model
                             if plan.product_id else t.product or ''),
                '计划数量': plan_quantity,
                '已派数量': tasked,
                '剩余可派': max(plan_quantity - tasked, 0),
                '单位': plan.get_unit_display(),
                '下单数量': t.quantity,
                '下发日期': t.date,
                '生效日期': plan.effective_date,
                '交货日期': plan.delivery_date,
                '生产状态': plan.get_completed_status_display(),
                '负责人': t.production_man.username if t.production_man else '',
            })
        df = pd.DataFrame(data)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'task_data_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response

    filter_backends = [filters.SearchFilter]
    search_fields = ['contract__contract_number', 'product']


class ContractFileViewSet(BaseModelViewSet):
    queryset = models.ContractFile.objects.select_related(
        'contract', 'contract__productcategory', 'contract__product').all()
    serializer_class = ContractFileSerializer
    permission_codes = 'contract_file_list'
    action_permission_codes = {
        'create': ['contract_file', 'edit_contract_file'],
        'update': ['edit_contract_file'],
        'partial_update': ['edit_contract_file'],
        'destroy': ['delete_contract_file'],
        'upload': ['contract_file', 'edit_contract_file'],
    }

    def get_queryset(self):
        qs = super().get_queryset().filter(
            production_plan_category_q('contract__productcategory'))
        keyword = self.request.query_params.get('keyword')
        if keyword:
            qs = qs.filter(
                Q(contract__contract__contract_number__icontains=keyword) |
                Q(contract__contract_reserve__icontains=keyword) |
                Q(contract__product__model__icontains=keyword))
        return qs.order_by('-id')

    @action(detail=False, methods=['post'], url_path='upload')
    def upload(self, request):
        """上传项目文件（电气图/说明书/其他/机械图/装箱清单）"""
        contract_id = request.data.get('contract')
        field = request.data.get('field')
        f = request.FILES.get('file')
        if not contract_id or not field or not f:
            return Response({'detail': '请选择项目编号、文件类型和文件'}, status=400)
        valid_fields = ['electrical_drawings', 'instruction', 'packing_list', 'mechanical_drawings', 'other_file']
        if field not in valid_fields:
            return Response({'detail': '无效的文件类型'}, status=400)
        obj = models.ContractFile.objects.filter(contract_id=contract_id, is_delete=False).first()
        if obj is None:
            obj = models.ContractFile(contract_id=contract_id)
        setattr(obj, field, f)
        obj.save()
        serializer = self.get_serializer(obj)
        return Response(serializer.data)


class ProductLabelViewSet(BaseModelViewSet):
    queryset = models.ProductLabel.objects.select_related(
        'product', 'product__productcategory').all()
    serializer_class = ProductLabelSerializer
    permission_codes = 'productlabel_list'

    def get_queryset(self):
        qs = super().get_queryset()
        q = self.request.query_params.get('q')
        if q:
            qs = qs.filter(product__model__icontains=q.strip())
        product_id = self.request.query_params.get('product')
        if product_id:
            qs = qs.filter(product_id=product_id)
        category_id = self.request.query_params.get('productcategory')
        if category_id:
            qs = qs.filter(product__productcategory_id=category_id)
        return qs.order_by('id')

    @action(detail=False, methods=['get'], url_path='options')
    def options(self, request):
        """铭牌库选项：产品名称、型号及已有铭牌。

        独立返回给铭牌表单使用，避免要求 product_list / productcategory_list
        权限；有 productlabel_list 权限就能维护铭牌。
        """
        categories = [
            {'id': row['id'], 'name': row['name']}
            for row in models.ProductCategory.objects.order_by('name').values('id', 'name')
        ]
        label_ids = dict(models.ProductLabel.objects.filter(
            is_delete=False).values_list('product_id', 'id'))
        products = [{
            'id': row.id,
            'model': row.model,
            'productcategory': row.productcategory_id,
            'productcategory_name': row.productcategory.name if row.productcategory else '',
            'label_id': label_ids.get(row.id),
        } for row in models.Product.objects.select_related(
            'productcategory').order_by('model')]
        return Response({'categories': categories, 'products': products})

    @action(detail=False, methods=['get'], url_path='lookup')
    def lookup(self, request):
        """按产品型号读取铭牌参数；没有铭牌时返回 null。"""
        product_id = request.query_params.get('product')
        try:
            product_id = int(product_id)
        except (TypeError, ValueError):
            return Response({'detail': '缺少产品型号'}, status=400)
        label = self.get_queryset().filter(
            product_id=product_id).order_by('-update_time', '-id').first()
        if label is None:
            return Response({})
        return Response(self.get_serializer(label).data)

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """产品铭牌数据导出"""
        import pandas as pd
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        data = [{
            '产品名称': item.product.productcategory.name if item.product.productcategory else '',
            '产品型号': item.product.model,
            '电源功率(kW)': item.power,
            '电源频率(kHz)': item.frequency,
            '供电容量(kVA)': item.sup_capacity,
            '供电电压(V)': item.sup_voltage,
            '供电频率(Hz)': item.sup_frequency,
            '供电电流(A)': item.sup_current,
            '最高进水温度(°C)': item.max_in_temp,
            '最大压力(MPa)': item.max_pressure,
            '最小流量(L/min)': item.min_flow,
            '最小压力(MPa)': item.min_pressure,
        } for item in qs]
        df = pd.DataFrame(data)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'productlabel_data_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response

    filter_backends = [filters.SearchFilter]
    search_fields = ['product__model']


def _delivery_unit(product, fallback=''):
    """发货单位取产品单位，产品未维护时才回退到计划单位。"""
    return (product.unit or fallback) if product else fallback


def _plan_delivery_row(plan):
    quantity = plan.quantity or 0
    delivered = plan.delivered or 0
    return {
        'plan': plan.id,
        'contract_product': None,
        'productcategory': (
            plan.productcategory.name if plan.productcategory else ''),
        'product': plan.product.model if plan.product else '',
        'quantity': quantity,
        'delivered': delivered,
        'remaining': max(quantity - delivered, 0),
        'unit': _delivery_unit(plan.product, plan.get_unit_display()),
        'completed_status': plan.completed_status,
    }


def _delivery_product_rows(contract):
    """合并生产计划和未生成计划的合同产品，统一成发货行。

    合同产品是发货数量的来源；已经生成生产计划的按计划剩余量计算，
    尚未生成计划的部分按合同产品数量补一行，等实际发货时再补建计划。
    """
    contract_products = list(models.Contract_Product.objects.filter(
        contract=contract,
    ).select_related('category', 'product').order_by('id'))
    delivered = models.ProductDelivery.objects.filter(
        contract=OuterRef('pk'), is_delete=False,
    ).values('contract').annotate(total=Sum('quantity')).values('total')
    plans = list(models.Plan.objects.filter(
        contract=contract, is_delete=False,
    ).select_related('productcategory', 'product').annotate(
        delivered=Coalesce(
            Subquery(delivered, output_field=IntegerField()), 0),
    ).order_by('id'))

    plans_by_product = defaultdict(list)
    for plan in plans:
        plans_by_product[(plan.productcategory_id, plan.product_id)].append(plan)

    rows = []
    used_plan_ids = set()
    for product in contract_products:
        matched = plans_by_product.get(
            (product.category_id, product.product_id), [])
        for plan in matched:
            used_plan_ids.add(plan.id)
            rows.append(_plan_delivery_row(plan))
        planned_quantity = sum((plan.quantity or 0) for plan in matched)
        unplanned = max((product.quantity or 0) - planned_quantity, 0)
        if unplanned:
            rows.append({
                'plan': None,
                'contract_product': product.id,
                'productcategory': (
                    product.category.name if product.category else ''),
                'product': product.product.model if product.product else '',
                'quantity': unplanned,
                'delivered': 0,
                'remaining': unplanned,
                'unit': _delivery_unit(product.product),
                'completed_status': models.Plan.STATUS_PENDING,
            })
    for plan in plans:
        if plan.id not in used_plan_ids:
            rows.append(_plan_delivery_row(plan))
    return rows


class ProductDeliveryViewSet(BaseModelViewSet):
    queryset = models.ProductDelivery.objects.select_related(
        'contract', 'contract__contract', 'contract__contract__customer',
        'contract__productcategory', 'contract__product', 'delivery_man',
    ).prefetch_related('contract__contract__customer__contacts').all()
    serializer_class = ProductDeliverySerializer
    permission_codes = 'delivery_list'
    action_permission_codes = {
        'create': ['delivery_add'],
        'update': ['delivery_edit'],
        'partial_update': ['delivery_edit'],
        'destroy': ['delivery_delete'],
        'batch_detail': ['delivery_list'],
        'batch_update': ['delivery_edit'],
        'batch_delete': ['delivery_delete'],
        'batch_create': ['delivery_add', 'delivery_multi'],
        'export': ['delivery_download_excel'],
        'stats': ['delivery_list'],
        'grouped': ['delivery_list'],
        'contract_items': ['delivery_list'],
        'pending_customers': ['delivery_list'],
        'pending_contracts': ['delivery_list'],
    }

    def perform_create(self, serializer):
        # 发货人由 ProductDeliverySerializer 统一取当前登录用户
        delivery = serializer.save()
        _refresh_plan_delivery_status(delivery.contract)

    def _check_quantity(self, plan, quantity, exclude_id=None):
        """校验本次发货数量不超过该计划的剩余量（编辑时排除自身）。"""
        qs = models.ProductDelivery.objects.filter(contract=plan, is_delete=False)
        if exclude_id:
            qs = qs.exclude(pk=exclude_id)
        delivered = qs.aggregate(total=Sum('quantity'))['total'] or 0
        remaining = max(plan.quantity - delivered, 0)
        if not quantity or int(quantity) <= 0:
            raise ValidationError({'detail': '发货数量必须大于 0'})
        if int(quantity) > remaining:
            raise ValidationError({'detail': '发货数量不能大于剩余数量 {}'.format(remaining)})

    def perform_update(self, serializer):
        old_plan = serializer.instance.contract
        plan = serializer.validated_data.get('contract', old_plan)
        quantity = serializer.validated_data.get('quantity', serializer.instance.quantity)
        self._check_quantity(plan, quantity, exclude_id=serializer.instance.pk)
        save_as_contact = _truthy(self.request.data.get('save_as_contact'))
        delivery = serializer.save()
        # 改挂到别的计划时，原计划也要重算
        _refresh_plan_delivery_status(delivery.contract)
        if old_plan and old_plan.pk != delivery.contract_id:
            _refresh_plan_delivery_status(old_plan)
        if save_as_contact and delivery.receiver:
            contract = delivery.contract.contract if delivery.contract else None
            if contract and contract.customer:
                save_receiver_as_contact(
                    contract.customer, delivery.receiver, delivery.receiver_phone)

    def perform_destroy(self, instance):
        plan = instance.contract
        super().perform_destroy(instance)
        _refresh_plan_delivery_status(plan)

    def get_queryset(self):
        qs = super().get_queryset()
        contract_id = self.request.query_params.get('contract')
        if contract_id:
            qs = qs.filter(contract__contract_id=contract_id)
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date and end_date:
            qs = qs.filter(date__range=(start_date, end_date))
        customer_name = self.request.query_params.get('customer_name')
        if customer_name:
            qs = qs.filter(
                contract__contract__customer__company_name__icontains=customer_name.strip())
        if _truthy(self.request.query_params.get('power_only')):
            # 发货单里的产品名称是快照，分类后来改名也不影响历史单据，
            # 因此快照名称和计划分类都要匹配。
            qs = qs.filter(production_power_record_category_q())
        return qs.order_by('-date')

    @action(detail=False, methods=['get'], url_path='pending-customers')
    def pending_customers(self, request):
        """只返回存在未发货合同产品的客户。"""
        delivered = models.ProductDelivery.objects.filter(
            contract=OuterRef('pk'), is_delete=False,
        ).values('contract').annotate(total=Sum('quantity')).values('total')
        plan_customer_ids = set(models.Plan.objects.filter(
            contract__is_delete=False,
            contract__shipping_completed=False,
            contract__customer_id__isnull=False,
            is_delete=False,
        ).annotate(
            delivered=Coalesce(
                Subquery(delivered, output_field=IntegerField()), 0),
        ).filter(quantity__gt=F('delivered')).values_list(
            'contract__customer_id', flat=True))

        planned = models.Plan.objects.filter(
            contract=OuterRef('contract'),
            productcategory=OuterRef('category'),
            product=OuterRef('product'),
            is_delete=False,
        ).values('contract').annotate(total=Sum('quantity')).values('total')
        product_customer_ids = set(models.Contract_Product.objects.filter(
            contract__is_delete=False,
            contract__shipping_completed=False,
        ).annotate(
            planned=Coalesce(
                Subquery(planned, output_field=IntegerField()), 0),
        ).filter(quantity__gt=F('planned')).values_list(
            'contract__customer_id', flat=True))

        customer_ids = plan_customer_ids | product_customer_ids
        qs = models.Customer.objects.filter(
            id__in=customer_ids, is_delete=False).prefetch_related('contacts')
        keyword = (request.query_params.get('keyword') or '').strip()
        if keyword:
            qs = qs.filter(company_name__icontains=keyword)
        qs = qs.order_by('company_name')[:200]
        return Response(CustomerSerializer(qs, many=True).data)

    @action(detail=False, methods=['get'], url_path='pending-contracts')
    def pending_contracts(self, request):
        """返回客户名下仍有未发货产品的合同，供新增发货单选择。"""
        customer_id = request.query_params.get('customer')
        if not customer_id:
            return Response([])
        include_contract = str(request.query_params.get('include_contract') or '')

        contract_ids = set(models.Contract_Product.objects.filter(
            contract__customer_id=customer_id,
            contract__is_delete=False,
            contract__shipping_completed=False,
        ).values_list('contract_id', flat=True))
        contract_ids.update(models.Plan.objects.filter(
            contract__customer_id=customer_id,
            contract__is_delete=False,
            contract__shipping_completed=False,
            is_delete=False,
        ).values_list('contract_id', flat=True))
        if include_contract.isdigit():
            contract_ids.add(int(include_contract))
        contracts = models.Contract.objects.filter(
            id__in=contract_ids, customer_id=customer_id, is_delete=False,
        ).select_related('customer').order_by('-order_number', '-id')

        rows = []
        for contract in contracts:
            if contract.shipping_completed and str(contract.id) != include_contract:
                continue
            items = _delivery_product_rows(contract)
            has_remaining = any(item['remaining'] > 0 for item in items)
            if has_remaining or str(contract.id) == include_contract:
                rows.append({
                    'id': contract.id,
                    'contract_number': contract.contract_number,
                    'customer': contract.customer_id,
                    'products': items,
                })
        return Response(rows)

    @action(detail=False, methods=['get'])
    def grouped(self, request):
        """按发货批次返回列表，展开后显示该批次的产品明细。"""
        qs = self.filter_queryset(self.get_queryset())
        groups = {}
        for delivery in qs:
            plan = delivery.contract
            contract = plan.contract if plan else None
            customer = contract.customer if contract else None
            contract_key = (
                plan.contract_id if plan and plan.contract_id
                else 'plan:{}'.format(plan.pk) if plan else '')
            key = (
                contract_key, delivery.date, customer.id if customer else None,
                delivery.receiver or '', delivery.receiver_phone or '',
                delivery.receiver_address or '', delivery.delivery_man_id,
            )
            group = groups.get(key)
            if group is None:
                group = {
                    'id': delivery.id,
                    'customer': customer.id if customer else None,
                    'customer_name': customer.company_name if customer else '',
                    'date': delivery.date,
                    'contract_id': contract_key if isinstance(contract_key, int) else None,
                    'contract_number': plan.plan_number if plan else '',
                    'contact_person': delivery.receiver or (
                        customer.primary_contact_name if customer else ''),
                    'phone': delivery.receiver_phone or (
                        customer.primary_contact_phone if customer else ''),
                    'address': delivery.receiver_address or (
                        customer.address if customer else ''),
                    'delivery_man_name': (
                        delivery.delivery_man.username
                        if delivery.delivery_man else ''),
                    'total_quantity': 0,
                    'item_count': 0,
                    'items': [],
                }
                groups[key] = group
            quantity = delivery.quantity or 0
            group['items'].append({
                'id': delivery.id,
                'plan': delivery.contract_id,
                'productcategory': delivery.productcategory or (
                    plan.productcategory.name
                    if plan and plan.productcategory else ''),
                'product': delivery.product or (
                    plan.product.model if plan and plan.product else ''),
                'quantity': quantity,
                'unit': _delivery_unit(plan.product, plan.get_unit_display()) if plan else '',
            })
            group['total_quantity'] += quantity
            group['item_count'] += 1

        page = self.paginate_queryset(list(groups.values()))
        return self.get_paginated_response(page)

    def _batch_deliveries(self, ids):
        if not isinstance(ids, list) or not ids:
            raise ValidationError({'ids': '请选择发货记录'})
        try:
            ids = list(dict.fromkeys(int(value) for value in ids))
        except (TypeError, ValueError):
            raise ValidationError({'ids': '发货记录格式不正确'})
        qs = models.ProductDelivery.objects.filter(
            pk__in=ids, is_delete=False,
        ).select_related(
            'contract', 'contract__contract__customer',
            'contract__productcategory', 'contract__product')
        delivery_map = {delivery.pk: delivery for delivery in qs}
        if len(delivery_map) != len(ids):
            raise ValidationError({'ids': '部分发货记录不存在或已删除'})
        return [delivery_map[value] for value in ids]

    @action(detail=False, methods=['get'], url_path='batch-detail')
    def batch_detail(self, request):
        raw_ids = (request.query_params.get('ids') or '').split(',')
        deliveries = self._batch_deliveries(
            [value.strip() for value in raw_ids if value.strip()])
        first = deliveries[0]
        plan_ids = {delivery.contract_id for delivery in deliveries}
        delivered_map = {
            row['contract_id']: row['total'] or 0
            for row in models.ProductDelivery.objects.filter(
                contract_id__in=plan_ids, is_delete=False,
            ).values('contract_id').annotate(total=Sum('quantity'))
        }
        items = []
        for delivery in deliveries:
            plan = delivery.contract
            total_delivered = delivered_map.get(plan.pk, 0) if plan else 0
            max_quantity = max(
                (plan.quantity if plan else 0) - (
                    total_delivered - (delivery.quantity or 0)), 0)
            items.append({
                'id': delivery.id,
                'plan': delivery.contract_id,
                'productcategory': delivery.productcategory or (
                    plan.productcategory.name
                    if plan and plan.productcategory else ''),
                'product': delivery.product or (
                    plan.product.model if plan and plan.product else ''),
                'quantity': delivery.quantity or 0,
                'max_quantity': max_quantity,
                'unit': _delivery_unit(plan.product, plan.get_unit_display()) if plan else '',
            })
        customer = first.contract.contract.customer if (
            first.contract and first.contract.contract) else None
        return Response({
            'ids': [delivery.id for delivery in deliveries],
            'customer': customer.id if customer else None,
            'customer_name': customer.company_name if customer else '',
            'date': first.date,
            'receiver': first.receiver or '',
            'receiver_phone': first.receiver_phone or '',
            'receiver_address': first.receiver_address or '',
            'items': items,
        })

    @action(detail=False, methods=['post'], url_path='batch-update')
    def batch_update(self, request):
        deliveries = self._batch_deliveries(request.data.get('ids'))
        rows = request.data.get('items')
        if not isinstance(rows, list) or not rows:
            raise ValidationError({'items': '请至少保留一条发货产品'})
        delivery_map = {delivery.pk: delivery for delivery in deliveries}
        quantities = {}
        for row in rows:
            if not isinstance(row, dict):
                raise ValidationError({'items': '发货产品格式不正确'})
            try:
                delivery_id = int(row.get('id'))
                quantity = int(row.get('quantity') or 0)
            except (TypeError, ValueError):
                raise ValidationError({'items': '发货产品格式不正确'})
            if delivery_id not in delivery_map:
                raise ValidationError({'items': '存在不属于该批次的发货产品'})
            if quantity <= 0:
                raise ValidationError({'items': '发货数量必须大于 0'})
            quantities[delivery_id] = quantity

        date = request.data.get('date')
        if date:
            try:
                date = datetime.date.fromisoformat(str(date))
            except ValueError:
                raise ValidationError({'date': '发货日期格式不正确'})
        receiver = request.data.get('receiver')
        receiver_phone = request.data.get('receiver_phone')
        receiver_address = request.data.get('receiver_address')

        with transaction.atomic():
            for delivery in deliveries:
                if date:
                    delivery.date = date
                if receiver is not None:
                    delivery.receiver = str(receiver).strip()
                if receiver_phone is not None:
                    delivery.receiver_phone = str(receiver_phone).strip()
                if receiver_address is not None:
                    delivery.receiver_address = str(receiver_address).strip()
                if delivery.pk in quantities:
                    self._check_quantity(
                        delivery.contract, quantities[delivery.pk],
                        exclude_id=delivery.pk)
                    delivery.quantity = quantities[delivery.pk]
                delivery.save()
                _refresh_plan_delivery_status(delivery.contract)
        return Response({'updated': len(deliveries)})

    @action(detail=False, methods=['post'], url_path='batch-delete')
    def batch_delete(self, request):
        deliveries = self._batch_deliveries(request.data.get('ids'))
        with transaction.atomic():
            for delivery in deliveries:
                self.perform_destroy(delivery)
        return Response({'removed': len(deliveries)})

    @action(detail=False, methods=['get'], url_path='contract-items')
    def contract_items(self, request):
        """按项目号（合同）返回待发货物料清单。

        一个项目号下可能有多条生产计划（每个产品一条），前端据此渲染多行；
        每行带上计划量、已发量、剩余量，避免用户超发。
        """
        contract_id = request.query_params.get('contract')
        if not contract_id:
            return Response({'detail': '请提供项目号'}, status=400)
        contract = models.Contract.objects.filter(pk=contract_id).select_related(
            'customer').prefetch_related('customer__contacts').first()
        if contract is None:
            return Response({'detail': '项目号不存在'}, status=404)

        items = _delivery_product_rows(contract)

        customer = contract.customer
        contacts = [
            {
                'name': c.name,
                'phone': c.phone or '',
                'title': c.title or '',
                'is_primary': c.is_primary,
            }
            for c in customer.contacts.all()
        ]
        return Response({
            'contract': contract.id,
            'contract_number': contract.contract_number,
            'customer': customer.id,
            'customer_name': customer.company_name,
            'contact_person': customer.primary_contact_name,
            'phone': customer.primary_contact_phone,
            'address': customer.address or '',
            'contacts': contacts,
            'items': items,
        })

    @action(detail=False, methods=['post'], url_path='batch-create')
    def batch_create(self, request):
        """一次提交多行发货（同一项目号下的多个产品）。

        任一行校验失败则整批不落库，避免出现「发了一半」的单据。
        """
        contract_id = request.data.get('contract')
        date = request.data.get('date')
        rows = request.data.get('items') or []

        if not contract_id:
            return Response({'detail': '请选择项目号'}, status=400)
        if not date:
            return Response({'detail': '请选择发货日期'}, status=400)
        if not rows:
            return Response({'detail': '请至少填写一行发货产品'}, status=400)

        contract = models.Contract.objects.filter(pk=contract_id).select_related('customer').first()
        if contract is None:
            return Response({'detail': '项目号不存在'}, status=400)
        customer = contract.customer

        errors = []
        prepared = []
        for index, row in enumerate(rows, start=1):
            plan = None
            product = None
            plan_id = row.get('plan')
            contract_product_id = row.get('contract_product')
            if plan_id:
                plan = models.Plan.objects.filter(
                    pk=plan_id, contract=contract).first()
                if plan is None:
                    errors.append('第 {} 行：产品不存在或不属于该项目号'.format(index))
                    continue
                remaining = max(plan.quantity - (
                    models.ProductDelivery.objects.filter(
                        contract=plan, is_delete=False,
                    ).aggregate(total=Sum('quantity'))['total'] or 0), 0)
                name = plan.productcategory.name if plan.productcategory else ''
                model = plan.product.model if plan.product else ''
            elif contract_product_id:
                product = models.Contract_Product.objects.filter(
                    pk=contract_product_id, contract=contract).select_related(
                    'category', 'product').first()
                if product is None:
                    errors.append('第 {} 行：合同产品不存在或不属于该项目号'.format(index))
                    continue
                planned = models.Plan.objects.filter(
                    contract=contract,
                    productcategory=product.category,
                    product=product.product,
                    is_delete=False,
                ).aggregate(total=Sum('quantity'))['total'] or 0
                remaining = max((product.quantity or 0) - planned, 0)
                if remaining <= 0:
                    errors.append('第 {} 行：该合同产品已全部生成生产计划'.format(index))
                    continue
                name = product.category.name if product.category else ''
                model = product.product.model if product.product else ''
            else:
                errors.append('第 {} 行：缺少产品或合同产品'.format(index))
                continue

            try:
                quantity = int(row.get('quantity') or 0)
            except (TypeError, ValueError):
                quantity = 0
            if quantity <= 0:
                errors.append('第 {} 行：发货数量必须大于 0'.format(index))
                continue
            if quantity > remaining:
                errors.append('第 {} 行：{} {} 发货数量 {} 超出剩余数量 {}'.format(
                    index, name, model, quantity, remaining))
                continue
            prepared.append((plan, product, quantity, row))

        if errors:
            return Response({'detail': '；'.join(errors)}, status=400)

        receiver = (request.data.get('receiver') or '').strip()
        receiver_phone = (request.data.get('receiver_phone') or '').strip()
        receiver_address = (request.data.get('receiver_address') or '').strip()
        if not receiver:
            receiver = customer.primary_contact_name
        if not receiver_phone:
            receiver_phone = customer.primary_contact_phone
        if not receiver_address:
            receiver_address = customer.address or ''
        # 收货人只落单据快照，不默认改动客户档案；用户明确勾选才回写联系人
        save_as_contact = _truthy(request.data.get('save_as_contact'))

        with transaction.atomic():
            for plan, product, quantity, row in prepared:
                # 合同产品尚未生成计划时，发货即补建计划，后续状态推导仍沿用计划。
                if plan is None:
                    planned = models.Plan.objects.filter(
                        contract=contract,
                        productcategory=product.category,
                        product=product.product,
                        is_delete=False,
                    ).aggregate(total=Sum('quantity'))['total'] or 0
                    plan_quantity = max((product.quantity or 0) - planned, 0)
                    if plan_quantity <= 0:
                        raise ValidationError({
                            'detail': '合同产品剩余数量已变化，请刷新后重试',
                        })
                    if quantity > plan_quantity:
                        raise ValidationError({
                            'detail': '发货数量超出合同产品剩余数量，请刷新后重试',
                        })
                    plan = models.Plan.objects.create(
                        contract=contract,
                        productcategory=product.category,
                        product=product.product,
                        quantity=plan_quantity,
                        production_man=request.user,
                        effective_date=date,
                        delivery_date=date,
                        configuration=product.description or '',
                    )
                models.ProductDelivery.objects.create(
                    date=date,
                    contract=plan,
                    productcategory=row.get('productcategory') or (
                        plan.productcategory.name if plan.productcategory else ''),
                    product=row.get('product') or (plan.product.model if plan.product else ''),
                    quantity=quantity,
                    delivery_man=request.user,
                    receiver=receiver,
                    receiver_phone=receiver_phone,
                    receiver_address=receiver_address,
                )
                _refresh_plan_delivery_status(plan)

        if save_as_contact and receiver:
            save_receiver_as_contact(customer, receiver, receiver_phone)

        return Response({'created': len(prepared)}, status=201)


    @action(detail=False, methods=['get'])
    def stats(self, request):
        """本年度分月发货数量 + 本年发货汇总"""
        today = datetime.date.today()
        months = ['{}月'.format(month) for month in range(1, 13)]
        delivery_qs = models.ProductDelivery.objects.filter(is_delete=False)
        if _truthy(request.query_params.get('power_only')):
            delivery_qs = delivery_qs.filter(
                production_power_record_category_q())
        values = [
            int(total or 0) for total in monthly_sums(
                delivery_qs, 'date', 'quantity', today.year)
        ]
        year_qs = delivery_qs.filter(
            date__gte=datetime.date(today.year, 1, 1),
            date__lt=datetime.date(today.year + 1, 1, 1),
        )
        data = year_qs.aggregate(
            total_qty=Sum('quantity'), delivery_count=Count('id'))
        top_customers = (
            year_qs.values('contract__contract__customer__company_name')
            .annotate(total=Sum('quantity'))
            .order_by('-total')[:5]
        )
        category_rows = (
            year_qs.values('productcategory')
            .annotate(total=Sum('quantity'))
            .order_by('-total')[:5]
        )
        return Response({
            'months': months,
            'values': values,
            'chart_total': data['total_qty'] or 0,
            'delivery_count': data['delivery_count'] or 0,
            'total_qty': data['total_qty'] or 0,
            'top_customers': [
                {'name': row['contract__contract__customer__company_name'] or '未指定客户',
                 'value': row['total'] or 0}
                for row in top_customers
            ],
            'product_categories': [
                {'name': row['productcategory'] or '未分类',
                 'value': row['total'] or 0}
                for row in category_rows
            ],
        })

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """发货信息导出"""
        import pandas as pd
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        data = []
        for d in qs:
            contract = d.contract.contract if d.contract else None
            customer = contract.customer if contract else None
            data.append({
                '客户名称': customer.company_name if customer else '',
                '发货日期': d.date,
                '项目编号': d.contract.plan_number if d.contract else '',
                '产品名称': d.productcategory or '',
                '产品型号': d.product or '',
                '数量': d.quantity,
                '收货人': d.receiver or (
                    customer.primary_contact_name if customer else ''),
                '收货人联系电话': d.receiver_phone or (
                    customer.primary_contact_phone if customer else ''),
                '收货地址': d.receiver_address or (
                    customer.address if customer else ''),
                '发货人': d.delivery_man.username if d.delivery_man else '',
            })
        df = pd.DataFrame(data)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'delivery_data_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response

    filter_backends = [filters.SearchFilter]
    search_fields = ['contract__contract__customer__company_name']
