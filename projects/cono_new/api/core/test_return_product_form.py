import datetime
from io import StringIO
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

from django.core.management import call_command
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APITestCase

from cono import models
from api.core.pdf_fonts import SIMSUN_FONT_NAME
from api.core.return_product_form import (
    TEMPLATE_PATH,
    RepairItem,
    _fill_workbook,
    group_repair_items,
)


class ReturnProductFormTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='返件单测试部')
        self.user = models.User.objects.create(
            username='return_product_tester', password='x', role='admin',
            id_number='110101199001016666', phone='13800006666',
            address='测试地址', department=department, create_date='2026-01-01')
        warehouse = models.Warehouse.objects.create(
            name='返件单测试仓库', address='测试地址')
        self.customer = models.Customer.objects.create(
            company_name='返件单测试客户', phone='13800006666',
            address='测试地址')
        self.other_customer = models.Customer.objects.create(
            company_name='另一个客户', phone='13800007777', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='IGBT驱动板')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='CN-IGQD-4L-V3.1',
            warehouse=warehouse)
        self.service = models.Service.objects.create(
            customer=self.customer, productcategory=self.category,
            product=self.product, service_number='WX20260101001',
            date=datetime.date(2026, 1, 1), repairman=self.user)
        self.other_service = models.Service.objects.create(
            customer=self.other_customer, productcategory=self.category,
            product=self.product, service_number='WX20260101002',
            date=datetime.date(2026, 1, 1), repairman=self.user)
        self.return_product = models.ReturnProduct.objects.create(
            service=self.service,
            date=datetime.date(2026, 1, 2), user=self.user)
        self.return_product_2 = models.ReturnProduct.objects.create(
            service=self.service,
            date=datetime.date(2026, 1, 3), user=self.user)
        self.other_return_product = models.ReturnProduct.objects.create(
            service=self.other_service,
            date=datetime.date(2026, 1, 2), user=self.user)
        self.client.force_authenticate(self.user)

    def test_list_uses_service_customer_not_redundant_customer(self):
        response = self.client.get(
            '/api/return-product/',
            {'page': 1, 'page_size': 50, 'customer_name': '返件单测试客户'})
        self.assertEqual(response.status_code, 200, response.content)
        payload = response.json()
        rows = payload.get('results', payload)
        row = next(item for item in rows if item['id'] == self.return_product.id)
        self.assertEqual(row['customer_name'], '返件单测试客户')
        self.assertEqual(row['customer'], self.customer.id)

        response = self.client.get(
            '/api/return-product/',
            {'page': 1, 'page_size': 50, 'customer_name': '另一个客户'})
        payload = response.json()
        rows = payload.get('results', payload)
        self.assertNotIn(
            self.return_product.id, {item['id'] for item in rows})

    def test_pending_return_lists_skip_services_before_2025(self):
        old_customer = models.Customer.objects.create(
            company_name='2024 未返件客户', phone='13800008881', address='测试地址')
        new_customer = models.Customer.objects.create(
            company_name='2025 待返件客户', phone='13800008882', address='测试地址')
        models.Service.objects.create(
            customer=old_customer, productcategory=self.category,
            product=self.product, service_number='WX20241231001',
            date=datetime.date(2024, 12, 31), warranty_end=2,
            return_status=1, repairman=self.user)
        models.Service.objects.create(
            customer=new_customer, productcategory=self.category,
            product=self.product, service_number='WX20250101001',
            date=datetime.date(2025, 1, 1), warranty_end=2,
            return_status=1, repairman=self.user)

        response = self.client.get('/api/return-product/customers/')
        self.assertEqual(response.status_code, 200, response.content)
        names = {row['company_name'] for row in response.json()}
        self.assertNotIn(old_customer.company_name, names)
        self.assertIn(new_customer.company_name, names)

        response = self.client.get(
            '/api/return-product/services/', {'customer_id': old_customer.id})
        self.assertEqual(response.json(), [])

        response = self.client.get(
            '/api/return-product/services/', {'customer_id': new_customer.id})
        self.assertEqual(
            [row['service_number'] for row in response.json()],
            ['WX20250101001'])

    def test_mark_legacy_unreturned_services_command(self):
        old_service = models.Service.objects.create(
            customer=self.customer, productcategory=self.category,
            product=self.product, service_number='WX20240601001',
            date=datetime.date(2024, 6, 1), warranty_end=2,
            return_status=1, repairman=self.user)
        new_service = models.Service.objects.create(
            customer=self.customer, productcategory=self.category,
            product=self.product, service_number='WX20250601001',
            date=datetime.date(2025, 6, 1), warranty_end=2,
            return_status=1, repairman=self.user)

        call_command(
            'mark_legacy_unreturned_services_returned', stdout=StringIO())
        old_service.refresh_from_db()
        self.assertEqual(old_service.return_status, 1)

        call_command(
            'mark_legacy_unreturned_services_returned', '--apply',
            stdout=StringIO())
        old_service.refresh_from_db()
        new_service.refresh_from_db()
        self.assertEqual(old_service.return_status, 2)
        self.assertIn('2025-01-01 前未返件历史数据，标记已返',
                      old_service.description)
        self.assertEqual(new_service.return_status, 1)

    def test_group_repair_items_uses_service_received_date(self):
        items = group_repair_items([self.return_product, self.return_product_2])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].quantity, 2)
        # 返件登记时间分别是 1/2、1/3，但返件单收件时间必须取售后服务的接收日期 1/1
        self.assertEqual(items[0].received_date, datetime.date(2026, 1, 1))

    def test_fill_workbook_merges_quantity_and_moves_total_row(self):
        workbook = load_workbook(TEMPLATE_PATH)
        try:
            _fill_workbook(
                workbook.active, '返件单测试客户',
                [RepairItem('IGBT驱动板', 'CN-IGQD-4L-V3.1', 2,
                            datetime.date(2026, 1, 3))])
            sheet = workbook.active
            self.assertEqual(sheet['A4'].value, '客户名称：返件单测试客户')
            self.assertIsNone(sheet['A5'].value)
            self.assertEqual(sheet['A6'].value, 1)
            self.assertEqual(sheet['B6'].value, 'IGBT驱动板')
            self.assertEqual(sheet['C6'].value, 'CN-IGQD-4L-V3.1')
            self.assertEqual(sheet['D6'].value, 2)
            self.assertEqual(sheet['A7'].value, '合计')
            self.assertEqual(sheet['D7'].value, '=SUM(D6:D6)')
            merged = {str(cell_range) for cell_range in sheet.merged_cells.ranges}
            self.assertIn('A7:C7', merged)
            self.assertIn('A8:F8', merged)
            self.assertIn('A11:F11', merged)
            self.assertTrue(all(
                cell.font.name == SIMSUN_FONT_NAME
                for row in sheet.iter_rows()
                for cell in row
                if cell.__class__.__name__ != 'MergedCell'
            ))
        finally:
            workbook.close()

    def test_fill_workbook_inserts_rows_for_more_than_five_items(self):
        workbook = load_workbook(TEMPLATE_PATH)
        try:
            items = [
                RepairItem(f'产品{i}', f'型号{i}', 1)
                for i in range(1, 8)
            ]
            _fill_workbook(workbook.active, '返件单测试客户', items)
            sheet = workbook.active
            self.assertEqual(sheet['A12'].value, 7)
            self.assertEqual(sheet['A13'].value, '合计')
            self.assertEqual(sheet['D13'].value, '=SUM(D6:D12)')
            self.assertEqual(sheet['A17'].value, timezone.localdate())
            merged = {str(cell_range) for cell_range in sheet.merged_cells.ranges}
            self.assertIn('A13:C13', merged)
            self.assertIn('A17:F17', merged)
        finally:
            workbook.close()

    @mock.patch('api.core.return_product_form._convert_to_pdf')
    def test_repair_form_endpoint_returns_pdf(self, convert):
        def fake_convert(xlsx_path, output_dir, profile_dir):
            path = Path(output_dir) / f'{Path(xlsx_path).stem}.pdf'
            path.write_bytes(b'%PDF-1.4 return product form')
            return path

        convert.side_effect = fake_convert
        response = self.client.post(
            '/api/return-product/repair-form/',
            {'ids': [self.return_product.id, self.return_product_2.id]},
            format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.content, b'%PDF-1.4 return product form')
        disposition = response['Content-Disposition']
        self.assertIn("filename*=UTF-8''", disposition)
        filename = unquote(disposition.split("''", 1)[1])
        self.assertRegex(filename, r'^\d{12}返件单测试客户\.pdf$')

    def test_repair_form_rejects_multiple_customers(self):
        response = self.client.post(
            '/api/return-product/repair-form/',
            {'ids': [self.return_product.id, self.other_return_product.id]},
            format='json')
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()['detail'], '请选择同一客户的返件记录')

    def test_create_and_list_return_product_with_remark(self):
        response = self.client.post(
            '/api/return-product/',
            {
                'customer': self.customer.id,
                'service': self.service.id,
                'date': '2026-01-04',
                'remark': '客户要求加急寄回',
            },
            format='json')
        self.assertEqual(response.status_code, 201, response.content)
        created_id = response.json()['id']
        self.assertEqual(response.json()['remark'], '客户要求加急寄回')

        response = self.client.get('/api/return-product/', {'page': 1, 'page_size': 50})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        row = next(item for item in rows if item['id'] == created_id)
        self.assertEqual(row['remark'], '客户要求加急寄回')

    def test_batch_create_return_products_with_remark(self):
        response = self.client.post(
            '/api/return-product/batch/',
            {
                'customer': self.customer.id,
                'date': '2026-01-04',
                'remark': '批量返件备注',
                'service_ids': [self.service.id],
            },
            format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(models.ReturnProduct.objects.filter(
            service=self.service, remark='批量返件备注').exists())
