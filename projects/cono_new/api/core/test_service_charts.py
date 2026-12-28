import datetime

from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from cono import models


class ServiceChartTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='售后图表测试部')
        self.user = models.User.objects.create(
            username='service_chart_admin', password='x', role='admin',
            id_number='110101199001019999', phone='13800009999',
            address='测试地址', department=department, create_date='2026-01-01')
        warehouse = models.Warehouse.objects.create(
            name='售后图表仓库', address='测试地址')
        self.customer = models.Customer.objects.create(
            company_name='售后图表客户', phone='13800009999', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='售后图表产品')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='SVC-500', warehouse=warehouse)
        today = datetime.date.today()
        self.service = models.Service.objects.create(
            customer=self.customer, productcategory=self.category,
            product=self.product, service_number='SVC-CHART-1',
            date=today, repairman=self.user)
        self.service_detail = models.ServiceDetail.objects.create(
            customer=self.customer, service=self.service,
            productcategory=self.category, product=self.product,
            repairman=self.user, fault_text='故障', fault_reason='原因',
            repair_method='方法', repair_date=today)
        self.client.force_authenticate(self.user)
        self.month_index = today.month - 1

    def test_service_charts_use_monthly_aggregation(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/service/charts/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(len(data['chart_month_values']), 12)
        self.assertEqual(data['chart_month_values'][self.month_index], 1)
        self.assertEqual(
            data['chart_three_years'][-1]['values'][self.month_index], 1)
        self.assertLessEqual(len(queries), 12)

    def test_service_detail_list_uses_service_customer(self):
        other = models.Customer.objects.create(
            company_name='售后图表其他客户', phone='13800008888',
            address='测试地址')
        self.service_detail.customer = other
        self.service_detail.save(update_fields=['customer'])

        response = self.client.get(
            '/api/servicedetail/',
            {'page': 1, 'page_size': 50, 'customer_name': '售后图表客户'})
        self.assertEqual(response.status_code, 200, response.content)
        payload = response.json()
        rows = payload.get('results', payload)
        row = next(item for item in rows if item['id'] == self.service_detail.id)
        self.assertEqual(row['customer_name'], '售后图表客户')

    def test_service_detail_charts_use_monthly_aggregation(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get('/api/servicedetail/charts/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(len(data['chart_month_values']), 12)
        self.assertEqual(data['chart_month_values'][self.month_index], 1)
        self.assertEqual(
            data['chart_three_years'][-1]['values'][self.month_index], 1)
        self.assertLessEqual(len(queries), 12)
