import datetime
from decimal import Decimal
from io import BytesIO

from django.test import Client, TestCase
from openpyxl import load_workbook

from cono import models


class InvoiceExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='发票导出测试部')
        cls.user = models.User.objects.create(
            username='invoice_export_admin', password='x', role='admin',
            id_number='110101199001016666', phone='13800006666',
            address='测试地址', department=department, create_date='2026-01-01')
        cls.customer = models.Customer.objects.create(
            company_name='发票导出测试客户', saler=cls.user)
        cls.contract = models.Contract.objects.create(
            order_number=1, date=datetime.date(2026, 12, 1),
            customer=cls.customer, contract_number='INV-EXPORT-1',
            quantity=1, total_price=Decimal('1000.00'))
        models.Invoice.objects.create(
            date=datetime.date(2026, 12, 10), contract=cls.contract,
            invoice_number='INV-EXPORT-001', amount=Decimal('400.00'),
            invoice_man=cls.user)

    def setUp(self):
        self.client = Client()
        session = self.client.session
        session['info'] = {
            'id': self.user.id,
            'username': self.user.username,
            'role': self.user.role,
        }
        session.save()

    def test_export_respects_filters_and_columns(self):
        response = self.client.get(
            '/invoice/download_excel/', {'keyword': 'INV-EXPORT-001'})
        self.assertEqual(response.status_code, 200)
        self.assertIn(
            'attachment; filename="invoice_data_',
            response['Content-Disposition'])

        sheet = load_workbook(BytesIO(response.content)).active
        self.assertEqual(
            [cell.value for cell in sheet[1]],
            ['序号', '客户名称', '合同号码', '开票金额',
             '剩余未开发票', '开票日期', '发票号', '开票人'])
        self.assertEqual(sheet.max_row, 2)
        row = [cell.value for cell in sheet[2]]
        self.assertEqual(row[1], '发票导出测试客户')
        self.assertEqual(row[2], 'INV-EXPORT-1')
        self.assertEqual(float(row[3]), 400)
        self.assertEqual(float(row[4]), 600)
        self.assertEqual(row[6], 'INV-EXPORT-001')

    def test_list_shows_download_button(self):
        response = self.client.get('/invoice/list/', {'keyword': 'INV-EXPORT-001'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '数据下载')
        self.assertContains(response, '/invoice/download_excel/?keyword=INV-EXPORT-001')
