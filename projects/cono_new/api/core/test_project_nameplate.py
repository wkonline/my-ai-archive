import datetime
import io
import os
import shutil
import tempfile
from unittest import mock, skipUnless

from django.core.management import call_command
from django.test import override_settings
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from cono import models
from api.core.pdf_fonts import SIMSUN_FONT_NAME
from api.core.models import ProjectDocument, ProjectNameplate
from api.core.nameplate_pdf import TEMPLATE_PATH, _fill_workbook
from api.core.project_files import (
    ELECTRICAL_FOLDER, PACKING_FOLDER, contract_folder)
from api.core.template_files import template_path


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

    def _pdf_path(self):
        return os.path.join(
            self.tmp_root, contract_folder(self.contract), PACKING_FOLDER,
            f'铭牌-{self.contract.contract_number}.pdf')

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

    def test_options_available_excludes_shipped_and_named_products(self):
        ProjectNameplate.objects.create(
            plan=self.plan, content='已有铭牌', factory_date='2026-03-01')
        models.ProductDelivery.objects.create(
            date='2026-03-02', contract=self.other_plan, quantity=1,
            delivery_man=self.admin)
        third = self._plan(self.no_label_product, 'PN-900')

        response = self.client.get(
            '/api/project-nameplate/options/', {'available': 1})
        self.assertEqual(response.status_code, 200, response.content)
        project = next(
            p for p in response.json()['projects']
            if p['project_number'] == 'CN2026P9001')
        self.assertEqual(
            [product['plan_id'] for product in project['products']],
            [third.id])

    def test_options_excludes_non_power_categories(self):
        other_category = models.ProductCategory.objects.create(name='非电源配件')
        models.Plan.objects.create(
            contract=self.contract, productcategory=other_category,
            product=self.other_product, quantity=1, production_man=self.admin,
            effective_date='2026-01-01', delivery_date='2026-02-01')

        response = self.client.get('/api/project-nameplate/options/')
        self.assertEqual(response.status_code, 200, response.content)
        project = next(
            p for p in response.json()['projects']
            if p['project_number'] == 'CN2026P9001')
        self.assertNotIn(
            other_category.name,
            [product['product_name'] for product in project['products']])

    def test_options_prefers_plan_with_nameplate_for_duplicate_product(self):
        newer_plan = self._plan(self.product, 'PN-500')
        ProjectNameplate.objects.create(
            plan=self.plan, content='已有铭牌', factory_date='2026-03-01')
        response = self.client.get('/api/project-nameplate/options/')
        self.assertEqual(response.status_code, 200)
        project = next(
            p for p in response.json()['projects']
            if p['project_number'] == 'CN2026P9001')
        product = next(
            p for p in project['products'] if p['product_id'] == self.product.id)
        self.assertEqual(product['plan_id'], self.plan.id)
        self.assertNotEqual(product['plan_id'], newer_plan.id)
        self.assertIsNotNone(product['nameplate_id'])

    def test_order_number_endpoint_extracts_from_electrical_folder(self):
        self._electrical_folder('订单 2026123456')
        response = self.client.get(
            '/api/project-nameplate/order-number/', {'plan': self.plan.id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['order_number'], '2026123456')

    def test_create_defaults_order_number_from_electrical_folder(self):
        self._electrical_folder('2026123456')
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id,
            'content': 'PN-500 项目铭牌',
            'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['order_number'], '2026123456')

    def test_create_allows_empty_remark(self):
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id,
            'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['content'], '')

    def test_create_copies_power_and_frequency_from_label(self):
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id,
            'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['power'], '500')
        self.assertEqual(response.json()['frequency'], '20')

    def test_create_allows_custom_power_and_frequency(self):
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id,
            'power': '550',
            'frequency': '25',
            'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['power'], '550')
        self.assertEqual(response.json()['frequency'], '25')
        nameplate = ProjectNameplate.objects.get(pk=response.json()['id'])
        self.assertEqual(nameplate.power, '550')
        self.assertEqual(nameplate.frequency, '25')

    def test_update_changes_power_and_frequency(self):
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id,
            'factory_date': '2026-03-01',
        })
        nameplate_id = response.json()['id']
        response = self.client.patch(
            f'/api/project-nameplate/{nameplate_id}/',
            {'power': '600', 'frequency': '30'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['power'], '600')
        self.assertEqual(response.json()['frequency'], '30')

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
        self.assertEqual(data['power'], '500')
        self.assertEqual(data['frequency'], '20')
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

    def test_nameplate_template_uses_shared_template_directory(self):
        self.assertEqual(
            TEMPLATE_PATH, template_path('nameplate', '产品铭牌.xlsx'))
        self.assertTrue(TEMPLATE_PATH.is_file())

    def test_fix_project_file_permissions_command(self):
        path = os.path.join(self.tmp_root, 'old.pdf')
        with open(path, 'wb') as f:
            f.write(b'pdf')
        os.chmod(path, 0o600)
        call_command(
            'fix_project_file_permissions',
            stdout=io.StringIO(), stderr=io.StringIO())
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o664)

    def test_fill_workbook_maps_cells_and_wraps_content(self):
        nameplate = ProjectNameplate.objects.create(
            plan=self.plan, content='第一行\n第二行', order_number='2026123456',
            factory_date=datetime.date(2026, 3, 1))
        with tempfile.TemporaryDirectory() as tmp:
            destination = os.path.join(tmp, 'nameplate.xlsx')
            _fill_workbook(nameplate, self.label, destination)
            sheet = load_workbook(destination).active
            self.assertEqual(
                sheet['A5'].value, '客户名称：项目铭牌客户')
            self.assertEqual(sheet['E5'].value, '编号：CN2026P9001')
            self.assertEqual(sheet['D7'].value, '2026123456')
            self.assertEqual(sheet['D8'].value, 'PN-500')
            self.assertEqual(sheet['D9'].value, '2026.03')
            self.assertEqual(sheet['D10'].value, '500')
            self.assertEqual(sheet['D11'].value, '20')
            self.assertEqual(sheet['D19'].value, '0.2')
            self.assertEqual(sheet['H7'].value, '第一行\n第二行')
            self.assertTrue(sheet['H7'].alignment.wrap_text)
            self.assertEqual(sheet['H6'].border.right.style, 'medium')
            self.assertEqual(sheet['H19'].border.right.style, 'medium')
            self.assertEqual(sheet['A6'].border.left.style, 'medium')
            self.assertEqual(sheet['A16'].border.bottom.style, 'medium')
            self.assertTrue(all(
                cell.font.name == SIMSUN_FONT_NAME
                for row in sheet.iter_rows()
                for cell in row
                if cell.__class__.__name__ != 'MergedCell'
            ))

    def test_fill_workbook_uses_custom_power_and_frequency(self):
        nameplate = ProjectNameplate.objects.create(
            plan=self.plan, content='自定义电源参数',
            power='550', frequency='25',
            factory_date=datetime.date(2026, 3, 1))
        with tempfile.TemporaryDirectory() as tmp:
            destination = os.path.join(tmp, 'nameplate.xlsx')
            _fill_workbook(nameplate, self.label, destination)
            sheet = load_workbook(destination).active
            self.assertEqual(sheet['D10'].value, '550')
            self.assertEqual(sheet['D11'].value, '25')

    @mock.patch(
        'api.core.nameplate_pdf._convert_to_pdf',
        side_effect=RuntimeError('LibreOffice 测试失败'))
    def test_pdf_failure_keeps_record_and_returns_warning(self, _convert):
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id,
            'content': 'PN-500 项目铭牌',
            'order_number': '2026123456',
            'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        pdf = response.json()['pdf']
        self.assertFalse(pdf['generated'])
        self.assertIn('LibreOffice 测试失败', pdf['error'])
        self.assertTrue(ProjectNameplate.objects.filter(
            plan=self.plan, is_delete=False).exists())

    def test_no_contract_skips_pdf_with_warning(self):
        reserve = models.ReserveBatch.objects.create(code='B20269001')
        plan = models.Plan.objects.create(
            reserve_batch=reserve, productcategory=self.category,
            product=self.product, quantity=1, production_man=self.admin,
            configuration='备用铭牌', effective_date='2026-01-01',
            delivery_date='2026-02-01')
        response = self.client.post('/api/project-nameplate/', {
            'plan': plan.id,
            'content': '备用铭牌',
            'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        pdf = response.json()['pdf']
        self.assertFalse(pdf['generated'])
        self.assertIn('未关联合同', pdf['error'])

    @skipUnless(shutil.which('soffice'), '需要 LibreOffice')
    def test_create_generates_pdf_and_indexes_project_file(self):
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id,
            'content': 'PN-500 项目铭牌',
            'order_number': '2026123456',
            'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        pdf = response.json()['pdf']
        self.assertTrue(pdf['generated'], pdf)
        self.assertEqual(pdf['pages'], 1)
        path = self._pdf_path()
        self.assertTrue(os.path.isfile(path))
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o664)
        self.assertEqual(
            os.stat(os.path.dirname(path)).st_mode & 0o777, 0o775)
        from pypdf import PdfReader
        self.assertEqual(len(PdfReader(path).pages), 1)
        self.assertTrue(ProjectDocument.objects.filter(
            relative_path=pdf['relative_path'], is_delete=False).exists())

    @skipUnless(shutil.which('soffice'), '需要 LibreOffice')
    def test_multiple_products_merge_into_one_pdf(self):
        models.ProductLabel.objects.create(
            product=self.other_product, power='800', frequency='20',
            sup_capacity='1000', sup_voltage='380', sup_frequency='50',
            sup_current='1600', max_in_temp='40', max_pressure='0.4',
            min_flow='40', min_pressure='0.2')
        first = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id, 'content': 'PN-500 铭牌',
            'order_number': '2026123456', 'factory_date': '2026-03-01',
        })
        self.assertEqual(first.status_code, 201)
        second = self.client.post('/api/project-nameplate/', {
            'plan': self.other_plan.id, 'content': 'PN-800 铭牌',
            'order_number': '2026123456', 'factory_date': '2026-03-01',
        })
        self.assertEqual(second.status_code, 201)
        pdf = second.json()['pdf']
        self.assertTrue(pdf['generated'], pdf)
        self.assertEqual(pdf['pages'], 2)
        from pypdf import PdfReader
        self.assertEqual(len(PdfReader(self._pdf_path()).pages), 2)

    def test_regenerate_pdf_endpoint(self):
        response = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id, 'content': 'PN-500 铭牌',
            'order_number': '2026123456', 'factory_date': '2026-03-01',
        })
        self.assertEqual(response.status_code, 201)
        nameplate_id = response.json()['id']
        response = self.client.post(
            f'/api/project-nameplate/{nameplate_id}/generate-pdf/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('pdf', response.json())

    @skipUnless(shutil.which('soffice'), '需要 LibreOffice')
    def test_delete_rebuilds_combined_pdf(self):
        models.ProductLabel.objects.create(
            product=self.other_product, power='800', frequency='20',
            sup_capacity='1000', sup_voltage='380', sup_frequency='50',
            sup_current='1600', max_in_temp='40', max_pressure='0.4',
            min_flow='40', min_pressure='0.2')
        first = self.client.post('/api/project-nameplate/', {
            'plan': self.plan.id, 'content': 'PN-500 铭牌',
            'order_number': '2026123456', 'factory_date': '2026-03-01',
        })
        second = self.client.post('/api/project-nameplate/', {
            'plan': self.other_plan.id, 'content': 'PN-800 铭牌',
            'order_number': '2026123456', 'factory_date': '2026-03-01',
        })
        self.assertEqual(second.json()['pdf']['pages'], 2)
        response = self.client.delete(
            f"/api/project-nameplate/{first.json()['id']}/")
        self.assertEqual(response.status_code, 204)
        from pypdf import PdfReader
        self.assertEqual(len(PdfReader(self._pdf_path()).pages), 1)
