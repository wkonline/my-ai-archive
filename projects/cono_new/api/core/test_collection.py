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
            'customer': self.customer.id,
            'contract': self.contract.id,
            'date': '2026-12-14',
            'amount': '100.00',
            'collection_method': 1,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.data)
        collection = models.Collection.objects.get(contract=self.contract)
        self.assertEqual(collection.customer_id, self.customer.id)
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
        self.assertEqual(invoice.customer_id, self.customer.id)
        self.assertEqual(invoice.invoice_man_id, self.user.id)
        self.assertEqual(response.data['contract_uninvoiced_amount'], 900.0)
