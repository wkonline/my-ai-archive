import datetime

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from cono import models


class DeliveryStatsTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='发货统计测试部')
        self.user = models.User.objects.create(
            username='delivery_stats_admin', password='x', role='admin',
            id_number='110101199001018888', phone='13800008888',
            address='测试地址', department=department, create_date='2026-01-01')
        warehouse = models.Warehouse.objects.create(
            name='发货统计仓库', address='测试地址')
        customer = models.Customer.objects.create(
            company_name='发货统计客户', phone='13800008888', address='测试地址')
        category = models.ProductCategory.objects.create(name='感应加热电源')
        product = models.Product.objects.create(
            productcategory=category, model='DLV-500', warehouse=warehouse)
        contract = models.Contract.objects.create(
            order_number=1, date=datetime.date.today(), customer=customer,
            contract_number='DLV-STATS-1', quantity=1, total_price=1000)
        plan = models.Plan.objects.create(
            contract=contract, productcategory=category, product=product,
            quantity=3, production_man=self.user,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        models.ProductDelivery.objects.create(
            customer=customer, date=datetime.date.today(), contract=plan,
            productcategory=category.name, product=product.model,
            quantity=3, delivery_man=self.user)
        other_category = models.ProductCategory.objects.create(name='非电源配件')
        other_product = models.Product.objects.create(
            productcategory=other_category, model='DLV-OTHER',
            warehouse=warehouse)
        other_contract = models.Contract.objects.create(
            order_number=2, date=datetime.date.today(), customer=customer,
            contract_number='DLV-STATS-2', quantity=7, total_price=1000)
        other_plan = models.Plan.objects.create(
            contract=other_contract, productcategory=other_category,
            product=other_product, quantity=7, production_man=self.user,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        models.ProductDelivery.objects.create(
            customer=customer, date=datetime.date.today(), contract=other_plan,
            productcategory=other_category.name, product=other_product.model,
            quantity=7, delivery_man=self.user)
        self.client.force_authenticate(self.user)
        self.month_index = datetime.date.today().month - 1

    def test_delivery_stats_aggregate_monthly_once(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/delivery/stats/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(len(data['values']), 12)
        self.assertEqual(data['values'][self.month_index], 10)
        self.assertEqual(data['chart_total'], 10)
        self.assertEqual(data['total_qty'], 10)
        self.assertEqual(data['delivery_count'], 2)
        self.assertEqual(data['top_customers'][0]['name'], '发货统计客户')
        self.assertEqual(data['top_customers'][0]['value'], 10)
        self.assertEqual(data['product_categories'][0]['name'], '非电源配件')
        self.assertEqual(data['product_categories'][0]['value'], 7)
        self.assertEqual(len(data['product_categories']), 2)
        self.assertLessEqual(len(queries), 10)

    def test_delivery_stats_power_only_filters_all_totals(self):
        response = self.client.get('/api/delivery/stats/', {'power_only': 1})
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['values'][self.month_index], 3)
        self.assertEqual(data['chart_total'], 3)
        self.assertEqual(data['total_qty'], 3)
        self.assertEqual(data['delivery_count'], 1)
        self.assertEqual(data['top_customers'][0]['value'], 3)
        self.assertEqual(len(data['product_categories']), 1)
        self.assertEqual(data['product_categories'][0]['name'], '感应加热电源')
