import datetime
import os
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from django.test import override_settings
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from cono import models
from api.core.pdf_fonts import SIMSUN_FONT_NAME
from api.core.models import ProjectDocument, ProjectNameplate
from api.core.project_files import PACKING_FOLDER, contract_folder


class PackingPdfTests(APITestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix='cono-packing-')
        self.root_override = override_settings(PROJECT_FILES_ROOT=self.tmp_root)
        self.root_override.enable()
        department = models.Department.objects.create(title='计划部')
        self.user = models.User.objects.create(
            username='王魁', password='x', role='admin',
            id_number='110101199001016666', phone='13800006666',
            address='测试地址', department=department, create_date='2026-01-01')
        warehouse = models.Warehouse.objects.create(
            name='装箱测试仓库', address='测试地址')
        self.customer = models.Customer.objects.create(
            company_name='装箱测试客户', phone='13800006666', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='感应加热电源')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='PK-500', warehouse=warehouse)
        self.contract = models.Contract.objects.create(
            order_number=88, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='CN2026PK001',
            quantity=2, total_price=1000)
        self.plan = models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=self.product, quantity=2, production_man=self.user,
            configuration='装箱测试', effective_date='2026-01-10',
            delivery_date='2026-02-15')
        self.parameter = models.PlanProjectParameter.objects.create(
            contract=self.contract, cable_set_count=1)
        models.PlanCable.objects.create(
            parameter=self.parameter, cable_type='load',
            specification='RYJVS-33*2*1.5', length=5, count=3, remark='')
        models.PlanCable.objects.create(
            parameter=self.parameter, cable_type='feedback',
            specification='RVVS-2*1.5', length=6, count=2, remark='加长')
        self.nameplate = ProjectNameplate.objects.create(
            plan=self.plan, content='PK-500 铭牌', order_number='88',
            factory_date=datetime.date(2026, 3, 1))
        self.client.force_authenticate(self.user)

    def tearDown(self):
        self.root_override.disable()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _base(self):
        return os.path.join(self.tmp_root, contract_folder(self.contract))

    def _fake_convert(self, captured):
        def fake(xlsx_path, output_dir, profile_dir):
            captured.append(load_workbook(xlsx_path))
            path = Path(output_dir) / 'packing.pdf'
            path.write_bytes(b'%PDF-1.4 packing')
            return path
        return fake

    @mock.patch('api.core.packing_pdf._convert_to_pdf')
    def test_accessory_packing_generates_only_packing(self, convert):
        captured = []
        convert.side_effect = self._fake_convert(captured)
        response = self.client.post(
            f'/api/project-nameplate/{self.nameplate.id}/'
            'generate-accessory-packing/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertTrue(data['packing']['generated'], data)
        self.assertNotIn('task', data)
        self.assertEqual(len(captured), 1)

        packing_path = os.path.join(
            self._base(), PACKING_FOLDER,
            f"附件装箱清单-{self.contract.contract_number}.pdf")
        task_path = os.path.join(
            self._base(), '生产任务单技术说明',
            f"附件生产任务单-{self.contract.contract_number}.pdf")
        self.assertTrue(os.path.isfile(packing_path))
        self.assertFalse(os.path.exists(task_path))
        self.assertTrue(ProjectDocument.objects.filter(
            relative_path=data['packing']['relative_path'],
            is_delete=False).exists())

        packing = captured[0].active
        self.assertEqual(packing['B5'].value, 'CN2026PK001')
        self.assertIsNone(packing['E4'].value)
        self.assertIsNone(packing['F4'].value)
        self.assertEqual(packing['E5'].value, '日期：')
        self.assertEqual(packing['F5'].value.date(), datetime.date.today())
        self.assertEqual(packing['D6'].value, '数量')
        self.assertEqual(packing['E6'].value, '单位')
        self.assertEqual(packing['B7'].value, '负载线')
        self.assertEqual(packing['C7'].value, 'RYJVS-33*2*1.5（5米）')
        self.assertEqual(packing['D7'].value, 3)
        self.assertEqual(packing['E7'].value, '根')
        self.assertEqual(packing['B8'].value, '反馈线')
        self.assertEqual(packing['C8'].value, 'RVVS-2*1.5（6米）')
        self.assertEqual(packing['D8'].value, 2)
        self.assertEqual(packing['F8'].value, '加长')
        self.assertIsNone(packing['B9'].value)
        self.assertEqual(packing['D13'].value, '=SUM(D7:D12)')
        self.assertEqual(packing['A14'].value, '制单：王魁')
        self.assertTrue(all(
            cell.font.name == SIMSUN_FONT_NAME
            for row in packing.iter_rows()
            for cell in row
            if cell.__class__.__name__ != 'MergedCell'
        ))

    @mock.patch('api.core.packing_pdf._convert_to_pdf')
    def test_accessory_task_generates_separate_pdf(self, convert):
        captured = []
        convert.side_effect = self._fake_convert(captured)
        response = self.client.post(
            f'/api/project-nameplate/{self.nameplate.id}/'
            'generate-accessory-task/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertTrue(data['task']['generated'], data)
        self.assertNotIn('packing', data)
        self.assertEqual(len(captured), 1)

        packing_path = os.path.join(
            self._base(), PACKING_FOLDER,
            f"附件装箱清单-{self.contract.contract_number}.pdf")
        task_path = os.path.join(
            self._base(), '生产任务单技术说明',
            f"附件生产任务单-{self.contract.contract_number}.pdf")
        self.assertFalse(os.path.exists(packing_path))
        self.assertTrue(os.path.isfile(task_path))
        self.assertTrue(ProjectDocument.objects.filter(
            relative_path=data['task']['relative_path'],
            is_delete=False).exists())

        task = captured[0].active
        self.assertEqual(task['E4'].value, '日期：')
        self.assertEqual(task['F4'].value.date(), datetime.date.today())
        self.assertEqual(
            task['F5'].value.date(),
            datetime.date.today() + datetime.timedelta(days=2))
        self.assertEqual(task['E5'].value, '交期：')
        self.assertEqual(task['C7'].value, 'RYJVS-33*2*1.5（5米）')
        self.assertEqual(task['A14'].value, '部门：计划部')
        self.assertEqual(task['C14'].value, '制单人：王魁')
        self.assertEqual(task['E14'].value, '生产部：王国栋')

    @mock.patch('api.core.packing_pdf._convert_to_pdf')
    def test_task_view_generates_accessory_task(self, convert):
        task = models.ProductionTask.objects.create(
            contract=self.plan, date=datetime.date(2026, 3, 1),
            productcategory=self.category.name, product=self.product.model,
            quantity=1, production_man=self.user)
        captured = []
        convert.side_effect = self._fake_convert(captured)
        response = self.client.post(
            f'/api/task/{task.id}/generate-accessory-task/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertTrue(data['pdf']['generated'], data)
        task_path = os.path.join(
            self._base(), '生产任务单技术说明',
            f"附件生产任务单-{self.contract.contract_number}.pdf")
        self.assertTrue(os.path.isfile(task_path))
        self.assertTrue(ProjectDocument.objects.filter(
            relative_path=data['pdf']['relative_path'],
            is_delete=False).exists())
        self.assertEqual(captured[0].active['A14'].value, '部门：计划部')

    @mock.patch('api.core.packing_pdf._convert_to_pdf')
    def test_accessory_documents_require_cables(self, convert):
        self.parameter.cables.all().delete()
        captured = []
        convert.side_effect = self._fake_convert(captured)

        response = self.client.post(
            f'/api/project-nameplate/{self.nameplate.id}/'
            'generate-accessory-packing/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertFalse(data['packing']['generated'])
        self.assertEqual(data['packing']['error'], '请补充附件信息后再重试')

        response = self.client.post(
            f'/api/project-nameplate/{self.nameplate.id}/'
            'generate-accessory-task/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertFalse(data['task']['generated'])
        self.assertEqual(data['task']['error'], '请补充附件信息后再重试')

        self.assertFalse(captured)
        self.assertFalse(ProjectDocument.objects.filter(is_delete=False).exists())

    @mock.patch('api.core.packing_pdf._convert_to_pdf')
    def test_accessory_packing_inserts_rows_for_many_cables(self, convert):
        for index in range(6):
            models.PlanCable.objects.create(
                parameter=self.parameter, cable_type='communication',
                specification=f'{index + 1}米', length=index + 1,
                count=1, remark='')
        captured = []
        convert.side_effect = self._fake_convert(captured)
        response = self.client.post(
            f'/api/project-nameplate/{self.nameplate.id}/'
            'generate-accessory-packing/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()['packing']['generated'])

        packing = captured[0].active
        self.assertEqual(packing['A14'].value, 8)
        self.assertEqual(packing['A15'].value, '合计')
        self.assertEqual(packing['D15'].value, '=SUM(D7:D14)')
        self.assertIn('$A$1:$F$19', packing.print_area)

    @mock.patch('api.core.packing_pdf._convert_to_pdf')
    def test_power_packing_lists_all_contract_products(self, convert):
        other_product = models.Product.objects.create(
            productcategory=self.category, model='PK-800',
            warehouse=self.product.warehouse)
        models.Plan.objects.create(
            contract=self.contract, productcategory=self.category,
            product=other_product, quantity=1, production_man=self.user,
            configuration='第二产品', effective_date='2026-01-10',
            delivery_date='2026-02-15')
        self.nameplate.order_number = '2026123456'
        self.nameplate.save(update_fields=['order_number'])
        captured = []
        convert.side_effect = self._fake_convert(captured)
        response = self.client.post(
            f'/api/project-nameplate/{self.nameplate.id}/'
            'generate-power-packing/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertTrue(data['packing']['generated'], data)
        path = os.path.join(
            self._base(), PACKING_FOLDER,
            f"电源装箱清单-{self.contract.contract_number}.pdf")
        self.assertTrue(os.path.isfile(path))
        self.assertTrue(ProjectDocument.objects.filter(
            relative_path=data['packing']['relative_path'],
            is_delete=False).exists())

        sheet = captured[0].active
        self.assertEqual(sheet['B5'].value, 'CN2026PK001')
        self.assertEqual(sheet['F5'].value, '2026123456')
        self.assertEqual(sheet['C14'].value, 'PK-500')
        self.assertEqual(sheet['D14'].value, 2)
        self.assertEqual(sheet['E14'].value, '台')
        self.assertEqual(sheet['C15'].value, 'PK-800')
        self.assertEqual(sheet['D15'].value, 1)
        company_row = next(
            row for row in range(14, sheet.max_row + 1)
            if sheet.cell(row=row, column=1).value == '洛阳科诺工业设备有限公司')
        self.assertEqual(company_row, 18)
        self.assertEqual(
            sheet.cell(row=company_row + 1, column=1).value.date(),
            datetime.date.today())

    @mock.patch('api.core.packing_pdf._convert_to_pdf')
    def test_power_packing_inserts_rows_for_many_products(self, convert):
        for index in range(6):
            product = models.Product.objects.create(
                productcategory=self.category, model=f'PK-8{index:02d}',
                warehouse=self.product.warehouse)
            models.Plan.objects.create(
                contract=self.contract, productcategory=self.category,
                product=product, quantity=1, production_man=self.user,
                configuration='批量产品', effective_date='2026-01-10',
                delivery_date='2026-02-15')
        captured = []
        convert.side_effect = self._fake_convert(captured)
        response = self.client.post(
            f'/api/project-nameplate/{self.nameplate.id}/'
            'generate-power-packing/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()['packing']['generated'])
        sheet = captured[0].active
        self.assertEqual(sheet['C20'].value, 'PK-805')
        self.assertEqual(sheet['A21'].value, '洛阳科诺工业设备有限公司')
        self.assertEqual(sheet['A22'].value.date(), datetime.date.today())
        self.assertIn('$A$1:$F$22', sheet.print_area)

    def test_packing_without_contract_returns_clear_error(self):
        reserve = models.ReserveBatch.objects.create(code='B2026PK001')
        plan = models.Plan.objects.create(
            reserve_batch=reserve, productcategory=self.category,
            product=self.product, quantity=1, production_man=self.user,
            configuration='备用装箱', effective_date='2026-01-10',
            delivery_date='2026-02-15')
        nameplate = ProjectNameplate.objects.create(plan=plan)
        response = self.client.post(
            f'/api/project-nameplate/{nameplate.id}/'
            'generate-accessory-packing/')
        self.assertEqual(response.status_code, 400)
        self.assertIn('未关联合同', response.json()['detail'])

        response = self.client.post(
            f'/api/project-nameplate/{nameplate.id}/'
            'generate-accessory-task/')
        self.assertEqual(response.status_code, 400)
        self.assertIn('未关联合同', response.json()['detail'])
