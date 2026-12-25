import datetime

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from cono import models


class TaskStatsTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='任务统计测试部')
        self.first = models.User.objects.create(
            username='task_stats_first', password='x', role='worker',
            id_number='110101199001013331', phone='13800003331',
            address='测试地址', department=department, create_date='2026-01-01')
        self.second = models.User.objects.create(
            username='task_stats_second', password='x', role='worker',
            id_number='110101199001013332', phone='13800003332',
            address='测试地址', department=department, create_date='2026-01-01')
        self.admin = models.User.objects.create(
            username='task_stats_admin', password='x', role='admin',
            id_number='110101199001013333', phone='13800003333',
            address='测试地址', department=department, create_date='2026-01-01')
        customer = models.Customer.objects.create(
            company_name='任务统计客户', phone='13800003333', address='测试地址')
        warehouse = models.Warehouse.objects.create(
            name='任务统计仓库', address='测试地址')
        category = models.ProductCategory.objects.create(name='感应加热电源')
        product = models.Product.objects.create(
            productcategory=category, model='TASK-STATS', warehouse=warehouse)
        contract = models.Contract.objects.create(
            order_number=1, date=datetime.date.today(), customer=customer,
            contract_number='TASK-STATS-1', quantity=20, total_price=1000)
        plan = models.Plan.objects.create(
            contract=contract, productcategory=category, product=product,
            quantity=20, production_man=self.first,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        for index in range(20):
            models.ProductionTask.objects.create(
                contract=plan, date=datetime.date.today(),
                productcategory=category.name, product=product.model,
                quantity=1,
                production_man=self.first if index < 12 else self.second)
        other_category = models.ProductCategory.objects.create(name='非电源配件')
        other_product = models.Product.objects.create(
            productcategory=other_category, model='TASK-OTHER',
            warehouse=warehouse)
        other_contract = models.Contract.objects.create(
            order_number=2, date=datetime.date.today(), customer=customer,
            contract_number='TASK-STATS-2', quantity=5, total_price=1000)
        other_plan = models.Plan.objects.create(
            contract=other_contract, productcategory=other_category,
            product=other_product, quantity=5, production_man=self.second,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        models.ProductionTask.objects.create(
            contract=other_plan, date=datetime.date.today(),
            productcategory=other_category.name, product=other_product.model,
            quantity=5, production_man=self.second)
        self.client.force_authenticate(self.admin)

    def test_task_stats_aggregates_by_model(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/task/stats/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['task_count'], 20)
        self.assertEqual(data['total_qty'], 20)
        self.assertEqual(data['top_models'][0]['name'], 'TASK-STATS')
        self.assertEqual(data['top_models'][0]['value'], 20)
        self.assertNotIn(
            'TASK-OTHER', [item['name'] for item in data['top_models']])
        self.assertEqual(len(data['monthly_values']), 12)
        self.assertEqual(
            data['monthly_values'][datetime.date.today().month - 1], 20)
        self.assertLessEqual(
            len(queries), 3,
            [query['sql'] for query in queries])
