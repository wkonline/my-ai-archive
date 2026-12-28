"""数据库冗余字段一致性审计。

只读检查，不修改任何数据。用于在删列/合并字段前确认冗余列是否已经漂移。
"""

import json
from decimal import Decimal

from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce

from cono import models


class Command(BaseCommand):
    help = '检查冗余字段与派生缓存是否一致（只读）'

    def add_arguments(self, parser):
        parser.add_argument('--json', action='store_true', help='输出 JSON')
        parser.add_argument(
            '--fail-on-issues', action='store_true',
            help='发现问题时返回非 0，适合放进定时任务/CI')

    def handle(self, *args, **options):
        checks = self._checks()
        results = []
        for item in checks:
            key, title, description, queryset = item[:4]
            legacy = item[4] if len(item) > 4 else False
            count = queryset.count()
            sample_ids = list(queryset.values_list('pk', flat=True)[:5])
            results.append({
                'key': key,
                'title': title,
                'description': description,
                'count': count,
                'sample_ids': sample_ids,
                'legacy': legacy,
            })

        if options['json']:
            self.stdout.write(json.dumps(results, ensure_ascii=False, indent=2))
        else:
            self._print_table(results)

        issues = [
            item for item in results if item['count'] and not item['legacy']]
        if issues and options['fail_on_issues']:
            raise CommandError('发现 {} 项冗余字段不一致'.format(len(issues)))

    def _checks(self):
        plan_completed_mismatch = models.Plan.objects.filter(is_delete=False).filter(
            (Q(completed=True) & ~Q(completed_status=models.Plan.STATUS_COMPLETED)) |
            (Q(completed=False) & Q(completed_status=models.Plan.STATUS_COMPLETED))
        )
        contract_quantity_mismatch = (
            models.Contract.objects.filter(
                is_delete=False, contract_product__isnull=False)
            .annotate(item_qty=Coalesce(Sum('contract_product__quantity'), 0))
            .exclude(quantity=F('item_qty'))
        )
        contract_amount_mismatch = (
            models.Contract.objects.filter(
                is_delete=False, contract_product__isnull=False)
            .annotate(
                item_amount=Coalesce(
                    Sum('contract_product__total_price'), Decimal('0.00')))
            .exclude(total_price=F('item_amount'))
        )
        quotation_amount_mismatch = (
            models.Quotation.objects.filter(is_delete=False)
            .annotate(
                item_amount=Coalesce(
                    Sum('items__amount', filter=Q(items__is_delete=False)),
                    Decimal('0.00')))
            .exclude(total_amount=F('item_amount'))
        )
        project_workflow_model = apps.get_model('core', 'ProjectWorkflow')
        return_status_base = (
            models.Service.objects.filter(is_delete=False, return_status=2)
            .annotate(
                total_returns=Count('returnproduct'),
                active_returns=Count(
                    'returnproduct',
                    filter=Q(returnproduct__is_delete=False)),
            )
            .filter(active_returns=0)
        )
        return_status_missing_return = return_status_base.filter(
            total_returns__gt=0)
        return_status_legacy = return_status_base.filter(total_returns=0)
        return_status_with_return = (
            models.Service.objects.filter(is_delete=False, return_status=1)
            .annotate(
                return_count=Count(
                    'returnproduct', filter=Q(returnproduct__is_delete=False)))
            .filter(return_count__gt=0)
        )

        return (
            (
                'contract_product_customer',
                '合同明细 customer 与合同客户不一致',
                'contract_product.customer_id 应等于 contract.customer_id；删列前必须为 0。',
                models.Contract_Product.objects.exclude(
                    customer_id=F('contract__customer_id')),
            ),
            (
                'service_detail_customer',
                '维修明细 customer 与工单客户不一致',
                'service_detail.customer_id 应等于 service.customer_id。',
                models.ServiceDetail.objects.filter(is_delete=False).exclude(
                    customer_id=F('service__customer_id')),
            ),
            (
                'return_product_customer',
                '返件 customer 与工单客户不一致',
                'return_product.customer_id 应等于 service.customer_id。',
                models.ReturnProduct.objects.filter(is_delete=False).exclude(
                    customer_id=F('service__customer_id')),
            ),
            (
                'product_delivery_customer',
                '发货 customer 与合同客户不一致',
                'product_delivery.customer_id 应等于 plan.contract.customer_id。',
                models.ProductDelivery.objects.filter(
                    is_delete=False, contract__contract__isnull=False,
                ).exclude(customer_id=F('contract__contract__customer_id')),
            ),
            (
                'collection_customer',
                '回款 customer 与合同客户不一致',
                'collection.customer_id 应等于 contract.customer_id。',
                models.Collection.objects.filter(is_delete=False).exclude(
                    customer_id=F('contract__customer_id')),
            ),
            (
                'invoice_customer',
                '发票 customer 与合同客户不一致',
                'invoice.customer_id 应等于 contract.customer_id。',
                models.Invoice.objects.filter(is_delete=False).exclude(
                    customer_id=F('contract__customer_id')),
            ),
            (
                'plan_completed',
                '计划 completed 布尔值与 completed_status 不一致',
                'completed 只是旧系统兼容缓存，应与 completed_status=3（已完成）一致。',
                plan_completed_mismatch,
            ),
            (
                'contract_quantity',
                '合同 quantity 与明细数量合计不一致',
                'contract.quantity 是 contract_product 的汇总快照（仅统计有明细的合同）。',
                contract_quantity_mismatch,
            ),
            (
                'contract_total_price',
                '合同 total_price 与明细金额合计不一致',
                'contract.total_price 是 contract_product 的汇总快照（仅统计有明细的合同）。',
                contract_amount_mismatch,
            ),
            (
                'contract_product_total_price',
                '合同明细 total_price 与 quantity*price 不一致',
                '行金额应等于数量乘单价，导入/保存时已重算。',
                models.Contract_Product.objects.exclude(
                    total_price=F('quantity') * F('price')),
            ),
            (
                'quotation_total_amount',
                '报价单 total_amount 与明细金额合计不一致',
                'quotation.total_amount 是未删除 quotation_item 的汇总快照。',
                quotation_amount_mismatch,
            ),
            (
                'service_return_status_missing',
                '工单已发货但返件记录已全部软删除',
                'service.return_status=2 且曾有 return_product，但有效记录为 0；应改回未发货。',
                return_status_missing_return,
            ),
            (
                'service_return_status_legacy',
                '工单已发货但从未有返件记录（历史例外）',
                '老数据可能只改状态未登记返件单；不计入失败，需业务确认。',
                return_status_legacy,
                True,
            ),
            (
                'service_return_status_extra',
                '工单未发货但已有返件记录',
                '存在未删除 return_product 时 service.return_status 应为 2。',
                return_status_with_return,
            ),
            (
                'plan_contract_reserve',
                '计划 contract_reserve 与备用编号不一致',
                'contract_reserve 是旧版文本列，存在 reserve_batch 时应与 code 一致。',
                models.Plan.objects.filter(
                    is_delete=False, reserve_batch__isnull=False,
                ).exclude(contract_reserve='').exclude(
                    contract_reserve=F('reserve_batch__code')),
            ),
            (
                'project_workflow_project_number',
                '项目工作流 project_number 与合同号不一致',
                'project_number 是展示快照，有正式合同时应与 contract_number 一致。',
                project_workflow_model.objects.filter(
                    is_delete=False, contract__isnull=False,
                ).exclude(project_number='').exclude(
                    project_number=F('contract__contract_number')),
            ),
        )

    def _print_table(self, results):
        headers = ('检查项', '说明', '不一致数', '样例 ID')
        rows = [
            (item['title'], item['description'], str(item['count']),
             ','.join(str(pk) for pk in item['sample_ids']) or '-')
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

        issues = [
            item for item in results if item['count'] and not item['legacy']]
        legacy = [
            item for item in results if item['count'] and item['legacy']]
        if issues:
            self.stdout.write(self.style.WARNING(
                '共 {} 项存在不一致，详见 docs/database_audit.md'.format(len(issues))))
        if legacy:
            self.stdout.write(self.style.WARNING(
                '历史例外 {} 项（不计入失败）：{}'.format(
                    len(legacy), '、'.join(item['title'] for item in legacy))))
        if not issues and not legacy:
            self.stdout.write(self.style.SUCCESS('所有冗余字段一致性检查通过'))
        elif not issues:
            self.stdout.write(self.style.SUCCESS('无新增不一致；历史例外见上'))
