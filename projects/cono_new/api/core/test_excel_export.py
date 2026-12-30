from io import BytesIO

from openpyxl import load_workbook
from rest_framework.test import APITestCase

from cono import models as cono_models


class ExcelExportInjectionTests(APITestCase):
    def setUp(self):
        department = cono_models.Department.objects.create(title='导出安全测试部')
        self.user = cono_models.User.objects.create(
            username='excel_export_admin', password='x', role='admin',
            id_number='110101199001019999', phone='13800009999',
            address='测试地址', department=department, create_date='2026-01-01')
        customer = cono_models.Customer.objects.create(
            company_name='=HYPERLINK("http://evil","x")', saler=self.user)
        cono_models.Contract.objects.create(
            order_number=1, date='2026-01-01', customer=customer,
            contract_number='INJ001', total_price=100)
        self.client.force_authenticate(self.user)

    def test_contract_export_escapes_formula_in_customer_name(self):
        response = self.client.get('/api/contract/export/')
        self.assertEqual(response.status_code, 200, response.content)

        sheet = load_workbook(BytesIO(response.content)).active
        headers = [cell.value for cell in sheet[1]]
        values = [cell.value for cell in sheet[2]]
        customer_name = values[headers.index('客户名称')]
        self.assertTrue(customer_name.startswith("'="), customer_name)
