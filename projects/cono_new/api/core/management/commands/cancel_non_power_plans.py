"""批量取消非感应加热电源、非感应斩波电源的生产计划。

默认只预演，确认后加 --apply。已有派单或发货的计划默认跳过，避免误删
正常业务数据；确需取消时再加 --include-with-business。
"""
from collections import Counter

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q, Sum

from api.core import models
from cono.tools.plan_categories import production_plan_category_q


class Command(BaseCommand):
    help = '批量取消非感应加热电源、非感应斩波电源的生产计划（默认预演）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='实际取消计划；不加时只预演。')
        parser.add_argument(
            '--contract', help='只处理指定合同 ID 或合同号。')
        parser.add_argument(
            '--include-with-business', action='store_true',
            help='已有派单或发货的计划也取消（只取消计划，不删除派单/发货记录）。')
        parser.add_argument(
            '--limit', type=int, default=50,
            help='预览时最多打印多少条，默认 50。')

    def _plans(self, options):
        qs = models.Plan.objects.filter(is_delete=False).exclude(
            production_plan_category_q('productcategory'),
        ).select_related('productcategory', 'product', 'contract',
                         'reserve_batch').order_by('id')
        value = (options.get('contract') or '').strip()
        if value:
            lookup = Q(contract__contract_number=value)
            if value.isdigit():
                lookup |= Q(contract_id=int(value))
            qs = qs.filter(lookup)
        return qs

    def _business_counts(self, plan):
        tasked = models.ProductionTask.objects.filter(
            contract=plan, is_delete=False,
        ).aggregate(total=Sum('quantity'))['total'] or 0
        delivered = models.ProductDelivery.objects.filter(
            contract=plan, is_delete=False,
        ).aggregate(total=Sum('quantity'))['total'] or 0
        return tasked, delivered

    def handle(self, *args, **options):
        apply_changes = options['apply']
        include_business = options['include_with_business']
        limit = options['limit']

        plans = list(self._plans(options))
        skipped = []
        targets = []
        by_category = Counter()
        for plan in plans:
            tasked, delivered = self._business_counts(plan)
            if (tasked or delivered) and not include_business:
                skipped.append((plan, tasked, delivered))
                continue
            targets.append(plan)
            by_category[plan.productcategory.name if plan.productcategory_id else '未分类'] += 1

        self.stdout.write('命中非目标分类计划：{} 条'.format(len(plans)))
        if by_category:
            self.stdout.write('按产品分类：')
            for name, count in by_category.most_common():
                self.stdout.write('  {}: {} 条'.format(name, count))
        if skipped:
            self.stdout.write(self.style.WARNING(
                '有 {} 条已有派单或发货，默认跳过（加 --include-with-business 可取消）：'.format(
                    len(skipped))))
            for plan, tasked, delivered in skipped[:limit]:
                self.stdout.write(
                    '  id={} {} / {}：已派单 {}，已发货 {}'.format(
                        plan.id,
                        plan.contract.contract_number if plan.contract_id else (
                            plan.reserve_batch.code if plan.reserve_batch_id else ''),
                        plan.product.model if plan.product_id else '',
                        tasked, delivered))

        self.stdout.write('')
        self.stdout.write('可取消计划：{} 条'.format(len(targets)))
        for plan in targets[:limit]:
            self.stdout.write('  id={} {} / {} / {}'.format(
                plan.id,
                plan.contract.contract_number if plan.contract_id else (
                    plan.reserve_batch.code if plan.reserve_batch_id else ''),
                plan.productcategory.name if plan.productcategory_id else '',
                plan.product.model if plan.product_id else ''))
        if len(targets) > limit:
            self.stdout.write('  ... 另有 {} 条未显示（--limit 可调整）'.format(
                len(targets) - limit))

        if not apply_changes:
            self.stdout.write('')
            self.stdout.write(self.style.WARNING(
                '当前为预演模式，未修改任何计划。确认后加 --apply 执行。'))
            return
        if not targets:
            self.stdout.write(self.style.SUCCESS('没有需要取消的计划。'))
            return

        with transaction.atomic():
            models.Plan.objects.filter(
                pk__in=[plan.pk for plan in targets], is_delete=False,
            ).update(is_delete=True)

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(
            '已取消 {} 条计划。'.format(len(targets))))
