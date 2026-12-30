import datetime
from decimal import Decimal
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

from docx import Document
from rest_framework.test import APITestCase

from cono import models
from api.core.sales_contract_pdf import (
    amount_to_chinese_upper,
    build_contract_number,
    sales_manager_code,
)


class SalesContractTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='销售合同测试部')
        self.saler = models.User.objects.create(
            username='王传智', password='x', role='saler',
            id_number='110101199001018881', phone='13800008881',
            address='测试地址', department=department, create_date='2026-01-01')
        self.admin = models.User.objects.create(
            username='sales_contract_admin', password='x', role='admin',
            id_number='110101199001018882', phone='13800008882',
            address='测试地址', department=department, create_date='2026-01-01')
        self.customer = models.Customer.objects.create(
            company_name='合盛泰宇创新科技(大连)有限公司衡水分公司',
            contact_person='张三', phone='0318-1234567', address='衡水市测试路 1 号',
            saler=self.saler, tax_number='91110000TEST', bank_name='测试银行',
            bank_account='622200001111')
        warehouse = models.Warehouse.objects.create(
            name='合同测试仓库', address='测试地址')
        category = models.ProductCategory.objects.create(name='感应加热电源')
        product = models.Product.objects.create(
            productcategory=category, model='CN-TEST-500', warehouse=warehouse)
        self.quotation = models.Quotation.objects.create(
            date=datetime.date(2026, 12, 22), customer=self.customer,
            total_amount=Decimal('13000.00'))
        models.QuotationItem.objects.create(
            quotation=self.quotation, productcategory=category, product=product,
            service_type='sale', quantity=2, unit_price=Decimal('5000.00'),
            amount=Decimal('10000.00'))
        models.QuotationItem.objects.create(
            quotation=self.quotation, productcategory=category, product=product,
            service_type='repair', quantity=1, unit_price=Decimal('3000.00'),
            amount=Decimal('3000.00'), remark='加急')
        self.client.force_authenticate(self.admin)

    def test_manager_code_and_contract_number(self):
        for name, code in (
            ('王传智', 'W'), ('郑朋辉', 'Z'), ('董晓波', 'B')):
            customer = mock.Mock()
            customer.saler.username = name
            self.assertEqual(sales_manager_code(customer), code)
        number = build_contract_number(
            self.customer, datetime.datetime(2026, 8, 21, 10, 6))
        self.assertEqual(number, 'CN2026W0821')

    def test_amount_to_chinese_upper(self):
        self.assertEqual(amount_to_chinese_upper('13000'), '壹万叁仟元整')
        self.assertEqual(amount_to_chinese_upper('10000.50'), '壹万元伍角')

    def test_unknown_sales_manager_returns_400(self):
        self.customer.saler = self.admin
        self.customer.save(update_fields=['saler'])
        response = self.client.get(
            f'/api/quotation/{self.quotation.id}/sales-contract/')
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('王传智', response.json()['detail'])

    @mock.patch('api.core.sales_contract_pdf._convert_to_pdf')
    def test_sales_contract_extends_table_for_more_items(self, convert):
        category = self.quotation.items.first().productcategory
        product = self.quotation.items.first().product
        models.QuotationItem.objects.create(
            quotation=self.quotation, productcategory=category, product=product,
            service_type='sale', quantity=1, unit_price=Decimal('1000.00'),
            amount=Decimal('1000.00'))
        seen = {}

        def fake_convert(docx_path, output_dir, profile_dir):
            document = Document(docx_path)
            seen['rows'] = [
                [cell.text for cell in row.cells]
                for row in document.tables[0].rows
            ]
            path = Path(output_dir) / f'{Path(docx_path).stem}.pdf'
            path.write_bytes(b'%PDF-1.4 sales-contract')
            return path

        convert.side_effect = fake_convert
        response = self.client.get(
            f'/api/quotation/{self.quotation.id}/sales-contract/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(seen['rows']), 5)
        self.assertEqual(seen['rows'][3][4], '1')
        self.assertIn('壹万肆仟元整', seen['rows'][4][0])
        self.assertIn('￥:14000.00', seen['rows'][4][6])

    def test_next_contract_number_endpoint_uses_customer_saler_and_date(self):
        response = self.client.get('/api/contract/next-number/', {
            'customer': self.customer.id, 'date': '2026-08-21',
        })
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['contract_number'], 'CN2026W0821')

    def test_next_contract_number_rejects_unknown_saler(self):
        self.customer.saler = self.admin
        self.customer.save(update_fields=['saler'])
        response = self.client.get('/api/contract/next-number/', {
            'customer': self.customer.id, 'date': '2026-08-21',
        })
        self.assertEqual(response.status_code, 400, response.content)
        self.assertIn('王传智', response.json()['detail'])

    @mock.patch('api.core.sales_contract_pdf._convert_to_pdf')
    def test_sales_contract_endpoint_fills_template_and_returns_pdf(self, convert):
        seen = {}

        def fake_convert(docx_path, output_dir, profile_dir):
            document = Document(docx_path)
            seen['paragraphs'] = [p.text for p in document.paragraphs]
            seen['table'] = [
                [cell.text for cell in row.cells]
                for row in document.tables[0].rows
            ]
            seen['customer'] = [
                cell.text for cell in document.tables[1].rows[0].cells
            ]
            path = Path(output_dir) / f'{Path(docx_path).stem}.pdf'
            path.write_bytes(b'%PDF-1.4 sales-contract')
            return path

        convert.side_effect = fake_convert
        response = self.client.get(
            f'/api/quotation/{self.quotation.id}/sales-contract/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.content, b'%PDF-1.4 sales-contract')
        self.assertRegex(
            seen['paragraphs'][1], r'合同编号：CN\d{4}W\d{4}$')
        self.assertIn('签定时间：', seen['paragraphs'][4])
        self.assertIn('合盛泰宇创新科技(大连)有限公司衡水分公司', seen['paragraphs'][2])
        self.assertNotIn('签定地点', seen['paragraphs'][2])
        clause_4 = next(
            index for index, text in enumerate(seen['paragraphs'])
            if text.startswith('四、'))
        clause_5 = next(
            index for index, text in enumerate(seen['paragraphs'])
            if text.startswith('五、'))
        self.assertTrue(all(
            not text.strip()
            for text in seen['paragraphs'][clause_4 + 1:clause_5]))
        self.assertEqual(seen['table'][1][1], '感应加热电源')
        self.assertEqual(seen['table'][1][2], 'CN-TEST-500')
        self.assertEqual(seen['table'][1][3], '台')
        self.assertEqual(seen['table'][2][7], '维修服务；加急')
        self.assertIn('壹万叁仟元整', seen['table'][3][0])
        self.assertIn('￥:13000.00', seen['table'][3][6])
        self.assertIn('合盛泰宇创新科技(大连)有限公司衡水分公司', seen['customer'][1])
        self.assertIn('委托代理人：张三', seen['customer'][1])
        disposition = response['Content-Disposition']
        filename = unquote(disposition.split("''", 1)[1])
        self.assertRegex(
            filename,
            r'^\d{12}合盛泰宇创新科技\(大连\)有限公司衡水分公司\.pdf$')
