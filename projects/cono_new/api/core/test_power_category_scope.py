import datetime

from rest_framework.test import APITestCase

from cono import models


class PowerCategoryScopeTests(APITestCase):
    """除发货信息外，业务模块只展示感应加热电源和感应斩波电源。"""

    def setUp(self):
        department = models.Department.objects.create(title='电源范围测试部')
        self.user = models.User.objects.create(
            username='power_scope_admin', password='x', role='admin',
            id_number='110101199001015555', phone='13800005555',
            address='测试地址', department=department, create_date='2026-01-01')
        customer = models.Customer.objects.create(
            company_name='电源范围客户', phone='13800005555', address='测试地址')
        warehouse = models.Warehouse.objects.create(
            name='电源范围仓库', address='测试地址')
        power = models.ProductCategory.objects.create(name='感应加热电源')
        other = models.ProductCategory.objects.create(name='普通配件')
        self.power_product = models.Product.objects.create(
            productcategory=power, model='SCOPE-POWER', warehouse=warehouse)
        self.other_product = models.Product.objects.create(
            productcategory=other, model='SCOPE-OTHER', warehouse=warehouse)
        self.power_contract = models.Contract.objects.create(
            order_number=1, date=datetime.date.today(), customer=customer,
            contract_number='SCOPE-POWER-1', quantity=1, total_price=100)
        self.other_contract = models.Contract.objects.create(
            order_number=2, date=datetime.date.today(), customer=customer,
            contract_number='SCOPE-OTHER-1', quantity=1, total_price=100)
        self.power_plan = models.Plan.objects.create(
            contract=self.power_contract, productcategory=power,
            product=self.power_product, quantity=2, production_man=self.user,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        self.other_plan = models.Plan.objects.create(
            contract=self.other_contract, productcategory=other,
            product=self.other_product, quantity=2, production_man=self.user,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        self.power_task = models.ProductionTask.objects.create(
            contract=self.power_plan, date=datetime.date.today(),
            productcategory=power.name, product=self.power_product.model,
            quantity=1, production_man=self.user)
        self.other_task = models.ProductionTask.objects.create(
            contract=self.other_plan, date=datetime.date.today(),
            productcategory=other.name, product=self.other_product.model,
            quantity=1, production_man=self.user)
        self.power_delivery = models.ProductDelivery.objects.create(
            date=datetime.date.today(), contract=self.power_plan,
            productcategory=power.name, product=self.power_product.model,
            quantity=1, delivery_man=self.user)
        self.other_delivery = models.ProductDelivery.objects.create(
            date=datetime.date.today(), contract=self.other_plan,
            productcategory=other.name, product=self.other_product.model,
            quantity=1, delivery_man=self.user)
        self.client.force_authenticate(self.user)

    def test_plan_list_only_returns_power_categories(self):
        response = self.client.get('/api/plan/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            [row['id'] for row in response.json()['results']],
            [self.power_plan.id])

    def test_task_list_only_returns_power_categories(self):
        response = self.client.get('/api/task/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            [row['id'] for row in response.json()['results']],
            [self.power_task.id])

    def test_delivery_list_returns_all_categories(self):
        response = self.client.get('/api/delivery/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            sorted(row['id'] for row in response.json()['results']),
            sorted([self.power_delivery.id, self.other_delivery.id]))

    def test_delivery_power_only_still_filters_power_categories(self):
        response = self.client.get('/api/delivery/', {'power_only': 1})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            [row['id'] for row in response.json()['results']],
            [self.power_delivery.id])

    def test_project_progress_only_returns_power_contracts(self):
        response = self.client.get('/api/project-progress/', {'all': 1})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            [row['project_number'] for row in response.json()['results']],
            ['SCOPE-POWER-1'])

    def test_project_folder_contracts_only_returns_power_contracts(self):
        response = self.client.get('/api/project-folder/contracts/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            [row['contract_number'] for row in response.json()],
            ['SCOPE-POWER-1'])
