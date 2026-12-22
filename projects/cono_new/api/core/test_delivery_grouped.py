import datetime

from rest_framework.test import APITestCase

from cono import models


class DeliveryGroupedApiTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='发货分组测试部')
        self.user = models.User.objects.create(
            username='delivery_group_tester', password='x', role='admin',
            id_number='110101199001017778', phone='13800007778',
            address='测试地址', department=department,
            create_date=datetime.date(2026, 1, 1))
        self.customer = models.Customer.objects.create(
            company_name='发货分组测试客户', address='客户地址')
        warehouse = models.Warehouse.objects.create(
            name='发货分组测试仓库', address='仓库地址')
        category = models.ProductCategory.objects.create(name='发货分组产品')
        product_1 = models.Product.objects.create(
            productcategory=category, model='GROUP-MODEL-1', warehouse=warehouse)
        product_2 = models.Product.objects.create(
            productcategory=category, model='GROUP-MODEL-2', warehouse=warehouse)
        self.contract = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer,
            contract_number='GROUP-CONTRACT-1', total_price=100)
        plan_1 = models.Plan.objects.create(
            contract=self.contract, productcategory=category, product=product_1,
            quantity=10, production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 1, 2))
        plan_2 = models.Plan.objects.create(
            contract=self.contract, productcategory=category, product=product_2,
            quantity=5, production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 1, 2))
        for plan, product, quantity in (
            (plan_1, product_1, 2), (plan_2, product_2, 3),
        ):
            models.ProductDelivery.objects.create(
                customer=self.customer, date=datetime.date(2026, 1, 3),
                contract=plan, productcategory=category.name,
                product=product.model, quantity=quantity,
                delivery_man=self.user, receiver='张三',
                receiver_phone='13900000000', receiver_address='收货地址')
        self.client.force_authenticate(self.user)

    def test_grouped_list_returns_products_under_one_delivery(self):
        response = self.client.get('/api/delivery/grouped/')
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row['contract_number'], 'GROUP-CONTRACT-1')
        self.assertEqual(row['customer_name'], '发货分组测试客户')
        self.assertEqual(row['total_quantity'], 5)
        self.assertEqual(row['item_count'], 2)
        self.assertEqual(
            [item['product'] for item in row['items']],
            ['GROUP-MODEL-1', 'GROUP-MODEL-2'])
        self.assertEqual(
            [item['quantity'] for item in row['items']], [2, 3])

    def test_flat_list_remains_available_for_contract_detail(self):
        response = self.client.get('/api/delivery/')
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(len(rows), 2)
        self.assertTrue(all('productcategory' in row for row in rows))
