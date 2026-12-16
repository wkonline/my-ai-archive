import datetime
import os
import shutil
import tempfile
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.test import override_settings
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from cono import models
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
        customer = models.Customer.objects.create(
            company_name='任务单技术说明客户', phone='13800005555',
            address='测试地址')
        category = models.ProductCategory.objects.create(name='感应加热电源')
        product = models.Product.objects.create(
            productcategory=category, model='TI-500', warehouse=warehouse)
        self.contract = models.Contract.objects.create(
            order_number=99, date=datetime.date(2026, 1, 1), customer=customer,
            contract_number='CN2026TI001', quantity=2, total_price=1000)
        self.plan = models.Plan.objects.create(
            contract=self.contract, productcategory=category, product=product,
            quantity=2, production_man=self.user,
            configuration='客户要求线缆加长；柜体颜色按RAL7045',
            effective_date='2026-01-10', delivery_date='2026-02-15')
        self.parameter = models.PlanProjectParameter.objects.create(
            contract=self.contract, cabinet_color='RAL7045-灰',
            air_condition_direction='right', water_port_direction='left',
            display_mode='open', display_device='10inch', cable_set_count=2)
        models.PlanCable.objects.create(
            parameter=self.parameter, cable_type='load',
            specification='RYJVS-33*2*1.5', length=Decimal('12.5'),
            count=2, remark='负载线备注')
        models.PlanCable.objects.create(
            parameter=self.parameter, cable_type='feedback',
            specification='RVVP-2*1.0', length=Decimal('6'),
            count=1, remark='')
        self.task = models.ProductionTask.objects.create(
            contract=self.plan, date=datetime.date(2026, 1, 20),
            productcategory=category, product='TI-500', quantity=1,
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

    def test_fill_workbook_contains_header_cables_and_sections(self):
        workbook = self._fill()
        sheet = workbook.active

        self.assertEqual(sheet['D6'].value, '数量')
        self.assertEqual(sheet['E6'].value, '单位')
        self.assertEqual(sheet['B5'].value, 'CN2026TI001')
        self.assertEqual(sheet['E4'].value.date(), datetime.date(2026, 1, 20))
        self.assertEqual(sheet['E5'].value.date(), datetime.date(2026, 2, 15))

        self.assertEqual(sheet['A7'].value, 1)
        self.assertEqual(sheet['B7'].value, '负载线')
        self.assertEqual(sheet['C7'].value, 'RYJVS-33*2*1.5 12.5米')
        self.assertEqual(sheet['D7'].value, 4)
        self.assertEqual(sheet['E7'].value, '根')
        self.assertIn('负载线备注', sheet['F7'].value)
        self.assertIn('单套2根×2套', sheet['F7'].value)

        self.assertEqual(sheet['A13'].value, '合计')
        self.assertEqual(sheet['D13'].value, '=SUM(D7:D12)')
        self.assertIn('配置信息', sheet['A15'].value)
        self.assertIn('额定功率：500kW', sheet['A15'].value)
        self.assertIn('项目参数', sheet['A16'].value)
        self.assertIn('柜体颜色：RAL7045-灰', sheet['A16'].value)
        self.assertIn('备注：', sheet['A17'].value)
        self.assertIn('客户要求线缆加长', sheet['A17'].value)
        self.assertIn('制单人：task_instruction_user', sheet['C14'].value)

    def test_more_than_six_cables_inserts_rows_and_moves_sections(self):
        for index in range(6):
            models.PlanCable.objects.create(
                parameter=self.parameter, cable_type='communication',
                specification=f'RVVP-{index}', length=Decimal('8'),
                count=1, remark='')

        workbook = self._fill()
        sheet = workbook.active

        self.assertEqual(sheet['B14'].value, '通讯线')
        self.assertEqual(sheet['A15'].value, '合计')
        self.assertEqual(sheet['D15'].value, '=SUM(D7:D14)')
        self.assertIn('配置信息', sheet['A17'].value)
        self.assertIn('项目参数', sheet['A18'].value)
        self.assertIn('备注：', sheet['A19'].value)
        merged = {str(item) for item in sheet.merged_cells.ranges}
        self.assertIn('A17:F17', merged)
        self.assertIn('A18:F18', merged)
        self.assertIn('A19:F19', merged)

    def test_no_cables_still_generates_sections(self):
        self.parameter.cables.all().delete()
        workbook = self._fill()
        sheet = workbook.active
        self.assertEqual(sheet['A13'].value, '合计')
        self.assertEqual(sheet['D13'].value, '=SUM(D7:D12)')
        self.assertIn('配置信息', sheet['A15'].value)
        self.assertIn('项目参数', sheet['A16'].value)
        self.assertIn('备注：', sheet['A17'].value)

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
