import datetime

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from cono import models


class ProductStatsTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='产品统计测试部')
        self.user = models.User.objects.create(
            username='product_stats_admin', password='x', role='admin',
            id_number='110101199001014444', phone='13800004444',
            address='测试地址', department=department, create_date='2026-01-01')
        warehouse = models.Warehouse.objects.create(
            name='产品统计仓库', address='测试地址')
        first = models.ProductCategory.objects.create(name='产品统计分类A')
        second = models.ProductCategory.objects.create(name='产品统计分类B')
        for index in range(20):
            models.Product.objects.create(
                productcategory=first if index < 12 else second,
                model='PRODUCT-STATS-{:02d}'.format(index),
                warehouse=warehouse)
        self.client.force_authenticate(self.user)

    def test_product_stats_aggregates_by_category(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/product/stats/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['total'], 20)
        self.assertEqual(response.json()['by_category']['产品统计分类A'], 12)
        self.assertEqual(response.json()['by_category']['产品统计分类B'], 8)
        self.assertLessEqual(
            len(queries), 2,
            [query['sql'] for query in queries])
