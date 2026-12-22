import datetime
import os
import shutil
import tempfile
from io import BytesIO
from pathlib import Path
from unittest import mock

from django.test import override_settings
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from cono import models
from api.core.pdf_fonts import SIMSUN_FONT_NAME
from api.core.models import ProjectDocument
from api.core.task_instruction_pdf import (
    _fill_workbook, generate_contract_task_instruction_pdf)


class TaskInstructionPdfTests(APITestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix='cono-task-instruction-')
        self.root_override = override_settings(PROJECT_FILES_ROOT=self.tmp_root)
        self.root_override.enable()
        department = models.Department.objects.create(title='任务单技术说明测试部')
        self.user = models.User.objects.create(
            username='task_instruction_user', password='x', role='admin',
            id_number='110101199001015555', phone='13800005555',
            address='测试地址', department=department, create_date='2026-01-01')
        warehouse = models.Warehouse.objects.create(
            name='任务单技术说明仓库', address='测试地址')
        self.customer = models.Customer.objects.create(
            company_name='任务单技术说明客户', phone='13800005555',
            address='测试地址')
        self.category = models.ProductCategory.objects.create(name='感应加热电源')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='TI-500', warehouse=warehouse)
        self.contract = models.Contract.objects.create(
            order_number=99, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='CN2026TI001',
            quantity=2, total_price=1000)
        self.plan = models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product, quantity=2, production_man=self.user,
            configuration='客户要求线缆加长；柜体颜色按RAL7045',
            effective_date=datetime.date(2026, 1, 10),
            delivery_date=datetime.date(2026, 2, 15))
        self.parameter = models.PlanProjectParameter.objects.create(
            contract=self.contract, cabinet_color='RAL7045-灰',
            air_condition_direction='right', water_port_direction='left',
            display_mode='open', display_device='10inch', cable_set_count=2)
        self.task = models.ProductionTask.objects.create(
            contract=self.plan, date=datetime.date(2026, 1, 20),
            productcategory=self.category, product='TI-500', quantity=1,
            production_man=self.user)

        version = models.PowerModelRuleVersion.objects.filter(
            is_current=True).first()
        if version is None:
            version = models.PowerModelRuleVersion.objects.create(
                version_no='task-instruction-test', is_current=True,
                rule_snapshot={})
        models.PowerModelRecord.objects.create(
            model_code='TI-500', industry_code='H',
            parameter_snapshot={'segments': [
                {'field_key': 'rating', 'field_name': '额定功率',
                 'code': '500', 'display': '500', 'unit': 'kW'},
                {'field_key': 'topology', 'field_name': '拓扑结构',
                 'code': 'P', 'display': '并联谐振结构'},
                {'field_key': 'control_mode', 'field_name': '控制方式',
                 'code': 'D', 'display': '数字控制'},
                {'field_key': 'output_value',
                 'field_name': '最高工作频率/最大电流',
                 'code': '20', 'display': '20', 'unit': 'kHz'},
                {'field_key': 'regulation_mode', 'field_name': '调功方式',
                 'code': 'C', 'display': '斩波调功'},
                {'field_key': 'industry', 'field_name': '应用行业',
                 'code': 'H', 'display': '淬火热处理行业'},
                {'field_key': 'attachment', 'field_name': '附件编码',
                 'code': '01', 'display': '标准附件'},
            ]},
            rule_version=version)
        self.client.force_authenticate(self.user)

    def tearDown(self):
        self.root_override.disable()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _fill(self):
        destination = os.path.join(self.tmp_root, 'task-instruction.xlsx')
        _fill_workbook(self.contract, self.task, destination)
        return load_workbook(destination)

    def test_fill_workbook_maps_header_config_and_project_parameters(self):
        workbook = self._fill()
        sheet = workbook.active

        self.assertEqual(sheet['B5'].value, 'CN2026TI001')
        self.assertEqual(sheet['E5'].value, f'#{self.customer.id}')
        self.assertEqual(sheet['G5'].value.date(), datetime.date(2026, 1, 10))
        self.assertEqual(sheet['D6'].value, '数量(Pic)')
        self.assertEqual(sheet['B6'].value, 'TI-500')
        self.assertEqual(sheet['E6'].value, 1)
        self.assertEqual(sheet['G6'].value.date(), datetime.date(2026, 2, 15))

        self.assertEqual(sheet['B7'].value, '500kW')
        self.assertEqual(sheet['D7'].value, '并联谐振结构')
        self.assertEqual(sheet['F7'].value, '数字控制')
        self.assertEqual(sheet['H7'].value, '20kHz')
        self.assertEqual(sheet['B8'].value, '斩波调功')
        self.assertEqual(sheet['D8'].value, '淬火热处理行业（H）')
        self.assertIn('标准', sheet['B9'].value)

        self.assertEqual(sheet['B10'].value, 'RAL7045-灰')
        self.assertEqual(sheet['E10'].value, '右侧')
        self.assertEqual(sheet['H10'].value, '左侧')
        self.assertEqual(sheet['B11'].value, '柜门开孔')
        self.assertEqual(sheet['D11'].value, '10寸触摸屏')
        self.assertEqual(
            sheet['B12'].value, '客户要求线缆加长；柜体颜色按RAL7045')
        self.assertEqual(sheet['A15'].value, '=G5')
        self.assertTrue(all(
            cell.font.name == SIMSUN_FONT_NAME
            for row in sheet.iter_rows()
            for cell in row
            if cell.__class__.__name__ != 'MergedCell'
        ))

    def test_missing_project_parameter_shows_unconfigured(self):
        self.parameter.delete()
        self.contract = models.Contract.objects.get(pk=self.contract.pk)
        workbook = self._fill()
        sheet = workbook.active
        self.assertEqual(sheet['B10'].value, '未配置')
        self.assertEqual(sheet['E10'].value, '未配置')
        self.assertEqual(sheet['H10'].value, '未配置')
        self.assertEqual(sheet['B11'].value, '未配置')
        self.assertEqual(sheet['D11'].value, '未配置')

    @mock.patch('api.core.task_instruction_pdf._convert_to_pdf')
    def test_generate_endpoint_writes_pdf_and_indexes_project_file(self, convert):
        def fake_convert(xlsx_path, output_dir, profile_dir):
            path = Path(output_dir) / 'task-instruction.pdf'
            path.write_bytes(b'%PDF-1.4 task instruction')
            return path

        convert.side_effect = fake_convert
        response = self.client.post(
            f'/api/task/{self.task.id}/generate-instruction/')
        self.assertEqual(response.status_code, 200, response.content)
        pdf = response.json()['pdf']
        self.assertTrue(pdf['generated'], pdf)
        self.assertEqual(
            pdf['filename'], '生产任务单技术说明-CN2026TI001.pdf')
        self.assertIn('生产任务单技术说明/', pdf['relative_path'])
        self.assertTrue(os.path.isfile(os.path.join(
            self.tmp_root, pdf['relative_path'])))
        self.assertTrue(ProjectDocument.objects.filter(
            relative_path=pdf['relative_path'], is_delete=False).exists())

    @mock.patch('api.core.task_instruction_pdf._convert_to_pdf')
    def test_delete_task_removes_generated_pdf(self, convert):
        def fake_convert(xlsx_path, output_dir, profile_dir):
            path = Path(output_dir) / 'task-instruction.pdf'
            path.write_bytes(b'%PDF-1.4 task instruction')
            return path

        convert.side_effect = fake_convert
        response = self.client.post(
            f'/api/task/{self.task.id}/generate-instruction/')
        pdf = response.json()['pdf']
        path = os.path.join(self.tmp_root, pdf['relative_path'])
        self.assertTrue(os.path.isfile(path))

        response = self.client.delete(f'/api/task/{self.task.id}/')
        self.assertEqual(response.status_code, 204, response.content)
        self.assertFalse(os.path.exists(path))
        self.assertFalse(ProjectDocument.objects.filter(
            relative_path=pdf['relative_path'], is_delete=False).exists())

    @mock.patch('api.core.task_instruction_pdf._convert_to_pdf')
    def test_delete_task_keeps_pdf_until_last_task_removed(self, convert):
        def fake_convert(xlsx_path, output_dir, profile_dir):
            path = Path(output_dir) / 'task-instruction.pdf'
            path.write_bytes(b'%PDF-1.4 task instruction')
            return path

        convert.side_effect = fake_convert
        other_task = models.ProductionTask.objects.create(
            contract=self.plan, date=datetime.date(2026, 1, 21),
            productcategory=self.category, product='TI-500', quantity=1,
            production_man=self.user)
        response = self.client.post(
            f'/api/task/{self.task.id}/generate-instruction/')
        pdf = response.json()['pdf']
        path = os.path.join(self.tmp_root, pdf['relative_path'])
        self.assertTrue(os.path.isfile(path))

        response = self.client.delete(f'/api/task/{self.task.id}/')
        self.assertEqual(response.status_code, 204, response.content)
        self.assertTrue(os.path.isfile(path))

        response = self.client.delete(f'/api/task/{other_task.id}/')
        self.assertEqual(response.status_code, 204, response.content)
        self.assertFalse(os.path.exists(path))

    @mock.patch('api.core.task_instruction_pdf._convert_to_pdf')
    def test_multi_product_contract_adds_product_model_to_filename(self, convert):
        def fake_convert(xlsx_path, output_dir, profile_dir):
            path = Path(output_dir) / 'task-instruction.pdf'
            path.write_bytes(b'%PDF-1.4 task instruction')
            return path

        convert.side_effect = fake_convert
        other_product = models.Product.objects.create(
            productcategory=self.category, model='TI-800',
            warehouse=self.product.warehouse)
        models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=other_product, quantity=1, production_man=self.user,
            configuration='第二产品', effective_date=datetime.date(2026, 1, 10),
            delivery_date=datetime.date(2026, 2, 15))

        response = self.client.post(
            f'/api/task/{self.task.id}/generate-instruction/')
        self.assertEqual(response.status_code, 200, response.content)
        pdf = response.json()['pdf']
        self.assertTrue(pdf['generated'], pdf)
        self.assertEqual(
            pdf['filename'],
            '生产任务单技术说明-CN2026TI001-TI-500.pdf')

    @mock.patch('api.core.task_instruction_pdf._convert_to_pdf')
    def test_generate_failure_returns_error_without_raising(self, convert):
        convert.side_effect = RuntimeError('LibreOffice 测试失败')
        response = self.client.post(
            f'/api/task/{self.task.id}/generate-instruction/')
        self.assertEqual(response.status_code, 200, response.content)
        pdf = response.json()['pdf']
        self.assertFalse(pdf['generated'])
        self.assertIn('LibreOffice 测试失败', pdf['error'])

    def test_reserve_batch_without_contract_returns_clear_message(self):
        reserve = models.ReserveBatch.objects.create(code='B2026TI001')
        plan = models.Plan.objects.create(
            reserve_batch=reserve, productcategory=self.plan.productcategory,
            product=self.plan.product, quantity=1, production_man=self.user,
            configuration='备用计划', effective_date='2026-01-10',
            delivery_date='2026-02-15')
        task = models.ProductionTask.objects.create(
            contract=plan, date=datetime.date(2026, 1, 20),
            productcategory=plan.productcategory, product='TI-500',
            quantity=1, production_man=self.user)

        response = self.client.post(
            f'/api/task/{task.id}/generate-instruction/')
        self.assertEqual(response.status_code, 400)
        self.assertIn('备用编号', response.json()['detail'])

    @mock.patch('api.core.task_instruction_pdf._convert_to_pdf')
    def test_generator_returns_error_when_conversion_fails(self, convert):
        convert.side_effect = RuntimeError('转换失败')
        result = generate_contract_task_instruction_pdf(
            self.contract, task=self.task, user=self.user)
        self.assertFalse(result.generated)
        self.assertIn('转换失败', result.error)

    def test_task_list_returns_plan_display_fields(self):
        response = self.client.get('/api/task/')
        self.assertEqual(response.status_code, 200, response.content)
        row = response.json()['results'][0]
        self.assertEqual(row['plan_number'], 'CN2026TI001')
        self.assertEqual(row['customer_id'], self.customer.id)
        self.assertEqual(row['customer_name'], '任务单技术说明客户')
        self.assertEqual(row['plan_productcategory_name'], '感应加热电源')
        self.assertEqual(row['plan_product_model'], 'TI-500')
        self.assertEqual(row['plan_quantity'], 2)
        self.assertEqual(row['tasked_quantity'], 1)
        self.assertEqual(row['remaining_quantity'], 1)
        self.assertEqual(row['unit_display'], '台')
        self.assertEqual(row['plan_status'], 1)
        self.assertEqual(row['plan_status_display'], '待排产')
        self.assertEqual(
            row['project_parameters']['cabinet_color_display'], 'RAL7045-灰')
        self.assertEqual(row['power_model_info']['rated_power'], '500kW')
        self.assertIn('01 · 标准', row['industry_attachment_display'])

    def test_task_export_uses_customer_code(self):
        response = self.client.get('/api/task/export/')
        self.assertEqual(response.status_code, 200, response.content)
        sheet = load_workbook(BytesIO(response.content)).active
        headers = [cell.value for cell in sheet[1]]
        customer_column = headers.index('客户编号') + 1
        self.assertEqual(
            sheet.cell(row=2, column=customer_column).value,
            f'#{self.customer.id}')
