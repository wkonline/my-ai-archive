import datetime
from decimal import Decimal
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

from openpyxl import load_workbook
from rest_framework.test import APITestCase

from cono import models
from api.core.pdf_fonts import SIMSUN_FONT_NAME
from api.core.quotation_pdf import (
    SHEET_NAME,
    TEMPLATE_PATH,
    _fill_workbook,
)


class QuotationTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='报价单测试部')
        self.user = models.User.objects.create(
            username='quotation_tester', password='x', role='admin',
            id_number='110101199001017777', phone='13800007777',
            address='测试地址', department=department, create_date='2026-01-01')
        self.customer = models.Customer.objects.create(
            company_name='报价单测试客户', phone='13800007777', address='测试地址')
        warehouse = models.Warehouse.objects.create(
            name='报价单测试仓库', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='电源主控板')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='CN-BLZK-V3.1.2',
            warehouse=warehouse)
        self.product_2 = models.Product.objects.create(
            productcategory=self.category, model='CN-GYBH-V3.0',
            warehouse=warehouse)
        self.quotation = models.Quotation.objects.create(
            date=datetime.date(2026, 12, 22),
            customer=self.customer,
            total_amount=Decimal('13000.00'),
        )
        self.item_1 = models.QuotationItem.objects.create(
            quotation=self.quotation,
            productcategory=self.category,
            product=self.product,
            service_type='sale',
            quantity=2,
            unit_price=Decimal('5000.00'),
            amount=Decimal('10000.00'),
        )
        self.item_2 = models.QuotationItem.objects.create(
            quotation=self.quotation,
            productcategory=self.category,
            product=self.product_2,
            service_type='repair',
            quantity=1,
            unit_price=Decimal('3000.00'),
            amount=Decimal('3000.00'),
            remark='加急',
        )
        self.client.force_authenticate(self.user)

    def test_create_quotation_with_items(self):
        response = self.client.post('/api/quotation/', {
            'date': '2026-12-23',
            'customer': self.customer.id,
            'items': [{
                'productcategory': self.category.id,
                'product': self.product.id,
                'service_type': 'repair',
                'quantity': 2,
                'unit_price': '4500.00',
                'remark': '测试备注',
            }],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data['customer_name'], '报价单测试客户')
        self.assertEqual(Decimal(data['total_amount']), Decimal('9000.00'))
        self.assertEqual(data['item_count'], 1)
        self.assertEqual(data['items'][0]['service_type_display'], '维修服务')
        self.assertEqual(data['items'][0]['unit'], 'Pic')
        self.assertEqual(data['items'][0]['remark'], '测试备注')

    def test_update_quotation_replaces_items(self):
        response = self.client.put(f'/api/quotation/{self.quotation.id}/', {
            'date': '2026-12-24',
            'customer': self.customer.id,
            'items': [{
                'productcategory': self.category.id,
                'product': self.product_2.id,
                'service_type': 'sale',
                'quantity': 3,
                'unit_price': '1000.00',
            }],
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        response_data = response.json()
        self.assertEqual(response_data['item_count'], 1)
        self.assertEqual(response_data['items'][0]['product'], self.product_2.id)
        self.quotation.refresh_from_db()
        self.assertEqual(self.quotation.total_amount, Decimal('3000.00'))
        items = list(self.quotation.items.all())
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].product_id, self.product_2.id)
        self.assertEqual(items[0].amount, Decimal('3000.00'))

    def test_fill_workbook_fills_customer_items_and_total(self):
        workbook = load_workbook(TEMPLATE_PATH)
        try:
            sheet = workbook[SHEET_NAME]
            _fill_workbook(sheet, self.quotation, [self.item_1, self.item_2])
            self.assertEqual(sheet['A4'].value, '报价单测试客户')
            self.assertEqual(sheet['C7'].value, '型号及规格（单位）')
            self.assertEqual(sheet['D7'].value, '数量')
            self.assertEqual(sheet['A8'].value, 1)
            self.assertEqual(sheet['B8'].value, '电源主控板')
            self.assertEqual(sheet['C8'].value, 'CN-BLZK-V3.1.2（Pic）')
            self.assertEqual(sheet['D8'].value, 2)
            self.assertEqual(sheet['E8'].value, Decimal('5000.00'))
            self.assertEqual(sheet['F8'].value, Decimal('10000.00'))
            self.assertEqual(sheet['G8'].value, '销售服务')
            self.assertEqual(sheet['G9'].value, '维修服务；加急')
            self.assertEqual(sheet['F10'].value, '=SUM(F8:F9)')
            self.assertEqual(sheet['C11'].value, '=F10')
            self.assertEqual(sheet['A15'].value, datetime.date(2026, 12, 22))
            merged = {str(cell_range) for cell_range in sheet.merged_cells.ranges}
            self.assertIn('A11:B11', merged)
            self.assertIn('C11:G11', merged)
            self.assertIn('A15:G15', merged)
            self.assertTrue(all(
                cell.font.name == SIMSUN_FONT_NAME
                for row in sheet.iter_rows()
                for cell in row
                if cell.__class__.__name__ != 'MergedCell'
            ))
        finally:
            workbook.close()

    def test_fill_workbook_inserts_rows_for_more_than_four_items(self):
        workbook = load_workbook(TEMPLATE_PATH)
        try:
            sheet = workbook[SHEET_NAME]
            items = [
                models.QuotationItem(
                    quotation=self.quotation,
                    productcategory=self.category,
                    product=self.product,
                    service_type='sale',
                    quantity=1,
                    unit_price=Decimal('100.00'),
                    amount=Decimal('100.00'),
                )
                for _ in range(6)
            ]
            _fill_workbook(sheet, self.quotation, items)
            self.assertEqual(sheet['A13'].value, 6)
            self.assertEqual(sheet['F14'].value, '=SUM(F8:F13)')
            self.assertEqual(sheet['C15'].value, '=F14')
            self.assertEqual(sheet['A19'].value, datetime.date(2026, 12, 22))
            merged = {str(cell_range) for cell_range in sheet.merged_cells.ranges}
            self.assertIn('A15:B15', merged)
            self.assertIn('C15:G15', merged)
            self.assertIn('A19:G19', merged)
            for row in range(8, 14):
                self.assertFalse(sheet.cell(row=row, column=7).font.bold)
        finally:
            workbook.close()

    @mock.patch('api.core.quotation_pdf._convert_to_pdf')
    def test_pdf_endpoint_returns_pdf(self, convert):
        seen = {}

        def fake_convert(xlsx_path, output_dir, profile_dir):
            workbook = load_workbook(xlsx_path)
            try:
                seen['sheets'] = workbook.sheetnames
                seen['fonts'] = {
                    cell.font.name
                    for row in workbook.active.iter_rows()
                    for cell in row
                    if cell.__class__.__name__ != 'MergedCell'
                }
            finally:
                workbook.close()
            path = Path(output_dir) / f'{Path(xlsx_path).stem}.pdf'
            path.write_bytes(b'%PDF-1.4 quotation')
            return path

        convert.side_effect = fake_convert
        response = self.client.get(f'/api/quotation/{self.quotation.id}/pdf/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.content, b'%PDF-1.4 quotation')
        self.assertEqual(seen['sheets'], ['报价单'])
        self.assertEqual(seen['fonts'], {SIMSUN_FONT_NAME})
        disposition = response['Content-Disposition']
        self.assertIn("filename*=UTF-8''", disposition)
        filename = unquote(disposition.split("''", 1)[1])
        self.assertRegex(filename, r'^\d{12}报价单测试客户\.pdf$')
