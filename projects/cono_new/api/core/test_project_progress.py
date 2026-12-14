import datetime
import os
import shutil
import tempfile

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from api.core.models import ProjectDocument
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
        self.year = timezone.localdate().year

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
            effective_date=datetime.date(self.year, 1, 1),
            delivery_date=datetime.date(self.year, 2, 1))
        ensure_contract_folder(self.contract)
        self.client.force_authenticate(self.user)

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _row(self, **params):
        response = self.client.get(
            '/api/project-progress/', {'all': 1, **params})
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
        self.assertFalse(row['has_mechanical'])
        self.assertEqual(row['missing_drawings'], ['电气图纸', '机构图纸'])
        self.assertEqual(row['missing_items'], ['电气图纸', '机构图纸'])
        self.assertTrue(row['has_contract'])
        self.assertEqual(row['customer_id'], self.customer.id)
        self.assertEqual(row['customer_name'], '项目进度客户')
        self.assertIsNone(row['milestones']['electrical_uploaded'])
        self.assertIsNone(row['milestones']['bom_confirmed'])
        self.assertIsNone(row['milestones']['purchase_confirmed'])
        self.assertIsNone(row['milestones']['packaged'])

        self._write(ELECTRICAL_FOLDER + '/子目录')
        row = self._row()
        self.assertEqual(row['progress_status'], 'electrical')
        self.assertEqual(row['progress_percent'], 40)
        self.assertTrue(row['has_electrical'])
        self.assertIsNotNone(row['milestones']['electrical_uploaded'])
        self.assertEqual(
            row['milestones']['bom_confirmed'],
            row['milestones']['electrical_uploaded'])
        self.assertEqual(row['missing_items'], ['机构图纸'])

        self._write(MECHANICAL_FOLDER)
        row = self._row()
        self.assertEqual(row['progress_status'], 'mechanical')
        self.assertEqual(row['progress_percent'], 60)
        self.assertTrue(row['has_mechanical'])
        self.assertEqual(row['missing_items'], ['派任务单'])

        models.ProductionTask.objects.create(
            contract=self.plan, date=datetime.date(self.year, 1, 2),
            productcategory='项目进度产品', product='PP-TEST-001',
            quantity=1, production_man=self.user)
        row = self._row()
        self.assertEqual(row['progress_status'], 'producing')
        self.assertEqual(row['progress_percent'], 80)
        self.assertTrue(row['has_task'])
        self.assertEqual(
            row['milestones']['task_created'], f'{self.year}-01-02')
        self.assertEqual(
            row['milestones']['purchase_confirmed'],
            row['milestones']['task_created'])
        self.assertEqual(row['missing_items'], ['发货信息'])

        models.ProductDelivery.objects.create(
            customer=self.customer, date=datetime.date(self.year, 2, 2),
            contract=self.plan, productcategory='项目进度产品',
            product='PP-TEST-001', quantity=1, delivery_man=self.user)
        response = self.client.get('/api/project-progress/', {'all': 1})
        self.assertEqual(response.json()['count'], 0)
        self.assertEqual(response.json()['summary']['total'], 0)
        row = self._row(include_delivered=1)
        self.assertEqual(row['progress_status'], 'completed')
        self.assertEqual(row['progress_percent'], 100)
        self.assertTrue(row['has_delivery'])
        self.assertEqual(
            row['milestones']['delivery_created'], f'{self.year}-02-02')
        self.assertEqual(
            row['milestones']['packaged'],
            row['milestones']['delivery_created'])
        self.assertEqual(row['missing_items'], [])
        self.assertFalse(row['is_overdue'])

    def test_bom_confirms_from_mechanical_drawing(self):
        self._write(MECHANICAL_FOLDER)
        row = self._row()
        self.assertTrue(row['has_mechanical'])
        self.assertIsNone(row['milestones']['electrical_uploaded'])
        self.assertEqual(
            row['milestones']['bom_confirmed'],
            row['milestones']['mechanical_uploaded'])

    def test_summary_filters_and_reserve_plan(self):
        reserve = models.ReserveBatch.objects.create(code='B2026001')
        models.Plan.objects.create(
            reserve_batch=reserve,
            productcategory=self.plan.productcategory,
            product=self.plan.product, quantity=1,
            production_man=self.user, configuration='备用配置',
            effective_date=datetime.date(self.year, 1, 1),
            delivery_date=datetime.date(self.year, 2, 1))

        response = self.client.get('/api/project-progress/', {'all': 1})
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['count'], 2)
        self.assertEqual(data['summary']['total'], 2)
        self.assertEqual(data['summary']['by_status']['pending'], 2)
        reserve_row = next(
            row for row in data['results'] if row['plan_number'] == 'B2026001')
        self.assertFalse(reserve_row['has_contract'])
        self.assertIsNone(reserve_row['contract_id'])

        response = self.client.get(
            '/api/project-progress/', {'status': 'completed'})
        self.assertEqual(response.json()['results'], [])

        response = self.client.get(
            '/api/project-progress/', {'all': 1, 'missing': 1})
        self.assertEqual(response.json()['count'], 2)

    def test_only_current_year_plans_loaded(self):
        models.Plan.objects.create(
            contract=self.contract,
            productcategory=self.plan.productcategory,
            product=self.plan.product, quantity=1,
            production_man=self.user, configuration='上一年度配置',
            effective_date=datetime.date(self.year - 1, 12, 1),
            delivery_date=datetime.date(self.year, 2, 1))

        response = self.client.get('/api/project-progress/', {'all': 1})
        data = response.json()
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['summary']['total'], 1)
        self.assertEqual(data['summary']['year'], self.year)

        response = self.client.get(
            '/api/project-progress/', {'all': 1, 'year': self.year - 1})
        self.assertEqual(response.json()['count'], 1)

    def test_stale_document_index_does_not_hide_missing_drawing(self):
        ProjectDocument.objects.create(
            contract=self.contract,
            relative_path='{}/{}/old.pdf'.format(
                contract_folder(self.contract), ELECTRICAL_FOLDER),
            filename='old.pdf', size=1, mtime=timezone.now(),
            missing=False)

        row = self._row()
        self.assertFalse(row['has_electrical'])
        self.assertIn('电气图纸', row['missing_items'])

    def test_detects_alternate_drawing_folder_names(self):
        self._write('电气图纸')
        self._write('机械图纸')

        row = self._row()
        self.assertTrue(row['has_electrical'])
        self.assertTrue(row['has_mechanical'])
        self.assertEqual(row['missing_drawings'], [])

    def test_detects_renamed_drawing_folders_by_keyword(self):
        self._write('电气图纸-新')
        self._write('机械图纸-新')

        row = self._row()
        self.assertTrue(row['has_electrical'])
        self.assertTrue(row['has_mechanical'])
        self.assertEqual(row['missing_drawings'], [])

    def test_customer_id_fallback_when_name_missing(self):
        customer = models.Customer.objects.create(
            company_name='', saler=self.user)
        contract = models.Contract.objects.create(
            order_number=2, date=datetime.date(self.year, 1, 1),
            customer=customer, contract_number='CN2026P0002',
            quantity=1, total_price=100)
        plan = models.Plan.objects.create(
            contract=contract,
            productcategory=self.plan.productcategory,
            product=self.plan.product, quantity=1,
            production_man=self.user, configuration='无客户名称配置',
            effective_date=datetime.date(self.year, 1, 1),
            delivery_date=datetime.date(self.year, 2, 1))

        response = self.client.get('/api/project-progress/', {'all': 1})
        row = next(
            item for item in response.json()['results']
            if item['id'] == plan.id)
        self.assertEqual(row['customer_id'], customer.id)
        self.assertEqual(row['customer_name'], f'客户 #{customer.id}')

    def test_overdue_flag(self):
        today = timezone.localdate()
        self.plan.delivery_date = today - datetime.timedelta(days=3)
        self.plan.save(update_fields=['delivery_date'])
        row = self._row()
        self.assertTrue(row['is_overdue'])
        self.assertEqual(row['days_to_delivery'], -3)
        response = self.client.get(
            '/api/project-progress/', {'all': 1, 'overdue': 1})
        self.assertEqual(response.json()['count'], 1)

    def test_ignores_hidden_files_when_checking_drawings(self):
        self._write(ELECTRICAL_FOLDER, '.DS_Store')
        row = self._row()
        self.assertFalse(row['has_electrical'])
        self.assertEqual(row['progress_status'], 'pending')
