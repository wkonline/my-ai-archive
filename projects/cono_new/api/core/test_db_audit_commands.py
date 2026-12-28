import datetime
import json
from decimal import Decimal
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.test import TestCase

from cono import models


class DbAuditCommandTests(TestCase):
    def setUp(self):
        department = models.Department.objects.create(title='审计测试部')
        self.user = models.User.objects.create(
            username='audit_user', password='x', role='admin',
            id_number='110101199001019999', phone='13800009999',
            address='测试地址', department=department, create_date='2026-01-01')
        warehouse = models.Warehouse.objects.create(name='审计仓', address='测试地址')
        self.customer = models.Customer.objects.create(
            company_name='审计客户A', phone='13800000001', address='测试地址')
        self.other_customer = models.Customer.objects.create(
            company_name='审计客户B', phone='13800000002', address='测试地址')
        category = models.ProductCategory.objects.create(name='审计产品')
        product = models.Product.objects.create(
            productcategory=category, model='AUDIT-1', warehouse=warehouse)
        self.contract = models.Contract.objects.create(
            order_number=1, date=datetime.date.today(), customer=self.customer,
            contract_number='AUDIT-001', quantity=1, total_price=100)
        models.Contract_Product.objects.create(
            contract=self.contract, customer=self.other_customer, category=category,
            product=product, quantity=2, price=10, total_price=20)
        self.plan = models.Plan.objects.create(
            contract=self.contract, productcategory=category, product=product,
            quantity=2, production_man=self.user,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today(),
            completed=True, completed_status=models.Plan.STATUS_PENDING)

    def test_audit_reports_redundant_field_drift(self):
        output = StringIO()
        call_command('db_redundancy_audit', '--json', stdout=output)
        rows = {row['key']: row for row in json.loads(output.getvalue())}

        self.assertEqual(rows['contract_product_customer']['count'], 1)
        self.assertEqual(rows['contract_quantity']['count'], 1)
        self.assertEqual(rows['contract_total_price']['count'], 1)
        self.assertEqual(rows['contract_product_total_price']['count'], 0)
        self.assertEqual(rows['plan_completed']['count'], 1)

    def test_repair_is_dry_run_by_default_and_can_apply(self):
        cp = models.Contract_Product.objects.get(contract=self.contract)
        cp.total_price = 99
        cp.save(update_fields=['total_price'])

        call_command(
            'db_repair_redundant_fields', '--only', 'customers,line_amounts',
            stdout=StringIO())
        cp.refresh_from_db()
        self.contract.refresh_from_db()
        self.assertEqual(cp.customer_id, self.other_customer.id)
        self.assertEqual(cp.total_price, Decimal('99.00'))
        self.assertEqual(self.contract.quantity, 1)

        call_command(
            'db_repair_redundant_fields', '--apply', '--only',
            'customers,line_amounts', stdout=StringIO())
        cp.refresh_from_db()
        self.assertEqual(cp.customer_id, self.customer.id)
        self.assertEqual(cp.total_price, Decimal('20.00'))

        call_command(
            'db_repair_redundant_fields', '--apply', '--only', 'contract_totals',
            stdout=StringIO())
        self.contract.refresh_from_db()
        self.assertEqual(self.contract.quantity, 2)
        self.assertEqual(self.contract.total_price, Decimal('20.00'))

    def test_return_status_repair_skips_legacy_without_flag(self):
        warehouse = models.Warehouse.objects.first()
        category = models.ProductCategory.objects.create(name='返件测试产品')
        product = models.Product.objects.create(
            productcategory=category, model='AUDIT-R1', warehouse=warehouse)
        stale = models.Service.objects.create(
            customer=self.customer, productcategory=category, product=product,
            service_number='AUDIT-S1', warranty_end=2, return_status=2,
            date=datetime.date.today(), repairman=self.user)
        models.ReturnProduct.objects.create(
            customer=self.customer, service=stale, date=datetime.date.today(),
            user=self.user, is_delete=True)
        legacy = models.Service.objects.create(
            customer=self.customer, productcategory=category, product=product,
            service_number='AUDIT-S2', warranty_end=2, return_status=2,
            date=datetime.date.today(), repairman=self.user)

        output = StringIO()
        call_command('db_redundancy_audit', '--json', stdout=output)
        rows = {row['key']: row for row in json.loads(output.getvalue())}
        self.assertEqual(rows['service_return_status_missing']['count'], 1)
        self.assertEqual(rows['service_return_status_legacy']['count'], 1)
        self.assertTrue(rows['service_return_status_legacy']['legacy'])

        call_command(
            'db_repair_redundant_fields', '--only', 'return_status',
            stdout=StringIO())
        stale.refresh_from_db()
        self.assertEqual(stale.return_status, 2)

        call_command(
            'db_repair_redundant_fields', '--apply', '--only', 'return_status',
            stdout=StringIO())
        stale.refresh_from_db()
        legacy.refresh_from_db()
        self.assertEqual(stale.return_status, 1)
        self.assertEqual(legacy.return_status, 2)

        call_command(
            'db_repair_redundant_fields', '--apply', '--only', 'return_status',
            '--include-legacy', stdout=StringIO())
        legacy.refresh_from_db()
        self.assertEqual(legacy.return_status, 1)

    def test_schema_doc_covers_business_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / 'schema.md'
            call_command('db_schema_doc', output=str(output), stdout=StringIO())
            content = output.read_text(encoding='utf-8')

        self.assertIn('### `contract`', content)
        self.assertIn('### `product_delivery`', content)
        self.assertIn('历史冗余列。应与 contract.customer_id 一致', content)
