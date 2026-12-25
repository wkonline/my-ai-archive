import datetime

from rest_framework.test import APITestCase

from cono import models


class PlanStatsTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='计划统计测试部')
        self.user = models.User.objects.create(
            username='plan_stats_admin', password='x', role='admin',
            id_number='110101199001019991', phone='13800009991',
            address='测试地址', department=department, create_date='2026-01-01')
        customer = models.Customer.objects.create(
            company_name='计划统计客户', phone='13800009991', address='测试地址')
        warehouse = models.Warehouse.objects.create(
            name='计划统计仓库', address='测试地址')
        category = models.ProductCategory.objects.create(name='感应加热电源')
        product = models.Product.objects.create(
            productcategory=category, model='PLAN-STATS', warehouse=warehouse)
        contract = models.Contract.objects.create(
            order_number=1, date=datetime.date.today(), customer=customer,
            contract_number='PLAN-STATS-1', quantity=5, total_price=1000)
        models.Plan.objects.create(
            contract=contract, productcategory=category, product=product,
            quantity=5, production_man=self.user,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        other_category = models.ProductCategory.objects.create(name='非电源配件')
        other_product = models.Product.objects.create(
            productcategory=other_category, model='PLAN-OTHER',
            warehouse=warehouse)
        other_contract = models.Contract.objects.create(
            order_number=2, date=datetime.date.today(), customer=customer,
            contract_number='PLAN-STATS-2', quantity=7, total_price=1000)
        models.Plan.objects.create(
            contract=other_contract, productcategory=other_category,
            product=other_product, quantity=7, production_man=self.user,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        self.client.force_authenticate(self.user)

    def test_plan_stats_includes_monthly_and_top_models(self):
        response = self.client.get('/api/plan/stats/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['total_qty'], 5)
        self.assertEqual(len(data['monthly_values']), 12)
        self.assertEqual(
            data['monthly_values'][datetime.date.today().month - 1], 5)
        self.assertEqual(data['top_models'][0]['name'], 'PLAN-STATS')
        self.assertEqual(data['top_models'][0]['value'], 5)
        self.assertNotIn(
            'PLAN-OTHER', [item['name'] for item in data['top_models']])
