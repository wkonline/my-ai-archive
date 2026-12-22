import datetime
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from cono import models


class BackfillInvoicedDeliveriesTests(TestCase):
    def setUp(self):
        department = models.Department.objects.create(title='历史发货回填测试部')
        self.user = models.User.objects.create(
            username='backfill_tester', password='x', role='admin',
            id_number='110101199001017779', phone='13800007779',
            address='测试地址', department=department,
            create_date=datetime.date(2026, 1, 1))
        self.customer = models.Customer.objects.create(
            company_name='历史发货回填客户', address='客户地址',
            contact_person='张三', phone='13900000000', saler=self.user)
        warehouse = models.Warehouse.objects.create(
            name='历史发货回填仓库', address='仓库地址')
        self.category = models.ProductCategory.objects.create(name='历史发货回填产品')
        self.product_1 = models.Product.objects.create(
            productcategory=self.category, model='BACKFILL-MODEL-1',
            warehouse=warehouse)
        self.product_2 = models.Product.objects.create(
            productcategory=self.category, model='BACKFILL-MODEL-2',
            warehouse=warehouse)
        self.contract = self._contract('BACKFILL-CONTRACT-1', Decimal('100'))
        models.Invoice.objects.create(
            date=datetime.date(2026, 1, 2), customer=self.customer,
            contract=self.contract, invoice_number='BACKFILL-INVOICE-1',
            amount=Decimal('100'), invoice_man=self.user)
        models.Contract_Product.objects.create(
            contract=self.contract, customer=self.customer,
            category=self.category, product=self.product_1,
            quantity=2, price=Decimal('50'), total_price=Decimal('100'))
        models.Contract_Product.objects.create(
            contract=self.contract, customer=self.customer,
            category=self.category, product=self.product_2,
            quantity=3, price=Decimal('50'), total_price=Decimal('150'))

    def _contract(self, number, total_price):
        return models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer,
            contract_number=number, total_price=total_price)

    def _run(self, *args):
        output = StringIO()
        call_command('backfill_invoiced_deliveries', *args, stdout=output)
        return output.getvalue()

    def test_backfill_creates_deliveries_from_contract_products(self):
        self._run('--apply', '--delivery-man', self.user.username)

        deliveries = models.ProductDelivery.objects.filter(
            customer=self.customer).order_by('contract__product__model')
        self.assertEqual(deliveries.count(), 2)
        self.assertEqual(
            [(d.contract.product.model, d.quantity, d.date) for d in deliveries],
            [('BACKFILL-MODEL-1', 2, self.contract.date),
             ('BACKFILL-MODEL-2', 3, self.contract.date)])
        self.assertEqual(models.Plan.objects.filter(
            contract=self.contract).count(), 2)
        self.assertTrue(all(
            plan.completed_status == models.Plan.STATUS_COMPLETED
            for plan in models.Plan.objects.filter(contract=self.contract)))

        self._run('--apply', '--delivery-man', self.user.username)
        self.assertEqual(models.ProductDelivery.objects.filter(
            customer=self.customer).count(), 2)

    def test_preview_does_not_write(self):
        self._run('--delivery-man', self.user.username)
        self.assertFalse(models.ProductDelivery.objects.filter(
            customer=self.customer).exists())
        self.assertFalse(models.Plan.objects.filter(
            contract=self.contract).exists())

    def test_contract_without_full_invoice_is_ignored(self):
        contract = self._contract('BACKFILL-CONTRACT-2', Decimal('100'))
        models.Invoice.objects.create(
            date=datetime.date(2026, 1, 2), customer=self.customer,
            contract=contract, invoice_number='BACKFILL-INVOICE-2',
            amount=Decimal('50'), invoice_man=self.user)
        models.Contract_Product.objects.create(
            contract=contract, customer=self.customer,
            category=self.category, product=self.product_1,
            quantity=2, price=Decimal('50'), total_price=Decimal('100'))

        self._run('--apply', '--delivery-man', self.user.username)
        self.assertFalse(models.ProductDelivery.objects.filter(
            contract__contract=contract).exists())

    def test_partial_delivery_is_filled_to_contract_quantity(self):
        plan = models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product_1, quantity=2, production_man=self.user,
            effective_date=self.contract.date,
            delivery_date=self.contract.date)
        models.ProductDelivery.objects.create(
            customer=self.customer, date=datetime.date(2026, 1, 3),
            contract=plan, productcategory=self.category.name,
            product=self.product_1.model, quantity=1, delivery_man=self.user,
            receiver='张三', receiver_phone='13900000000',
            receiver_address='收货地址')

        self._run('--apply', '--delivery-man', self.user.username)
        self.assertEqual(sum(models.ProductDelivery.objects.filter(
            contract=plan).values_list('quantity', flat=True)), 2)
        self.assertEqual(models.ProductDelivery.objects.filter(
            contract=plan).count(), 2)
