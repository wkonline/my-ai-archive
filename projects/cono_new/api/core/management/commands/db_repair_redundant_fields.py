"""修复冗余字段/派生缓存的数据漂移。

默认只打印将要修改的行，不写库；确认后加 --apply。
默认只处理低风险项：客户冗余列、备用编号文本、行金额、项目编号。
合同汇总金额必须显式指定 --only contract_totals，因为它会影响财务口径。
"""

import json
from decimal import Decimal

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce

from cono import models


SAFE_TARGETS = ('customers', 'reserve', 'line_amounts', 'workflow_numbers')
ALL_TARGETS = SAFE_TARGETS + ('contract_totals', 'return_status')

TARGET_DESCRIPTIONS = {
    'customers': '把合同明细/维修/返件/发货/回款/发票的 customer 回填为上级单据客户',
    'reserve': '把 plan.contract_reserve 回填为 reserve_batch.code',
    'line_amounts': '把 contract_product.total_price 重算为 quantity * price',
    'workflow_numbers': '把 project_workflow.project_number 回填为合同号',
    'contract_totals': '按合同明细重算 contract.quantity / total_price（会影响财务口径）',
    'return_status': '把“返件记录已全部软删除但状态仍为已发货”的工单改回未发货',
}


def _money(value):
    return Decimal(value or 0).quantize(Decimal('0.01'))


