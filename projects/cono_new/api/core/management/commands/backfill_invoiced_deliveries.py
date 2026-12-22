"""为已开 100% 发票的历史合同补发货记录。

默认只预演，不写库。确认无误后加 --apply。

    python manage.py backfill_invoiced_deliveries
    python manage.py backfill_invoiced_deliveries --apply

发货日期使用合同日期；合同产品没有生产计划时会自动补建计划，
已有部分发货的合同只补剩余数量，可重复执行。
"""
from collections import defaultdict
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import DecimalField, F, Q, Sum, Value
from django.db.models.functions import Coalesce

from api.core import models
from cono.tools.plan_status import refresh_plan_status


class Command(BaseCommand):
    help = '为已开 100% 发票的合同批量补发货记录（默认只预演）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply', action='store_true',
            help='实际写库。不加此参数时只预演，不修改数据。')
        parser.add_argument(
            '--contract', help='只处理指定合同 ID 或合同号。')
        parser.add_argument(
            '--delivery-man',
            help='指定发货人用户名或 ID；默认使用客户业务员，找不到时用管理员。')
        parser.add_argument(
            '--limit', type=int, default=50,
            help='预演时最多打印多少张合同明细，默认 50。')

    def _resolve_delivery_man(self, value):
        if value:
            lookup = Q(username=value)
            if str(value).isdigit():
                lookup |= Q(pk=int(value))
            return models.User.objects.filter(lookup).first()
        return None

    def _fallback_delivery_man(self):
        return (models.User.objects.filter(role='admin').order_by('id').first()
                or models.User.objects.order_by('id').first())

    def _contracts(self, options):
        invoice_total = Coalesce(
            Sum('invoice__amount', filter=Q(invoice__is_delete=False)),
            Value(Decimal('0')),
            output_field=DecimalField(max_digits=12, decimal_places=2),
        )
        qs = models.Contract.objects.filter(
            is_delete=False, total_price__gt=0,
        ).annotate(
            invoiced_total=invoice_total,
        ).filter(
            invoiced_total__gte=F('total_price'),
        ).select_related('customer', 'customer__saler').order_by('date', 'id')

        value = (options.get('contract') or '').strip()
        if value:
            lookup = Q(contract_number=value)
            if value.isdigit():
                lookup |= Q(pk=int(value))
            qs = qs.filter(lookup)
        return qs

    def _add_delivery(self, contract, plan, category, product_model, quantity,
                      delivery_man, delivered_map, touched):
        customer = contract.customer
        models.ProductDelivery.objects.create(
            customer=customer,
            date=contract.date,
            contract=plan,
            productcategory=category,
            product=product_model,
            quantity=quantity,
            delivery_man=delivery_man,
            receiver=customer.primary_contact_name,
            receiver_phone=customer.primary_contact_phone,
            receiver_address=customer.address or '',
        )
        delivered_map[plan.id] = delivered_map.get(plan.id, 0) + quantity
        touched.add(plan)

    def _backfill_contract(self, contract, override_man, fallback_man):
        delivery_man = override_man or contract.customer.saler or fallback_man
        if delivery_man is None:
            return {'error': '找不到发货人'}

        products = list(models.Contract_Product.objects.filter(
            contract=contract,
        ).select_related('category', 'product').order_by('id'))
        plans = list(models.Plan.objects.filter(
            contract=contract, is_delete=False,
        ).select_related('productcategory', 'product').order_by('id'))
        delivered_map = dict(models.ProductDelivery.objects.filter(
            contract__in=plans, is_delete=False,
        ).values_list('contract_id').annotate(total=Sum('quantity')))

        plans_by_product = defaultdict(list)
        for plan in plans:
            plans_by_product[(plan.productcategory_id, plan.product_id)].append(plan)

        touched = set()
        created_plans = 0
        created_deliveries = 0
        total_quantity = 0

        def add(plan, quantity, category, product_model):
            nonlocal created_deliveries, total_quantity
            self._add_delivery(
                contract, plan, category, product_model, quantity,
                delivery_man, delivered_map, touched)
            created_deliveries += 1
            total_quantity += quantity

        if products:
            for product in products:
                matched = plans_by_product.get(
                    (product.category_id, product.product_id), [])
                delivered = sum(delivered_map.get(plan.id, 0) for plan in matched)
                remaining = max((product.quantity or 0) - delivered, 0)
                if remaining <= 0:
                    continue
                category = product.category.name if product.category else ''
                model = product.product.model if product.product else ''

                for plan in matched:
                    capacity = max(
                        (plan.quantity or 0) - delivered_map.get(plan.id, 0), 0)
                    quantity = min(capacity, remaining)
                    if quantity <= 0:
                        continue
                    add(plan, quantity, category, model)
                    remaining -= quantity
                    if remaining <= 0:
                        break

                if remaining > 0:
                    plan = models.Plan.objects.create(
                        contract=contract,
                        productcategory=product.category,
                        product=product.product,
                        quantity=remaining,
                        production_man=delivery_man,
                        effective_date=contract.date,
                        delivery_date=contract.date,
                        configuration=product.description or '',
                    )
                    add(plan, remaining, category, model)
                    created_plans += 1
        else:
            for plan in plans:
                remaining = max(
                    (plan.quantity or 0) - delivered_map.get(plan.id, 0), 0)
                if remaining <= 0:
                    continue
                add(
                    plan, remaining,
                    plan.productcategory.name if plan.productcategory else '',
                    plan.product.model if plan.product else '')

        for plan in touched:
            refresh_plan_status(plan)

        return {
            'created_deliveries': created_deliveries,
            'created_plans': created_plans,
            'quantity': total_quantity,
        }

    def handle(self, *args, **options):
        apply_changes = options['apply']
        limit = options['limit']
        requested_man = options.get('delivery_man')
        override_man = self._resolve_delivery_man(requested_man)
        fallback_man = self._fallback_delivery_man()
        if requested_man and override_man is None:
            self.stderr.write(self.style.ERROR(
                '找不到发货人：{}'.format(requested_man)))
            return
        if override_man is None and fallback_man is None:
            self.stderr.write(self.style.ERROR(
                '找不到可用发货人，请用 --delivery-man 指定用户名或 ID。'))
            return

        contracts = list(self._contracts(options))
        if not contracts:
            self.stdout.write(self.style.SUCCESS('没有找到已开 100% 发票的合同。'))
            return

        self.stdout.write('找到 {} 张已开 100% 发票的合同。'.format(len(contracts)))
        if not apply_changes:
            self.stdout.write(self.style.WARNING(
                '当前为预演模式，不写入数据库；确认后加 --apply 执行。'))

        totals = {
            'contracts': 0,
            'created_deliveries': 0,
            'created_plans': 0,
            'quantity': 0,
            'skipped': 0,
            'errors': 0,
        }
        details = []
        for contract in contracts:
            try:
                with transaction.atomic():
                    result = self._backfill_contract(
                        contract, override_man, fallback_man)
                    if not apply_changes:
                        transaction.set_rollback(True)
            except Exception as exc:
                totals['errors'] += 1
                self.stderr.write(self.style.ERROR(
                    '合同 {} 处理失败：{}'.format(contract.contract_number, exc)))
                continue

            if result.get('error'):
                totals['skipped'] += 1
                self.stderr.write(self.style.WARNING(
                    '合同 {} 跳过：{}'.format(contract.contract_number, result['error'])))
                continue
            if not result['created_deliveries']:
                totals['skipped'] += 1
                continue

            totals['contracts'] += 1
            totals['created_deliveries'] += result['created_deliveries']
            totals['created_plans'] += result['created_plans']
            totals['quantity'] += result['quantity']
            details.append((contract, result))

        for contract, result in details[:limit]:
            self.stdout.write(
                '  {number} / {customer}: 新增发货 {deliveries} 条，'
                '数量 {quantity}，补建计划 {plans} 条'.format(
                    number=contract.contract_number,
                    customer=contract.customer.company_name,
                    deliveries=result['created_deliveries'],
                    quantity=result['quantity'],
                    plans=result['created_plans'],
                ))
        if len(details) > limit:
            self.stdout.write('  ... 另有 {} 张合同未显示（--limit 可调整）'.format(
                len(details) - limit))

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(
            '{}：处理合同 {} 张，新增发货 {} 条，数量 {}，补建计划 {} 条，跳过 {} 张，失败 {} 张。'.format(
                '完成' if apply_changes else '预演',
                totals['contracts'], totals['created_deliveries'],
                totals['quantity'], totals['created_plans'],
                totals['skipped'], totals['errors'],
            )))
