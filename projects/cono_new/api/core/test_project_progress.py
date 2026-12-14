import datetime
import os
import shutil
import tempfile

from django.test import override_settings
from rest_framework.test import APITestCase

from api.core.project_files import (
    ELECTRICAL_FOLDER, MECHANICAL_FOLDER, contract_folder,
    ensure_contract_folder,
)
from cono import models


class ProjectProgressTests(APITestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix='cono-project-progress-')
        self.override = override_settings(PROJECT_FILES_ROOT=self.tmp_root)
        self.override.enable()

        department = models.Department.objects.create(title='项目进度测试部')
        self.user = models.User.objects.create(
            username='project_progress_admin', password='x', role='admin',
            id_number='110101199001014444', phone='13800004444',
            address='测试地址', department=department,
            create_date='2026-01-01')
        self.customer = models.Customer.objects.create(
            company_name='项目进度客户', phone='13800000000',
            address='测试地址', saler=self.user)
        self.contract = models.Contract.objects.create(
            order_number=1, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='CN2026P0001',
            quantity=1, total_price=100)
        category = models.ProductCategory.objects.create(name='项目进度产品')
        warehouse = models.Warehouse.objects.create(
            name='项目进度仓库', address='测试地址')
        product = models.Product.objects.create(
            productcategory=category, model='PP-TEST-001', warehouse=warehouse)
        self.plan = models.Plan.objects.create(
            contract=self.contract, productcategory=category, product=product,
            quantity=1, production_man=self.user, configuration='测试配置',
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 2, 1))
        ensure_contract_folder(self.contract)
        self.client.force_authenticate(self.user)

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _row(self):
        response = self.client.get('/api/project-progress/')
        self.assertEqual(response.status_code, 200, response.content)
        results = response.json()['results']
        self.assertEqual(len(results), 1)
        return results[0]

    def _write(self, folder, filename='图纸.pdf'):
        path = os.path.join(
            self.tmp_root, contract_folder(self.contract), folder)
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, filename), 'wb') as f:
            f.write(b'%PDF-1.4 test')

    def test_progress_follows_drawings_task_and_delivery(self):
        row = self._row()
        self.assertEqual(row['progress_status'], 'pending')
        self.assertEqual(row['progress_percent'], 20)
        self.assertFalse(row['has_electrical'])
        self.assertFalse(row['has_packing'])
        self.assertFalse(row['has_mechanical'])

        self._write(ELECTRICAL_FOLDER + '/子目录')
        row = self._row()
        self.assertEqual(row['progress_status'], 'pending')
        self.assertTrue(row['has_electrical'])
        self.assertFalse(row['has_packing'])

        self._write('装箱资料')
        row = self._row()
        self.assertEqual(row['progress_status'], 'electrical')
        self.assertEqual(row['progress_percent'], 40)
        self.assertTrue(row['has_packing'])
        self.assertFalse(row['has_mechanical'])

        self._write(MECHANICAL_FOLDER)
        row = self._row()
        self.assertEqual(row['progress_status'], 'mechanical')
        self.assertEqual(row['progress_percent'], 60)
        self.assertTrue(row['has_mechanical'])

        models.ProductionTask.objects.create(
            contract=self.plan, date=datetime.date(2026, 1, 2),
            productcategory='项目进度产品', product='PP-TEST-001',
            quantity=1, production_man=self.user)
        row = self._row()
        self.assertEqual(row['progress_status'], 'producing')
        self.assertEqual(row['progress_percent'], 80)
        self.assertTrue(row['has_task'])

        models.ProductDelivery.objects.create(
            customer=self.customer, date=datetime.date(2026, 2, 2),
            contract=self.plan, productcategory='项目进度产品',
            product='PP-TEST-001', quantity=1, delivery_man=self.user)
        row = self._row()
        self.assertEqual(row['progress_status'], 'completed')
        self.assertEqual(row['progress_percent'], 100)
        self.assertTrue(row['has_delivery'])

    def test_ignores_hidden_files_when_checking_drawings(self):
        self._write(ELECTRICAL_FOLDER, '.DS_Store')
        row = self._row()
        self.assertFalse(row['has_electrical'])
        self.assertEqual(row['progress_status'], 'pending')
