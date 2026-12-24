import datetime

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from cono import models


class PlanExportTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='计划导出测试部')
        self.user = models.User.objects.create(
            username='plan_export_admin', password='x', role='admin',
            id_number='110101199001017777', phone='13800007777',
            address='测试地址', department=department, create_date='2026-01-01')
        warehouse = models.Warehouse.objects.create(
            name='计划导出仓库', address='测试地址')
        customer = models.Customer.objects.create(
            company_name='计划导出客户', phone='13800007777', address='测试地址')
        category = models.ProductCategory.objects.create(name='计划导出产品')
        contract = models.Contract.objects.create(
            order_number=1, date=datetime.date.today(), customer=customer,
            contract_number='PLAN-EXPORT-1', quantity=10, total_price=1000)
        self.plans = []
        for index in range(10):
            product = models.Product.objects.create(
                productcategory=category, model='PLAN-{:03d}'.format(index),
                warehouse=warehouse)
            self.plans.append(models.Plan.objects.create(
                contract=contract, productcategory=category, product=product,
                quantity=1, production_man=self.user,
                configuration='导出测试{}'.format(index),
                effective_date=datetime.date.today(),
                delivery_date=datetime.date.today()))
        self.client.force_authenticate(self.user)

    def test_plan_export_bulk_loads_attachments(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/plan/export/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertLessEqual(
            len(queries), 8,
            [query['sql'] for query in queries])

    def test_plan_list_bulk_loads_power_model_info(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/plan/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.json()['results']), 10)
        self.assertLessEqual(
            len(queries), 10,
            [query['sql'] for query in queries])

    def test_task_list_bulk_loads_power_model_info(self):
        for plan in self.plans:
            models.ProductionTask.objects.create(
                contract=plan, date=datetime.date.today(),
                productcategory=plan.productcategory.name,
                product=plan.product.model, quantity=1,
                production_man=self.user)
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/task/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.json()['results']), 10)
        self.assertLessEqual(
            len(queries), 12,
            [query['sql'] for query in queries])
