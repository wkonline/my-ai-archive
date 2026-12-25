import datetime
import os
import shutil
import tempfile

from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from api.core.models import ProjectDocument, ProjectNameplate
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
        self.category = category
        self.product = product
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

    def _product(self, row, plan=None):
        plan = plan or self.plan
        return next(item for item in row['products'] if item['id'] == plan.id)

    def _stage(self, stages, code):
        return next(item for item in stages if item['code'] == code)

    def _write(self, folder, filename='图纸.pdf'):
        path = os.path.join(
            self.tmp_root, contract_folder(self.contract), folder)
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, filename), 'wb') as f:
            f.write(b'%PDF-1.4 test')
        if not filename.startswith('.'):
            relative = '{}/{}/{}'.format(
                contract_folder(self.contract), folder, filename)
            ProjectDocument.objects.update_or_create(
                relative_path=relative,
                defaults={
                    'contract': self.contract,
                    'filename': filename,
                    'size': 11,
                    'mtime': timezone.now(),
                    'missing': False,
                })

    def _document(self, filename):
        return ProjectDocument.objects.create(
            contract=self.contract,
            relative_path='{}/{}'.format(
                contract_folder(self.contract), filename),
            filename=filename, size=10, mtime=timezone.now(), missing=False)

    def _deliver(self, plan=None, quantity=1):
        plan = plan or self.plan
        return models.ProductDelivery.objects.create(
            customer=self.customer, date=datetime.date(self.year, 2, 2),
            contract=plan, productcategory='项目进度产品',
            product='PP-TEST-001', quantity=quantity,
            delivery_man=self.user)

    def test_progress_follows_shared_drawings_tasks_nameplate_and_delivery(self):
        row = self._row()
        self.assertEqual(row['progress_status'], 'preparation')
        self.assertEqual(row['progress_percent'], 11)
        self.assertFalse(row['has_electrical'])
        self.assertFalse(row['has_mechanical'])
        self.assertEqual(row['missing_drawings'], ['电气图纸', '机械图纸'])
        self.assertIn('电气图纸', row['missing_items'])
        self.assertTrue(row['has_contract'])
        self.assertEqual(row['customer_id'], self.customer.id)
        self.assertEqual(row['customer_name'], '项目进度客户')
        self.assertIsNone(row['milestones']['electrical_uploaded'])
        self.assertEqual(
            row['milestones']['bom_confirmed'], f'{self.year}-01-01')
        self.assertIsNone(row['milestones']['purchase_confirmed'])
        self.assertIsNone(row['milestones']['packaged'])

        product = self._product(row)
        self.assertFalse(self._stage(product['stages'], 'main_task')['done'])
        self.assertFalse(self._stage(product['stages'], 'nameplate')['done'])
        self.assertFalse(self._stage(product['stages'], 'shipment')['done'])

        self._write(ELECTRICAL_FOLDER + '/子目录')
        row = self._row()
        self.assertEqual(row['progress_status'], 'preparation')
        self.assertEqual(row['progress_percent'], 28)
        self.assertTrue(row['has_electrical'])
        self.assertIsNotNone(row['milestones']['electrical_uploaded'])
        self.assertIn('机械图纸', row['missing_items'])

        self._write(MECHANICAL_FOLDER)
        row = self._row()
        self.assertEqual(row['progress_status'], 'purchase')
        self.assertEqual(row['progress_percent'], 44)
        self.assertTrue(row['has_mechanical'])
        self.assertEqual(row['missing_drawings'], [])
        self.assertIn('派生产任务单', row['missing_items'])

        models.ProductionTask.objects.create(
            contract=self.plan, date=datetime.date(self.year, 1, 2),
            productcategory='项目进度产品', product='PP-TEST-001',
            quantity=1, production_man=self.user)
        row = self._row()
        self.assertEqual(row['progress_status'], 'production')
        self.assertEqual(row['progress_percent'], 67)
        self.assertTrue(row['has_task'])
        self.assertEqual(
            row['milestones']['task_created'], f'{self.year}-01-02')
        self.assertEqual(
            row['milestones']['purchase_confirmed'],
            row['milestones']['task_created'])
        self.assertEqual(row['missing_items'], [])
        product = self._product(row)
        self.assertTrue(self._stage(product['stages'], 'main_task')['done'])

        ProjectNameplate.objects.create(plan=self.plan)
        row = self._row()
        self.assertEqual(row['progress_status'], 'shipping')
        self.assertEqual(row['progress_status_display'], '入库待发')
        self.assertEqual(row['progress_percent'], 83)
        response = self.client.get(
            '/api/project-progress/', {'status': 'packaging'})
        self.assertEqual(response.json()['count'], 1)
        product = self._product(row)
        self.assertTrue(self._stage(product['stages'], 'nameplate')['done'])
        self.assertNotIn('包装入库完成', row['missing_items'])
        self.assertIn('电源装箱清单', row['missing_items'])
        self.assertIn('客户发货', row['missing_items'])
        self.assertIsNotNone(row['milestones']['packaged'])

        self._document('电源装箱清单-CN2026P0001.pdf')
        row = self._row()
        self.assertEqual(row['progress_status'], 'shipping')
        self.assertEqual(row['progress_percent'], 89)
        self.assertNotIn('电源装箱清单', row['missing_items'])
        self.assertIn('客户发货', row['missing_items'])

        self._deliver()
        response = self.client.get('/api/project-progress/', {'all': 1})
        self.assertEqual(response.json()['count'], 0)
        self.assertEqual(response.json()['summary']['total'], 1)
        row = self._row(include_delivered=1)
        self.assertEqual(row['progress_status'], 'completed')
        self.assertEqual(row['progress_percent'], 100)
        self.assertTrue(row['has_delivery'])
        self.assertEqual(
            row['milestones']['delivery_created'], f'{self.year}-02-02')
        self.assertEqual(row['missing_items'], [])
        self.assertFalse(row['is_overdue'])
        product = self._product(row)
        self.assertTrue(self._stage(product['stages'], 'shipment')['done'])

    def test_bom_is_auto_and_not_derived_from_drawings(self):
        self._write(MECHANICAL_FOLDER)
        row = self._row()
        self.assertTrue(row['has_mechanical'])
        self.assertIsNone(row['milestones']['electrical_uploaded'])
        self.assertEqual(
            row['milestones']['bom_confirmed'], f'{self.year}-01-01')
        self.assertEqual(
            self._stage(row['stages'], 'bom')['note'],
            '暂不管理，自动通过')

    def test_multi_product_project_shares_drawings(self):
        second = models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product, quantity=2, production_man=self.user,
            configuration='第二产品配置',
            effective_date=datetime.date(self.year, 1, 1),
            delivery_date=datetime.date(self.year, 2, 1))
        self._write(ELECTRICAL_FOLDER)
        self._write(MECHANICAL_FOLDER)

        row = self._row()
        self.assertEqual(row['project_number'], 'CN2026P0001')
        self.assertEqual(row['product_count'], 2)
        self.assertEqual(len(row['products']), 2)
        self.assertEqual(
            [stage['code'] for stage in row['stages']].count('electrical'), 1)
        self.assertTrue(row['has_electrical'])
        self.assertTrue(row['has_mechanical'])
        self.assertEqual(
            {item['id'] for item in row['products']}, {self.plan.id, second.id})

    def test_nameplate_record_means_packaging_done(self):
        ProjectNameplate.objects.create(plan=self.plan)
        row = self._row()
        product = self._product(row)
        nameplate = self._stage(product['stages'], 'nameplate')
        self.assertTrue(nameplate['done'])
        self.assertEqual(nameplate['label'], '包装入库完成')
        self.assertNotIn('包装入库完成', row['missing_items'])
        self.assertIsNotNone(row['milestones']['packaged'])
        packaging = next(
            phase for phase in row['phases'] if phase['key'] == 'packaging')
        self.assertTrue(packaging['done'])

    def test_delivery_record_means_completed(self):
        self._deliver()
        row = self._row(include_delivered=1)
        self.assertEqual(row['progress_status'], 'completed')
        self.assertEqual(row['progress_percent'], 100)
        self.assertTrue(row['has_delivery'])

    def test_accessory_stages_are_skipped_without_cables(self):
        row = self._row()
        accessory_task = self._stage(row['stages'], 'accessory_task')
        accessory_packing = self._stage(row['stages'], 'accessory_packing')
        self.assertFalse(row['accessory_required'])
        self.assertEqual(accessory_task['status'], 'skipped')
        self.assertEqual(accessory_packing['status'], 'skipped')
        self.assertNotIn('附件装箱清单', row['missing_items'])

    def test_accessory_stages_are_required_with_cables(self):
        parameter = models.PlanProjectParameter.objects.create(
            contract=self.contract)
        models.PlanCable.objects.create(
            parameter=parameter, cable_type='load', specification='3x4',
            length=10, count=1)

        row = self._row()
        accessory_task = self._stage(row['stages'], 'accessory_task')
        accessory_packing = self._stage(row['stages'], 'accessory_packing')
        self.assertTrue(row['accessory_required'])
        self.assertEqual(accessory_task['status'], 'pending')
        self.assertEqual(accessory_packing['status'], 'pending')
        self.assertNotIn('派附件生产任务单', row['missing_items'])
        self.assertNotIn('附件装箱清单', row['missing_items'])

        self._write(ELECTRICAL_FOLDER)
        self._write(MECHANICAL_FOLDER)
        models.ProductionTask.objects.create(
            contract=self.plan, date=datetime.date(self.year, 1, 2),
            productcategory='项目进度产品', product='PP-TEST-001',
            quantity=1, production_man=self.user)
        row = self._row()
        self.assertEqual(row['progress_status'], 'production')
        self.assertIn('派附件生产任务单', row['missing_items'])
        self.assertNotIn('附件装箱清单', row['missing_items'])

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
        self.assertEqual(data['summary']['by_status']['preparation'], 2)
        reserve_row = next(
            row for row in data['results'] if row['project_number'] == 'B2026001')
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

    def test_fast_mode_uses_document_index_and_verify_rechecks_files(self):
        ProjectDocument.objects.create(
            contract=self.contract,
            relative_path='{}/{}/old.pdf'.format(
                contract_folder(self.contract), ELECTRICAL_FOLDER),
            filename='old.pdf', size=1, mtime=timezone.now(),
            missing=False)

        row = self._row()
        self.assertTrue(row['has_electrical'])

        row = self._row(verify=1)
        self.assertFalse(row['has_electrical'])
        self.assertIn('电气图纸', row['missing_drawings'])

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
        models.Plan.objects.create(
            contract=contract,
            productcategory=self.plan.productcategory,
            product=self.plan.product, quantity=1,
            production_man=self.user, configuration='无客户名称配置',
            effective_date=datetime.date(self.year, 1, 1),
            delivery_date=datetime.date(self.year, 2, 1))

        response = self.client.get('/api/project-progress/', {'all': 1})
        row = next(
            item for item in response.json()['results']
            if item['project_number'] == 'CN2026P0002')
        self.assertEqual(row['customer_id'], customer.id)
        self.assertEqual(row['customer_name'], f'客户 #{customer.id}')


    def test_progress_uses_a_bounded_number_of_queries(self):
        for index in range(4):
            models.Plan.objects.create(
                contract=self.contract,
                productcategory=self.plan.productcategory,
                product=self.plan.product, quantity=1,
                production_man=self.user, configuration=f'批量查询配置 {index}',
                effective_date=datetime.date(self.year, 1, 1),
                delivery_date=datetime.date(self.year, 2, 1))

        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/project-progress/', {'all': 1})

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['count'], 1)
        self.assertLessEqual(len(queries), 12)


    def test_projects_are_sorted_newest_first(self):
        contract = models.Contract.objects.create(
            order_number=2, date=datetime.date(self.year, 1, 1),
            customer=self.customer, contract_number='CN2026P0002',
            quantity=1, total_price=100)
        models.Plan.objects.create(
            contract=contract,
            productcategory=self.plan.productcategory,
            product=self.plan.product, quantity=1,
            production_man=self.user, configuration='最新项目配置',
            effective_date=datetime.date(self.year, 1, 1),
            delivery_date=datetime.date(self.year, 2, 1))

        response = self.client.get('/api/project-progress/', {'all': 1})
        self.assertEqual(response.status_code, 200, response.content)
        numbers = [row['project_number'] for row in response.json()['results']]
        self.assertEqual(numbers, ['CN2026P0002', 'CN2026P0001'])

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
        self.assertEqual(row['progress_status'], 'preparation')

    def test_packing_document_without_nameplate_stays_in_production(self):
        self._write(ELECTRICAL_FOLDER)
        self._write(MECHANICAL_FOLDER)
        models.ProductionTask.objects.create(
            contract=self.plan, date=datetime.date(self.year, 1, 2),
            productcategory='项目进度产品', product='PP-TEST-001',
            quantity=1, production_man=self.user)
        self._document('电源装箱清单-CN2026P0001.pdf')

        row = self._row()

        self.assertEqual(row['progress_status'], 'production')
        self.assertNotIn('包装入库完成', row['missing_items'])
        self.assertNotIn('客户发货', row['missing_items'])
        packaging = next(
            phase for phase in row['phases'] if phase['key'] == 'packaging')
        self.assertFalse(packaging['done'])
