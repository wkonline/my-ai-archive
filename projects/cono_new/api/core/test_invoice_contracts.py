import datetime
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook
from rest_framework.test import APITestCase

from cono import models


class InvoicePendingContractsTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='发票下拉测试部')
        cls.user = models.User.objects.create(
            username='invoice_dropdown_tester', password='x', role='admin',
            id_number='110101199001019999', phone='13800009999',
            address='测试地址', department=department, create_date='2026-01-01')
        cls.customer = models.Customer.objects.create(
            company_name='发票下拉测试客户', saler=cls.user)
        cls.full_only_customer = models.Customer.objects.create(
            company_name='发票已开完客户', saler=cls.user)

        cls.partial = models.Contract.objects.create(
            order_number=1, date='2026-12-01', customer=cls.customer,
            contract_number='INV-PARTIAL', quantity=1,
            total_price=Decimal('1000.00'), attachment='contracts/partial.pdf')
        cls.full = models.Contract.objects.create(
            order_number=2, date='2026-12-02', customer=cls.customer,
            contract_number='INV-FULL', quantity=1,
            total_price=Decimal('500.00'))
        cls.stale = models.Contract.objects.create(
            order_number=3, date='2026-12-03', customer=cls.customer,
            contract_number='INV-STALE', quantity=1,
            total_price=Decimal('800.00'))
        cls.full_only = models.Contract.objects.create(
            order_number=4, date='2026-12-04', customer=cls.full_only_customer,
            contract_number='INV-FULL-ONLY', quantity=1,
            total_price=Decimal('300.00'))

        for contract, amount, number in (
            (cls.partial, '400.00', 'INV-001'),
            (cls.full, '500.00', 'INV-002'),
            (cls.stale, '200.00', 'INV-003'),
            (cls.full_only, '300.00', 'INV-004'),
        ):
            models.Invoice.objects.create(
                date='2026-12-10', contract=contract,
                invoice_number=number, amount=Decimal(amount), invoice_man=cls.user)

        # 模拟历史脏标记：仍有余额，但 invoice_completed 被错误置为 True。
        models.Contract.objects.filter(pk=cls.stale.pk).update(invoice_completed=True)
        models.Contract.objects.filter(pk=cls.full.pk).update(invoice_completed=True)
        models.Contract.objects.filter(pk=cls.full_only.pk).update(invoice_completed=True)

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def test_contracts_returns_all_contracts_with_remaining_balance(self):
        response = self.client.get(
            '/api/invoice/contracts/', {'customer_id': self.customer.id})
        self.assertEqual(response.status_code, 200, response.content)
        rows = {row['contract_number']: row for row in response.json()}

        self.assertEqual(set(rows), {'INV-PARTIAL', 'INV-STALE'})
        self.assertEqual(rows['INV-PARTIAL']['invoice_balance'], 600.0)
        self.assertEqual(rows['INV-PARTIAL']['invoiced_amount'], 400.0)
        self.assertEqual(rows['INV-PARTIAL']['attachment'], 'contracts/partial.pdf')
        self.assertEqual(rows['INV-STALE']['invoice_balance'], 600.0)


    def test_invoice_list_returns_contract_remaining_uninvoiced(self):
        response = self.client.get('/api/invoice/', {'page_size': 50})
        self.assertEqual(response.status_code, 200, response.content)
        rows = {
            row['invoice_number']: row
            for row in response.json()['results']
        }
        self.assertEqual(rows['INV-001']['contract_uninvoiced_amount'], 600.0)
        self.assertEqual(rows['INV-002']['contract_uninvoiced_amount'], 0.0)
        self.assertEqual(rows['INV-003']['contract_uninvoiced_amount'], 600.0)
        self.assertEqual(rows['INV-004']['contract_uninvoiced_amount'], 0.0)

    def test_invoice_export_respects_filters_and_columns(self):
        response = self.client.get('/api/invoice/export/', {'keyword': 'INV-001'})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn('attachment; filename="invoice_data_', response['Content-Disposition'])

        sheet = load_workbook(BytesIO(response.content)).active
        self.assertEqual(
            [cell.value for cell in sheet[1]],
            ['序号', '客户名称', '合同号码', '开票金额',
             '剩余未开发票', '开票日期', '发票号', '开票人'])
        self.assertEqual(sheet.max_row, 2)
        row = [cell.value for cell in sheet[2]]
        self.assertEqual(row[1], '发票下拉测试客户')
        self.assertEqual(row[2], 'INV-PARTIAL')
        self.assertEqual(float(row[3]), 400)
        self.assertEqual(float(row[4]), 600)
        self.assertEqual(row[6], 'INV-001')

    def test_customers_only_include_customers_with_remaining_invoice(self):
        response = self.client.get('/api/invoice/customers/')
        self.assertEqual(response.status_code, 200, response.content)
        names = {row['company_name'] for row in response.json()}
        self.assertIn(self.customer.company_name, names)
        self.assertNotIn(self.full_only_customer.company_name, names)

    def test_contracts_requires_customer_id(self):
        response = self.client.get('/api/invoice/contracts/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])


class ContractQueryTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='合同查询测试部')
        cls.user = models.User.objects.create(
            username='contract_query_tester', password='x', role='admin',
            id_number='110101199001018889', phone='13800008889',
            address='测试地址', department=department, create_date='2026-01-01')
        cls.customer = models.Customer.objects.create(
            company_name='合同查询客户', saler=cls.user)
        cls.year = datetime.date.today().year
        cls.invoice_date = datetime.date(cls.year, 12, 10)
        cls.collection_date = datetime.date(cls.year, 12, 11)
        cls.contracts = []
        for index in range(6):
            contract = models.Contract.objects.create(
                order_number=index + 1,
                date=datetime.date(cls.year, 12, index + 1),
                customer=cls.customer,
                contract_number='QUERY-{}'.format(index + 1),
                quantity=1, total_price=Decimal('1000.00'))
            models.Invoice.objects.create(
                date=cls.invoice_date, contract=contract,
                invoice_number='QUERY-INV-{}'.format(index + 1),
                amount=Decimal('100.00'), invoice_man=cls.user)
            models.Collection.objects.create(
                contract=contract,
                date=cls.collection_date, amount=Decimal('200.00'),
                collection_method=1)
            cls.contracts.append(contract)

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def test_contract_list_does_not_n_plus_one(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/contract/', {'page_size': 50})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertLessEqual(len(queries), 20)

    def test_contract_ar_does_not_query_last_invoice_per_row(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/contract/ar/')
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['invoiced_unpaid']
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(
            row['last_invoice_date'] == self.invoice_date.isoformat()
            for row in rows))
        self.assertLessEqual(len(queries), 15)

    def test_collection_list_does_not_n_plus_one(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/collection/', {'page_size': 50})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(row['contract_balance'] == 800.0 for row in rows))
        self.assertLessEqual(len(queries), 20)

    def test_invoice_list_does_not_n_plus_one(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/invoice/', {'page_size': 50})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(row['contract_balance'] == 800.0 for row in rows))
        self.assertTrue(all(row['contract_invoice_ratio'] == 10 for row in rows))
        self.assertLessEqual(len(queries), 20)

    def test_contract_charts_aggregate_monthly_once(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/contract/charts/')
        self.assertEqual(response.status_code, 200, response.content)
        monthly = response.json()['monthly']
        self.assertEqual(len(monthly), 12)
        self.assertEqual(monthly[11]['amount'], 6000.0)
        self.assertLessEqual(len(queries), 12)

    def test_collection_and_invoice_stats_aggregate_monthly_once(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as queries:
            collection = self.client.get('/api/collection/stats/')
            invoice = self.client.get('/api/invoice/stats/')
        self.assertEqual(collection.status_code, 200, collection.content)
        self.assertEqual(invoice.status_code, 200, invoice.content)
        self.assertEqual(collection.json()['monthly_amounts'][11], 1200.0)
        self.assertEqual(invoice.json()['monthly_amounts'][11], 600.0)
        self.assertLessEqual(len(queries), 20)
