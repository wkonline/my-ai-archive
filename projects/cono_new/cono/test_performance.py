"""老版列表页的性能回归测试。

重点防止两类退化：
1. 图表按月份逐条查询（service/servicedetail 曾经各发 48 条）；
2. 列表模板逐行访问外键或统计方法（contract 列表曾经每行 5 条聚合）。
"""
import datetime
from decimal import Decimal

from django.db import connection
from django.test import Client, TestCase
from django.test.utils import CaptureQueriesContext

from cono import models
from cono.tools.chart_data import monthly_series, monthly_series_by_year


def _make_user(department, username, id_number):
    return models.User.objects.create(
        username=username, password='x', role='admin',
        id_number=id_number, phone='13800000000', address='测试地址',
        department=department, create_date='2024-01-01')


class ChartDataTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='图表测试部')
        user = _make_user(department, 'chart_tester', '110101199001010033')
        customer = models.Customer.objects.create(company_name='图表客户', saler=user)
        models.Contract.objects.create(
            date=datetime.date(2024, 1, 10), customer=customer,
            contract_number='CHART-1', total_price=100)
        models.Contract.objects.create(
            date=datetime.date(2024, 3, 10), customer=customer,
            contract_number='CHART-2', total_price=200)
        models.Contract.objects.create(
            date=datetime.date(2023, 12, 10), customer=customer,
            contract_number='CHART-3', total_price=300)

    def test_monthly_series_uses_one_query(self):
        with self.assertNumQueries(1):
            values = monthly_series(
                models.Contract.objects.all(), 'date', 2024, 'total_price')
        self.assertEqual([float(value) for value in values],
                         [100.0, 0.0, 200.0] + [0.0] * 9)

    def test_monthly_series_by_year_uses_one_query(self):
        with self.assertNumQueries(1):
            rows = monthly_series_by_year(
                models.Contract.objects.all(), 'date', (2023, 2024), 'total_price')
        self.assertEqual(float(rows[0]['values'][11]), 300.0)
        self.assertEqual(float(rows[1]['values'][0]), 100.0)
        self.assertEqual(float(rows[1]['values'][2]), 200.0)


class ContractTotalCacheTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='合同统计测试部')
        user = _make_user(department, 'total_tester', '110101199001010044')
        customer = models.Customer.objects.create(company_name='统计客户', saler=user)
        cls.contract = models.Contract.objects.create(
            date=datetime.date(2024, 1, 10), customer=customer,
            contract_number='TOTAL-1', total_price=1000)
        models.Collection.objects.create(
            customer=customer, contract=cls.contract,
            date=datetime.date(2024, 1, 11), amount=100)
        models.Collection.objects.create(
            customer=customer, contract=cls.contract,
            date=datetime.date(2024, 1, 12), amount=50, is_delete=True)
        models.Invoice.objects.create(
            date=datetime.date(2024, 1, 13), customer=customer,
            contract=cls.contract, invoice_number='TOTAL-I1',
            amount=80, invoice_man=user)

    def test_totals_use_prefetched_cache(self):
        contract = models.Contract.objects.prefetch_related(
            'collection_set', 'invoice_set').get(pk=self.contract.pk)
        with self.assertNumQueries(0):
            self.assertEqual(contract.total_collection(), Decimal('100'))
            self.assertEqual(contract.total_invoice(), Decimal('80'))
            self.assertEqual(contract.outstanding_balance(), Decimal('900'))
            self.assertEqual(float(contract.collection_ratio()), 10.0)


class ListQueryCountTests(TestCase):
    def setUp(self):
        self.department = models.Department.objects.create(title='查询测试部')
        self.user = _make_user(
            self.department, 'query_tester', '110101199001010022')
        self.customer = models.Customer.objects.create(
            company_name='查询测试客户', saler=self.user)
        self.category = models.ProductCategory.objects.create(name='查询测试产品')
        self.warehouse = models.Warehouse.objects.create(
            name='查询测试仓库', address='地址')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='QUERY-1', warehouse=self.warehouse)
        for i in range(3):
            contract = models.Contract.objects.create(
                date=datetime.date.today(), customer=self.customer,
                contract_number='QUERY-C{}'.format(i), total_price=1000)
            plan = models.Plan.objects.create(
                contract=contract, productcategory=self.category, product=self.product,
                quantity=1, production_man=self.user, configuration='x',
                effective_date=datetime.date.today(),
                delivery_date=datetime.date.today())
            models.Collection.objects.create(
                customer=self.customer, contract=contract,
                date=datetime.date.today(), amount=100)
            models.Invoice.objects.create(
                date=datetime.date.today(), customer=self.customer, contract=contract,
                invoice_number='QUERY-I{}'.format(i), amount=100,
                invoice_man=self.user)
            models.ProductDelivery.objects.create(
                customer=self.customer, date=datetime.date.today(), contract=plan,
                productcategory='查询测试产品', product='QUERY-1', quantity=1,
                delivery_man=self.user)
            models.ProductionTask.objects.create(
                contract=plan, date=datetime.date.today(), production_man=self.user,
                productcategory='查询测试产品', product='QUERY-1', quantity=1)
        for i in range(3):
            service = models.Service.objects.create(
                customer=self.customer, productcategory=self.category,
                product=self.product, service_number='QUERY-S{}'.format(i),
                date=datetime.date.today(), repairman=self.user)
            models.ServiceDetail.objects.create(
                customer=self.customer, service=service, productcategory=self.category,
                product=self.product, repairman=self.user, fault_text='x',
                fault_reason='x', repair_method='x',
                repair_date=datetime.date.today())
        models.ProductLabel.objects.create(
            product=self.product, power='1', frequency='1', sup_capacity='1',
            sup_voltage='1', sup_frequency='1', sup_current='1')

        self.client = Client(raise_request_exception=False)
        session = self.client.session
        session['info'] = {
            'id': self.user.id,
            'username': self.user.username,
            'role': self.user.role,
        }
        session.save()

    def test_list_pages_render_without_n_plus_one(self):
        limits = {
            '/contract/list/': 15,
            '/collection/list/': 12,
            '/invoice/list/': 12,
            '/delivery/list/': 10,
            '/service/list/': 12,
            '/servicedetail/list/': 12,
            '/customer/list/': 10,
            '/product/list/': 10,
            '/plan/list/': 10,
            '/return_product/list/': 10,
            '/user/list/': 10,
            '/log/list/': 10,
            '/contract_file/list/': 10,
            '/productlabel/list/': 10,
            '/task/list/': 10,
        }
        for url, limit in limits.items():
            with CaptureQueriesContext(connection) as ctx:
                response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertLessEqual(len(ctx.captured_queries), limit, url)

    def test_chart_pages_render(self):
        for url in ['/chart/list/', '/chart/bar/', '/chart/bar2/',
                    '/chart/pie/', '/chart/line/']:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)

    def test_extra_list_pages_render(self):
        for url in ['/department/list/', '/warehouse/list/',
                    '/contract/product_list/', '/account_vault/list/']:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
