import datetime
from decimal import Decimal

from rest_framework.test import APITestCase

from cono import models


class CollectionCreateTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='回款登记测试部')
        cls.user = models.User.objects.create(
            username='collection_tester', password='x', role='admin',
            id_number='110101199001011111', phone='13800001111',
            address='测试地址', department=department, create_date='2026-01-01')
        cls.customer = models.Customer.objects.create(
            company_name='回款测试客户', saler=cls.user)
        cls.contract = models.Contract.objects.create(
            order_number=1, date='2026-12-14', customer=cls.customer,
            contract_number='COLLECTION-TEST-1', quantity=1,
            total_price=Decimal('1000.00'))

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def test_create_collection_saves_and_returns_balance(self):
        response = self.client.post('/api/collection/', {
            'contract': self.contract.id,
            'date': '2026-12-14',
            'amount': '100.00',
            'collection_method': 1,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.data)
        collection = models.Collection.objects.get(contract=self.contract)
        self.assertEqual(collection.contract.customer_id, self.customer.id)
        self.assertEqual(response.data['customer'], self.customer.id)
        self.assertEqual(collection.amount, Decimal('100.00'))
        self.assertEqual(response.data['contract_balance'], 900.0)

    def test_create_invoice_saves_and_derives_customer(self):
        response = self.client.post('/api/invoice/', {
            'contract': self.contract.id,
            'date': '2026-12-14',
            'invoice_number': 'INVOICE-TEST-1',
            'amount': '100.00',
        }, format='json')

        self.assertEqual(response.status_code, 201, response.data)
        invoice = models.Invoice.objects.get(invoice_number='INVOICE-TEST-1')
        self.assertEqual(invoice.contract.customer_id, self.customer.id)
        self.assertEqual(response.data['customer'], self.customer.id)
        self.assertEqual(invoice.invoice_man_id, self.user.id)
        self.assertEqual(response.data['contract_uninvoiced_amount'], 900.0)


    def test_collection_list_filters_by_contract_customer(self):
        models.Collection.objects.create(
            contract=self.contract, date='2026-12-14',
            amount=Decimal('100.00'), collection_method=1)

        response = self.client.get('/api/collection/', {'keyword': '回款测试客户'})

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['count'], 1)
        row = response.data['results'][0]
        self.assertEqual(row['customer'], self.customer.id)
        self.assertEqual(row['customer_name'], '回款测试客户')

    def test_invoice_list_filters_by_contract_customer(self):
        models.Invoice.objects.create(
            contract=self.contract, date='2026-12-14',
            invoice_number='INVOICE-LIST-1', amount=Decimal('100.00'),
            invoice_man=self.user)

        response = self.client.get('/api/invoice/', {'keyword': '回款测试客户'})

        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['count'], 1)
        row = response.data['results'][0]
        self.assertEqual(row['customer'], self.customer.id)
        self.assertEqual(row['customer_name'], '回款测试客户')

    def test_stats_returns_current_quarter_method_breakdown(self):
        today = datetime.date.today()
        quarter_month = ((today.month - 1) // 3) * 3 + 1
        quarter_start = datetime.date(today.year, quarter_month, 1)
        previous_day = quarter_start - datetime.timedelta(days=1)

        for amount, method in (
                ('100.00', 1), ('200.00', 2), ('300.00', 4), ('400.00', 5)):
            models.Collection.objects.create(
                contract=self.contract, date=today,
                amount=Decimal(amount), collection_method=method)
        models.Collection.objects.create(
            contract=self.contract, date=previous_day,
            amount=Decimal('9999.00'), collection_method=1)

        response = self.client.get('/api/collection/stats/')

        self.assertEqual(response.status_code, 200, response.data)
        self.assertAlmostEqual(response.data['quarter_total_amount'], 1000.0)
        self.assertEqual(response.data['quarter_count'], 4)
        methods = {
            item['method']: item for item in response.data['quarter_methods']}
        self.assertEqual(set(methods), {1, 2, 4, 5})
        self.assertAlmostEqual(methods[1]['amount'], 100.0)
        self.assertAlmostEqual(methods[2]['amount'], 200.0)
        self.assertAlmostEqual(methods[4]['amount'], 300.0)
        self.assertAlmostEqual(methods[5]['amount'], 400.0)
        self.assertEqual([methods[code]['count'] for code in (1, 2, 4, 5)],
                         [1, 1, 1, 1])
