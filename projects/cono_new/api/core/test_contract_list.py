import datetime
from decimal import Decimal

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from cono import models


class ContractListTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='合同列表测试部')
        self.user = models.User.objects.create(
            username='contract_list_admin', password='x', role='admin',
            id_number='110101199001016666', phone='13800006666',
            address='测试地址', department=department, create_date='2026-01-01')
        self.customer = models.Customer.objects.create(
            company_name='合同列表客户', phone='13800006666', address='测试地址')
        warehouse = models.Warehouse.objects.create(
            name='合同列表仓库', address='测试地址')
        category = models.ProductCategory.objects.create(name='合同列表产品')
        product = models.Product.objects.create(
            productcategory=category, model='CONTRACT-LIST', warehouse=warehouse)
        for index in range(10):
            contract = models.Contract.objects.create(
                order_number=index + 1, date=datetime.date.today(),
                customer=self.customer,
                contract_number='CONTRACT-LIST-{:02d}'.format(index),
                quantity=1, total_price=Decimal('1000.00'))
            models.Contract_Product.objects.create(
                contract=contract, category=category,
                product=product, contract_type='sale', quantity=1,
                price=Decimal('1000.00'), total_price=Decimal('1000.00'))
            for _ in range(3):
                models.Collection.objects.create(
                    contract=contract,
                    date=datetime.date.today(), amount=Decimal('100.00'))
            for _ in range(2):
                models.Invoice.objects.create(
                    contract=contract,
                    date=datetime.date.today(),
                    invoice_number='INV-{}-{}'.format(index, _),
                    amount=Decimal('150.00'), invoice_man=self.user)
        self.client.force_authenticate(self.user)

    def test_contract_list_uses_annotated_totals(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/contract/')
        self.assertEqual(response.status_code, 200, response.content)
        rows = {row['contract_number']: row for row in response.json()['results']}
        row = rows['CONTRACT-LIST-00']
        self.assertEqual(row['total_collection'], 300.0)
        self.assertEqual(row['total_invoice'], 300.0)
        self.assertEqual(row['payment_ratio'], 30)
        self.assertEqual(row['invoice_ratio'], 30)
        self.assertEqual(row['outstanding_balance'], 700.0)
        self.assertEqual(row['products'][0]['unit'], 'Pic')
        self.assertLessEqual(
            len(queries), 10,
            [query['sql'] for query in queries])

    def test_contract_product_filter_uses_contract_customer(self):
        response = self.client.get(
            '/api/contract-product/',
            {'page': 1, 'page_size': 50, 'customer': self.customer.id})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(len(rows), 10)
        self.assertTrue(all(row['customer'] == self.customer.id for row in rows))
        self.assertTrue(all(row['customer_name'] == '合同列表客户' for row in rows))
        self.assertTrue(all(row['unit'] == 'Pic' for row in rows))

    def test_contract_stats_aggregate_once(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/contract/stats/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['count'], 10)
        self.assertEqual(response.json()['total_amount'], 10000.0)
        self.assertEqual(response.json()['pending_count'], 10)
        self.assertEqual(response.json()['done_count'], 0)
        self.assertLessEqual(
            len(queries), 4,
            [query['sql'] for query in queries])

    def test_contract_status_filter_uses_annotations(self):
        response = self.client.get(
            '/api/contract/', {'status': 'invoiced_debt'})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.json()['results']), 10)
        response = self.client.get('/api/contract/', {'status': 'uninvoiced'})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.json()['results']), 0)
