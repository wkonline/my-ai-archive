import datetime
import os
import shutil
import tempfile

from django.test import override_settings
from rest_framework.test import APITestCase

from cono import models
from api.core.models import ProjectNameplate
from api.core.project_files import ELECTRICAL_FOLDER, contract_folder


class ProjectNameplateTests(APITestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix='cono-project-nameplate-')
        self.root_override = override_settings(PROJECT_FILES_ROOT=self.tmp_root)
        self.root_override.enable()
        department = models.Department.objects.create(title='项目铭牌测试部')
        self.admin = models.User.objects.create(
            username='project_nameplate_admin', password='x', role='admin',
            id_number='110101199001014444', phone='13800004444',
            address='测试地址', department=department, create_date='2026-01-01')
        self.warehouse = models.Warehouse.objects.create(
            name='项目铭牌仓库', address='测试地址')
        self.customer = models.Customer.objects.create(
            company_name='项目铭牌客户', phone='13800004444',
            address='测试地址')
        self.category = models.ProductCategory.objects.create(name='感应加热电源')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='PN-500',
            warehouse=self.warehouse)
        self.other_product = models.Product.objects.create(
            productcategory=self.category, model='PN-800',
            warehouse=self.warehouse)
        self.no_label_product = models.Product.objects.create(
            productcategory=self.category, model='PN-900',
            warehouse=self.warehouse)
        self.label = models.ProductLabel.objects.create(
            product=self.product, power='500', frequency='20',
            sup_capacity='630', sup_voltage='380', sup_frequency='50',
            sup_current='1000', max_in_temp='40', max_pressure='0.4',
            min_flow='30', min_pressure='0.2')
        self.contract = models.Contract.objects.create(
            order_number=88, date=datetime.date(2026, 1, 1), customer=self.customer,
            contract_number='CN2026P9001', quantity=2, total_price=1000)
        self.plan = self._plan(self.product, 'PN-500')
        self.other_plan = self._plan(self.other_product, 'PN-800')
        self.client.force_authenticate(self.admin)

    def tearDown(self):
        self.root_override.disable()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _electrical_folder(self, *names):
        path = os.path.join(
            self.tmp_root, contract_folder(self.contract), ELECTRICAL_FOLDER)
        for name in names:
            path = os.path.join(path, name)
        os.makedirs(path, exist_ok=True)

    def _plan(self, product, model):
        return models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=product, quantity=1, production_man=self.admin,
            configuration=model, effective_date='2026-01-01',
            delivery_date='2026-02-01')

    def test_options_groups_project_products(self):
        response = self.client.get('/api/project-nameplate/options/')
        self.assertEqual(response.status_code, 200)
        projects = response.json()['projects']
        project = next(p for p in projects if p['project_number'] == 'CN2026P9001')
        self.assertEqual(project['order_number'], '88')
        self.assertEqual(len(project['products']), 2)
        product = next(p for p in project['products'] if p['product_model'] == 'PN-500')
        self.assertTrue(product['has_label'])
        other = next(p for p in project['products'] if p['product_model'] == 'PN-800')
        self.assertFalse(other['has_label'])

    def test_options_extracts_order_number_from_electrical_folder(self):
        self._electrical_folder('订单 2026123456')
        response = self.client.get('/api/project-nameplate/options/')
        self.assertEqual(response.status_code, 200)
        project = next(
            p for p in response.json()['projects']
            if p['project_number'] == 'CN2026P9001')
        self.assertEqual(project['order_number'], '2026123456')

    def test_create_defaults_order_number_from_electrical_folder(self):
        self._electrical_folder('2026123456')
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id,
            'content': 'PN-500 项目铭牌',
            'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['order_number'], '2026123456')

    def test_create_keeps_label_library_untouched(self):
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id,
            'content': 'PN-500 项目铭牌',
            'order_number': '88',
            'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['project_number'], 'CN2026P9001')
        self.assertEqual(data['product_name'], '感应加热电源')
        self.assertEqual(data['product_model'], 'PN-500')
        self.assertTrue(data['label_available'])
        self.assertEqual(models.ProductLabel.objects.count(), 1)
        self.assertEqual(models.ProductLabel.objects.get(pk=self.label.pk).power, '500')

    def test_create_rejects_product_without_label(self):
        plan = self._plan(self.no_label_product, 'PN-900')
        response = self.client.post('/api/project-nameplate/', {
            'plan': plan.id, 'content': '无铭牌', 'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('请到铭牌管理中添加产品铭牌信息',
                      response.json()['plan'][0])

    def test_create_rejects_duplicate_active_nameplate(self):
        ProjectNameplate.objects.create(
            plan=self.plan, content='已有铭牌', factory_date='2026-03-01')
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id, 'content': '重复铭牌', 'factory_date': '2026-03-02',
        })
        self.assertEqual(response.status_code, 400)
        self.assertIn('已存在项目铭牌', response.json()['plan'][0])

    def test_list_filters_by_plan(self):
        ProjectNameplate.objects.create(
            plan=self.plan, content='PN-500 铭牌', factory_date='2026-03-01')
        ProjectNameplate.objects.create(
            plan=self.other_plan, content='PN-800 铭牌', factory_date='2026-03-01')
        response = self.client.get('/api/project-nameplate/', {'plan': self.plan.id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 1)
        self.assertEqual(response.json()['results'][0]['plan'], self.plan.id)
