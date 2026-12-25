import datetime
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from cono import models


class BackfillShippingDeliveriesTests(TestCase):
    def setUp(self):
        department = models.Department.objects.create(title='历史发货补录测试部')
        self.user = models.User.objects.create(
            username='shipping_delivery_tester', password='x', role='admin',
            id_number='110101199001016666', phone='13800006666',
            address='测试地址', department=department,
            create_date=datetime.date(2026, 1, 1))
        self.customer = models.Customer.objects.create(
            company_name='历史发货补录客户', address='客户地址',
            contact_person='张三', phone='13900000000', saler=self.user)
        self.warehouse = models.Warehouse.objects.create(
            name='历史发货补录仓库', address='仓库地址')
        self.category = models.ProductCategory.objects.create(name='感应加热电源')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='SHIP-BACKFILL-MODEL',
            warehouse=self.warehouse)

    def _contract(self, number, date, quantity=2):
        contract = models.Contract.objects.create(
            date=date, customer=self.customer, contract_number=number,
            total_price=Decimal('100'))
        models.Contract_Product.objects.create(
            contract=contract, customer=self.customer, category=self.category,
            product=self.product, quantity=quantity, price=Decimal('50'),
            total_price=Decimal('100'))
        return contract

    def _invoice(self, contract, date, number):
        return models.Invoice.objects.create(
            date=date, customer=self.customer, contract=contract,
            invoice_number=number, amount=Decimal('100'),
            invoice_man=self.user)

    def _run(self, *args):
        output = StringIO()
        call_command('backfill_shipping_deliveries', *args, stdout=output)
        return output.getvalue()

    def test_apply_uses_latest_invoice_date_and_hides_plans(self):
        contract = self._contract(
            'SHIP-INVOICE', datetime.date(2026, 1, 1))
        self._invoice(contract, datetime.date(2026, 3, 1), 'INV-1')
        self._invoice(contract, datetime.date(2026, 5, 1), 'INV-2')

        output = self._run(
            '--apply', '--exclude', 'SHIP-KEEP',
            '--delivery-man', self.user.username)

        contract.refresh_from_db()
        self.assertTrue(contract.shipping_completed)
        delivery = models.ProductDelivery.objects.get(
            contract__contract=contract)
        self.assertEqual(delivery.date, datetime.date(2026, 5, 1))
        self.assertEqual(delivery.quantity, 2)
        self.assertEqual(delivery.productcategory, '感应加热电源')
        self.assertTrue(delivery.contract.is_delete)
        self.assertFalse(models.Plan.objects.filter(
            contract=contract, is_delete=False).exists())
        self.assertEqual(models.Plan.objects.filter(
            contract=contract, is_delete=True).count(), 1)
        self.assertIn('已补 1 条发货记录', output)

    def test_without_invoice_uses_contract_date(self):
        contract = self._contract(
            'SHIP-NO-INVOICE', datetime.date(2026, 2, 2), quantity=3)

        self._run('--apply', '--exclude', 'SHIP-KEEP',
                  '--delivery-man', self.user.username)

        delivery = models.ProductDelivery.objects.get(
            contract__contract=contract)
        self.assertEqual(delivery.date, datetime.date(2026, 2, 2))
        self.assertEqual(delivery.quantity, 3)

    def test_excluded_contract_is_not_touched(self):
        kept = self._contract('SHIP-KEEP', datetime.date(2026, 1, 1))
        done = self._contract('SHIP-DONE', datetime.date(2026, 1, 1))

        self._run('--apply', '--exclude', 'SHIP-KEEP',
                  '--delivery-man', self.user.username)

        kept.refresh_from_db()
        done.refresh_from_db()
        self.assertFalse(kept.shipping_completed)
        self.assertTrue(done.shipping_completed)
        self.assertFalse(models.ProductDelivery.objects.filter(
            contract__contract=kept).exists())
        self.assertTrue(models.ProductDelivery.objects.filter(
            contract__contract=done).exists())

    def test_dry_run_writes_nothing(self):
        contract = self._contract('SHIP-DRY', datetime.date(2026, 1, 1))

        output = self._run('--exclude', 'SHIP-KEEP',
                           '--delivery-man', self.user.username)

        contract.refresh_from_db()
        self.assertFalse(contract.shipping_completed)
        self.assertFalse(models.ProductDelivery.objects.filter(
            contract__contract=contract).exists())
        self.assertFalse(models.Plan.objects.filter(
            contract=contract).exists())
        self.assertIn('预演模式', output)

    def test_partial_delivery_fills_remaining_without_touching_plan(self):
        contract = self._contract('SHIP-PARTIAL', datetime.date(2026, 1, 1))
        plan = models.Plan.objects.create(
            contract=contract, productcategory=self.category,
            product=self.product, quantity=2, production_man=self.user,
            effective_date=contract.date, delivery_date=contract.date,
            completed_status=models.Plan.STATUS_PRODUCING)
        models.ProductDelivery.objects.create(
            customer=self.customer, date=datetime.date(2026, 1, 3),
            contract=plan, productcategory=self.category.name,
            product=self.product.model, quantity=1, delivery_man=self.user)

        self._run('--apply', '--exclude', 'SHIP-KEEP',
                  '--delivery-man', self.user.username)

        plan.refresh_from_db()
        self.assertEqual(plan.completed_status, models.Plan.STATUS_PRODUCING)
        self.assertEqual(sum(models.ProductDelivery.objects.filter(
            contract__contract=contract).values_list('quantity', flat=True)), 2)
        self.assertEqual(models.Plan.objects.filter(
            contract=contract, is_delete=True).count(), 1)

    def test_earliest_invoice_mode(self):
        contract = self._contract('SHIP-EARLY', datetime.date(2026, 1, 1))
        self._invoice(contract, datetime.date(2026, 3, 1), 'INV-EARLY-1')
        self._invoice(contract, datetime.date(2026, 5, 1), 'INV-EARLY-2')

        self._run('--apply', '--exclude', 'SHIP-KEEP',
                  '--invoice-date-mode', 'earliest',
                  '--delivery-man', self.user.username)

        delivery = models.ProductDelivery.objects.get(
            contract__contract=contract)
        self.assertEqual(delivery.date, datetime.date(2026, 3, 1))

    def test_falls_back_to_existing_plans_without_contract_products(self):
        contract = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer,
            contract_number='SHIP-PLAN-ONLY', total_price=Decimal('100'))
        models.Plan.objects.create(
            contract=contract, productcategory=self.category,
            product=self.product, quantity=2, production_man=self.user,
            effective_date=contract.date, delivery_date=contract.date)

        self._run('--apply', '--exclude', 'SHIP-KEEP',
                  '--delivery-man', self.user.username)

        delivery = models.ProductDelivery.objects.get(
            contract__contract=contract)
        self.assertEqual(delivery.quantity, 2)
        self.assertFalse(models.ProductDelivery.objects.filter(
            contract__contract=contract,
            contract__is_delete=False).exists())
        self.assertEqual(models.Plan.objects.filter(
            contract=contract, is_delete=False).count(), 1)

    def test_contract_without_products_is_still_marked(self):
        contract = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer,
            contract_number='SHIP-NO-PRODUCT', total_price=Decimal('100'))

        output = self._run('--apply', '--exclude', 'SHIP-KEEP',
                           '--delivery-man', self.user.username)

        contract.refresh_from_db()
        self.assertTrue(contract.shipping_completed)
        self.assertFalse(models.ProductDelivery.objects.filter(
            contract__contract=contract).exists())
        self.assertIn('无法补发货', output)

    def test_apply_is_idempotent(self):
        contract = self._contract('SHIP-IDEMPOTENT', datetime.date(2026, 1, 1))

        self._run('--apply', '--exclude', 'SHIP-KEEP',
                  '--delivery-man', self.user.username)
        self._run('--apply', '--exclude', 'SHIP-KEEP',
                  '--delivery-man', self.user.username)

        self.assertEqual(models.ProductDelivery.objects.filter(
            contract__contract=contract).count(), 1)
        self.assertEqual(models.Plan.objects.filter(
            contract=contract, is_delete=True).count(), 1)
