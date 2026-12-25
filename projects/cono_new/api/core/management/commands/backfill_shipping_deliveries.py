"""为历史合同补发货记录，并标记发货完结。

发货日期优先取发票日期（默认取最新一张，可用 --invoice-date-mode earliest
改成最早一张）；没有发票时取合同日期。

数量按合同产品扣减已有发货记录，只补差额。生产计划不参与：不创建、不修改
可见的生产计划，也不刷新计划状态。为满足 ProductDelivery.contract 外键，
只创建 is_delete=True 的隐藏占位计划，这些计划不会出现在生产计划列表。

默认只预演，不写库。确认后加 --apply。

    python manage.py backfill_shipping_deliveries --exclude CN2026W0824 ...
    python manage.py backfill_shipping_deliveries --apply --exclude CN2026W0824 ...
"""
from collections import defaultdict
from contextlib import nullcontext

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Q

from api.core import models


class Command(BaseCommand):
    help = '为除排除合同外的历史合同补发货记录并标记发货完结（默认只预演）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--exclude', nargs='+', required=True, metavar='CONTRACT_NUMBER',
            help='仍需发货、不能处理的合同号；可一次传多个。')
        parser.add_argument(
            '--apply', action='store_true',
            help='实际写库。不加此参数时只预演，不修改数据。')
        parser.add_argument(
            '--delivery-man',
            help='指定发货人用户名或 ID；默认使用客户业务员，找不到时用管理员。')
        parser.add_argument(
            '--invoice-date-mode', choices=('latest', 'earliest'),
            default='latest',
            help='一张合同有多张发票时取哪张的日期，默认 latest。')
        parser.add_argument(
            '--limit', type=int, default=50,
            help='预演时最多打印多少张合同，0 表示全部打印，默认 50。')

    def _resolve_delivery_man(self, value):
        if not value:
            return None
        lookup = Q(username=value)
        if str(value).isdigit():
            lookup |= Q(pk=int(value))
        return models.User.objects.filter(lookup).first()

    def _fallback_delivery_man(self):
        return (models.User.objects.filter(role='admin').order_by('id').first()
                or models.User.objects.order_by('id').first())

    def _contracts(self, excluded):
        return models.Contract.objects.filter(
            is_delete=False,
        ).exclude(
            contract_number__in=excluded,
        ).select_related(
            'customer', 'customer__saler',
        ).order_by('contract_number')

    def _delivery_date(self, contract, mode):
        invoices = models.Invoice.objects.filter(
            contract=contract, is_delete=False,
        ).order_by('date', 'id')
        invoice = invoices.first() if mode == 'earliest' else invoices.last()
        return (invoice.date if invoice else contract.date), invoice

    def _product_rows(self, contract):
        """返回 [(产品名称, 产品型号, 数量)]，优先合同产品，其次现有计划。"""
        rows = list(models.Contract_Product.objects.filter(
            contract=contract,
        ).select_related('category', 'product').order_by('id'))
        if rows:
            return [
                (row.category, row.product, row.quantity or 0) for row in rows
            ]

        plans = list(models.Plan.objects.filter(
            contract=contract, is_delete=False,
        ).select_related('productcategory', 'product').order_by('id'))
        quantities = defaultdict(int)
        objects = {}
        for plan in plans:
            if not plan.productcategory_id or not plan.product_id:
                continue
            key = (plan.productcategory_id, plan.product_id)
            objects[key] = (plan.productcategory, plan.product)
            quantities[key] += plan.quantity or 0
        return [
            (objects[key][0], objects[key][1], quantity)
            for key, quantity in quantities.items()
        ]

    def _delivered_map(self, contract):
        deliveries = models.ProductDelivery.objects.filter(
            contract__contract_id=contract.id, is_delete=False,
        ).select_related('contract', 'contract__productcategory', 'contract__product')
        delivered = defaultdict(int)
        for delivery in deliveries:
            plan = delivery.contract
            category = delivery.productcategory or (
                plan.productcategory.name if plan and plan.productcategory else '')
            product = delivery.product or (
                plan.product.model if plan and plan.product else '')
            delivered[(category.strip(), product.strip())] += delivery.quantity or 0
        return delivered

    def _create_hidden_plan(self, contract, category, product, quantity,
                            delivery_man, delivery_date):
        # 发货单必须挂一个 Plan；用软删除的占位计划，避免污染生产计划列表。
        return models.Plan.objects.create(
            contract=contract,
            productcategory=category,
            product=product,
            quantity=quantity,
            production_man=delivery_man,
            effective_date=contract.date,
            delivery_date=delivery_date,
            configuration='历史发货回填（占位计划，不参与生产计划）',
            completed_status=models.Plan.STATUS_COMPLETED,
            completed=True,
            is_delete=True,
        )

    def _backfill_contract(self, contract, options, fallback_man,
                           apply_changes):
        delivery_man = (
            self._resolve_delivery_man(options.get('delivery_man'))
            or contract.customer.saler
            or fallback_man
        )
        if delivery_man is None:
            return {'error': '找不到发货人'}

        delivery_date, invoice = self._delivery_date(
            contract, options['invoice_date_mode'])
        product_rows = self._product_rows(contract)
        if not product_rows:
            return {
                'error': '没有合同产品和生产计划，无法补发货',
                'delivery_date': delivery_date,
            }

        delivered = self._delivered_map(contract)
        created = []
        total_quantity = 0
        for category, product, quantity in product_rows:
            if not category or not product or not quantity or quantity <= 0:
                continue
            key = (category.name.strip(), product.model.strip())
            remaining = max(quantity - delivered.get(key, 0), 0)
            if remaining <= 0:
                continue

            if apply_changes:
                plan = self._create_hidden_plan(
                    contract, category, product, remaining, delivery_man,
                    delivery_date)
                customer = contract.customer
                models.ProductDelivery.objects.create(
                    customer=customer,
                    date=delivery_date,
                    contract=plan,
                    productcategory=key[0][:32],
                    product=key[1][:32],
                    quantity=remaining,
                    delivery_man=delivery_man,
                    receiver=customer.primary_contact_name,
                    receiver_phone=customer.primary_contact_phone,
                    receiver_address=customer.address or '',
                )
            delivered[key] += remaining
            total_quantity += remaining
            created.append({
                'category': key[0],
                'product': key[1],
                'quantity': remaining,
            })

        return {
            'created': created,
            'quantity': total_quantity,
            'delivery_date': delivery_date,
            'invoice': invoice,
        }

    def handle(self, *args, **options):
        excluded = {
            value.strip() for value in options['exclude'] if value.strip()
        }
        if not excluded:
            raise CommandError('必须用 --exclude 指定仍需发货的合同号')

        found = set(models.Contract.objects.filter(
            contract_number__in=excluded,
        ).values_list('contract_number', flat=True))
        missing = sorted(excluded - found)
        if missing:
            self.stdout.write(self.style.WARNING(
                '未找到以下排除合同号：{}'.format('、'.join(missing))))

        contracts = list(self._contracts(excluded))
        fallback_man = self._fallback_delivery_man()
        self.stdout.write(
            '合同总数 {} 张，排除 {} 个合同号；本次处理 {} 张。'.format(
                len(contracts) + len(found), len(excluded), len(contracts)))
        if not options['apply']:
            self.stdout.write(self.style.WARNING(
                '当前为预演模式，不写入数据库；确认后加 --apply 执行。'))

        limit = options['limit']
        apply_changes = options['apply']
        results = []
        context = transaction.atomic() if apply_changes else nullcontext()
        with context:
            for index, contract in enumerate(contracts):
                result = self._backfill_contract(
                    contract, options, fallback_man, apply_changes)
                results.append((contract, result))
                if limit > 0 and index >= limit:
                    continue
                if result.get('error'):
                    self.stdout.write('  {} / {}：{}'.format(
                        contract.contract_number,
                        contract.customer.company_name or '',
                        result['error']))
                    continue
                detail = '，'.join(
                    '{} {}×{}'.format(
                        row['category'], row['product'], row['quantity'])
                    for row in result['created']
                ) or '已有发货记录，无需补数量'
                invoice_note = '发票' if result.get('invoice') else '合同日期'
                self.stdout.write('  {} / {}：{}，发货日期 {}（{}）'.format(
                    contract.contract_number,
                    contract.customer.company_name or '',
                    detail,
                    result['delivery_date'],
                    invoice_note,
                ))
            if apply_changes:
                models.Contract.objects.filter(
                    pk__in=[contract.pk for contract, _ in results],
                ).update(shipping_completed=True)

        if limit > 0 and len(results) > limit:
            self.stdout.write('  ... 另有 {} 张合同未显示'.format(
                len(results) - limit))

        errors = [row for row in results if row[1].get('error')]
        if errors:
            self.stdout.write(self.style.WARNING(
                '有 {} 张合同无法补发货记录，但仍会标记发货完结；请复核。'.format(
                    len(errors))))

        if not apply_changes:
            return

        created_deliveries = sum(
            len(result.get('created', [])) for _, result in results)
        self.stdout.write(self.style.SUCCESS(
            '已补 {} 条发货记录，并标记 {} 张合同发货完结。'.format(
                created_deliveries, len(results))))