class Command(BaseCommand):
    help = '修复冗余字段/派生缓存的数据漂移（默认 dry-run）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='实际写库；不加时只打印将要修改的行')
        parser.add_argument(
            '--only', default='',
            help='逗号分隔：customers,reserve,line_amounts,workflow_numbers,contract_totals,return_status；all 表示全部')
        parser.add_argument(
            '--json', action='store_true',
            help='输出全部待修复行的 JSON，便于逐条核对')
        parser.add_argument(
            '--include-legacy', action='store_true',
            help='return_status 修复时，连“从未有返件记录”的历史工单也改回未发货')

    def handle(self, *args, **options):
        targets = self._parse_targets(options['only'])
        apply = options['apply']
        self.detail = options['json']
        self.include_legacy = options['include_legacy']
        results = []
        context = transaction.atomic() if apply else _NullContext()
        with context:
            for target in targets:
                results.append(getattr(self, '_run_' + target)(apply))
        if self.detail:
            self.stdout.write(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            self._print_results(results, apply)

    def _parse_targets(self, value):
        if not value:
            return SAFE_TARGETS
        if value.strip() == 'all':
            return ALL_TARGETS
        targets = tuple(item.strip() for item in value.split(',') if item.strip())
        unknown = set(targets) - set(ALL_TARGETS)
        if unknown:
            raise CommandError('未知修复项：{}；可选：{}'.format(
                ', '.join(sorted(unknown)), ', '.join(ALL_TARGETS)))
        return targets

    def _result(self, name, count, samples, applied):
        return {
            'name': name,
            'description': TARGET_DESCRIPTIONS[name],
            'count': count,
            'samples': samples,
            'applied': applied,
        }

    def _sample_rows(self, queryset):
        return queryset if self.detail else queryset[:5]

    def _sample(self, label, obj, old, new):
        return '{}#{}: {}→{}'.format(label, obj.pk, old, new)

    def _run_customers(self, apply):
        specs = (
            ('contract_product', models.Contract_Product.objects.exclude(
                customer_id=F('contract__customer_id')).select_related('contract'),
             lambda obj: obj.contract.customer_id),
            ('service_detail', models.ServiceDetail.objects.filter(
                is_delete=False).exclude(
                customer_id=F('service__customer_id')).select_related('service'),
             lambda obj: obj.service.customer_id),
            ('return_product', models.ReturnProduct.objects.filter(
                is_delete=False).exclude(
                customer_id=F('service__customer_id')).select_related('service'),
             lambda obj: obj.service.customer_id),
            ('product_delivery', models.ProductDelivery.objects.filter(
                is_delete=False, contract__contract__isnull=False).exclude(
                customer_id=F('contract__contract__customer_id')).select_related(
                'contract__contract'),
             lambda obj: obj.contract.contract.customer_id),
            ('collection', models.Collection.objects.filter(
                is_delete=False).exclude(
                customer_id=F('contract__customer_id')).select_related('contract'),
             lambda obj: obj.contract.customer_id),
            ('invoice', models.Invoice.objects.filter(
                is_delete=False).exclude(
                customer_id=F('contract__customer_id')).select_related('contract'),
             lambda obj: obj.contract.customer_id),
        )
        total = 0
        samples = []
        for label, queryset, expected in specs:
            count = queryset.count()
            total += count
            for obj in self._sample_rows(queryset):
                samples.append(self._sample(label, obj, obj.customer_id, expected(obj)))
            if apply:
                for obj in queryset.iterator():
                    type(obj).objects.filter(pk=obj.pk).update(customer_id=expected(obj))
        return self._result('customers', total, samples, apply)

    def _run_reserve(self, apply):
        queryset = models.Plan.objects.filter(
            is_delete=False, reserve_batch__isnull=False,
        ).exclude(contract_reserve='').exclude(
            contract_reserve=F('reserve_batch__code')).select_related('reserve_batch')
        count = queryset.count()
        samples = [
            self._sample('plan', obj, obj.contract_reserve, obj.reserve_batch.code)
            for obj in self._sample_rows(queryset)
        ]
        if apply:
            for obj in queryset.iterator():
                models.Plan.objects.filter(pk=obj.pk).update(
                    contract_reserve=obj.reserve_batch.code)
        return self._result('reserve', count, samples, apply)

    def _run_line_amounts(self, apply):
        queryset = models.Contract_Product.objects.exclude(
            total_price=F('quantity') * F('price'))
        count = queryset.count()
        samples = []
        for obj in self._sample_rows(queryset):
            expected = _money(Decimal(obj.quantity or 0) * (obj.price or Decimal('0')))
            samples.append(self._sample('contract_product', obj, obj.total_price, expected))
        if apply:
            for obj in queryset.iterator():
                expected = _money(Decimal(obj.quantity or 0) * (obj.price or Decimal('0')))
                models.Contract_Product.objects.filter(pk=obj.pk).update(
                    total_price=expected)
        return self._result('line_amounts', count, samples, apply)

    def _run_workflow_numbers(self, apply):
        workflow_model = apps.get_model('core', 'ProjectWorkflow')
        queryset = workflow_model.objects.filter(
            is_delete=False, contract__isnull=False,
        ).exclude(project_number='').exclude(
            project_number=F('contract__contract_number')).select_related('contract')
        count = queryset.count()
        samples = [
            self._sample('project_workflow', obj, obj.project_number,
                         obj.contract.contract_number)
            for obj in self._sample_rows(queryset)
        ]
        if apply:
            for obj in queryset.iterator():
                workflow_model.objects.filter(pk=obj.pk).update(
                    project_number=obj.contract.contract_number)
        return self._result('workflow_numbers', count, samples, apply)

    def _run_return_status(self, apply):
        queryset = (
            models.Service.objects.filter(is_delete=False, return_status=2)
            .annotate(
                total_returns=Count('returnproduct'),
                active_returns=Count(
                    'returnproduct',
                    filter=Q(returnproduct__is_delete=False)),
            )
            .filter(active_returns=0)
        )
        stale_deleted = queryset.filter(total_returns__gt=0)
        legacy = queryset.filter(total_returns=0)
        stale_count = stale_deleted.count()
        legacy_count = legacy.count()
        target = queryset if self.include_legacy else stale_deleted
        count = target.count()
        samples = [
            self._sample('return_status/deleted', obj, obj.return_status, 1)
            for obj in self._sample_rows(stale_deleted)
        ]
        if self.include_legacy:
            samples.extend(
                self._sample('return_status/legacy', obj, obj.return_status, 1)
                for obj in self._sample_rows(legacy)
            )
        if apply:
            for obj in target.iterator():
                models.Service.objects.filter(pk=obj.pk).update(return_status=1)
        description = TARGET_DESCRIPTIONS['return_status']
        if legacy_count:
            description += '；另有 {} 条无任何返件记录，{}'.format(
                legacy_count,
                '本次一并处理' if self.include_legacy else '需 --include-legacy 才处理')
        return {
            'name': 'return_status',
            'description': description,
            'count': count,
            'samples': samples,
            'applied': apply,
            'stale_deleted': stale_count,
            'legacy_no_record': legacy_count,
        }

    def _run_contract_totals(self, apply):
        queryset = (
            models.Contract.objects.filter(
                is_delete=False, contract_product__isnull=False)
            .annotate(
                expected_quantity=Coalesce(Sum('contract_product__quantity'), 0),
                expected_total=Coalesce(
                    Sum('contract_product__total_price'), Decimal('0.00')))
            .exclude(
                quantity=F('expected_quantity'),
                total_price=F('expected_total'))
        )
        count = queryset.count()
        samples = [
            'contract#{}: 数量 {}→{}，金额 {}→{}'.format(
                obj.pk, obj.quantity, obj.expected_quantity,
                obj.total_price, obj.expected_total)
            for obj in self._sample_rows(queryset)
        ]
        if apply:
            for obj in queryset.iterator():
                obj.refresh_totals()
        return self._result('contract_totals', count, samples, apply)

    def _print_results(self, results, apply):
        headers = ('修复项', '说明', '待修复数', '样例')
        rows = [
            (item['name'], item['description'], str(item['count']),
             '；'.join(item['samples']) or '-')
            for item in results
        ]
        widths = [len(header) for header in headers]
        for row in rows:
            for index, cell in enumerate(row):
                widths[index] = max(widths[index], len(cell))

        def render(row):
            return ' | '.join(cell.ljust(widths[index]) for index, cell in enumerate(row))

        self.stdout.write(render(headers))
        self.stdout.write('-+-'.join('-' * width for width in widths))
        for row in rows:
            self.stdout.write(render(row))

        if apply:
            self.stdout.write(self.style.SUCCESS('已按上表写库'))
        else:
            self.stdout.write(self.style.WARNING(
                '当前是 dry-run，未写库；确认后加 --apply'))


class _NullContext:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False
