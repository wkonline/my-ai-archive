import datetime

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from cono import models


class CustomerStatsTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='客户统计测试部')
        self.saler = models.User.objects.create(
            username='customer_stats_saler', password='x', role='saler',
            id_number='110101199001015555', phone='13800005555',
            address='测试地址', department=department, create_date='2026-01-01')
        self.admin = models.User.objects.create(
            username='customer_stats_admin', password='x', role='admin',
            id_number='110101199001015556', phone='13800005556',
            address='测试地址', department=department, create_date='2026-01-01')
        for index in range(20):
            customer = models.Customer.objects.create(
                company_name='客户统计{}'.format(index), saler=self.saler)
            models.CustomerContact.objects.create(
                customer=customer, name='联系人{}'.format(index),
                phone='1390000{:04d}'.format(index))
        self.client.force_authenticate(self.admin)

    def test_customer_stats_aggregates_by_saler(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/customer/stats/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['total'], 20)
        self.assertEqual(response.json()['by_saler']['customer_stats_saler'], 20)
        self.assertLessEqual(
            len(queries), 3,
            [query['sql'] for query in queries])
