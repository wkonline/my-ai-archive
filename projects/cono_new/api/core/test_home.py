import datetime
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APITestCase

from api.core.models import ProjectDocument, ProjectNameplate
from cono import models


class HomeNewBusinessSectionsTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='首页测试部')
        cls.user = models.User.objects.create(
            username='home_tester', password='x', role='admin',
            id_number='110101199001012222', phone='13800002222',
            address='测试地址', department=department, create_date='2026-01-01')
        cls.customer = models.Customer.objects.create(
            company_name='首页测试客户', saler=cls.user)
        cls.contract = models.Contract.objects.create(
            order_number=101, date=datetime.date(2026, 1, 1),
            customer=cls.customer, contract_number='HOME-TEST-101',
            quantity=2, total_price=Decimal('20000.00'))
        category = models.ProductCategory.objects.create(name='感应加热电源')
        warehouse = models.Warehouse.objects.create(
            name='首页测试仓库', address='测试地址')
        cls.product = models.Product.objects.create(
            productcategory=category, model='HOME-MODEL-1', warehouse=warehouse)
        cls.plan = models.Plan.objects.create(
            contract=cls.contract, productcategory=category,
            product=cls.product, quantity=2, production_man=cls.user,
            effective_date=datetime.date(2026, 1, 2),
            delivery_date=datetime.date(2026, 2, 1))
        models.Contract_Product.objects.create(
            contract=cls.contract, category=category, product=cls.product,
            contract_type='sale', quantity=2, price=Decimal('10000.00'),
            total_price=Decimal('20000.00'))
        models.Collection.objects.create(
            contract=cls.contract, date=datetime.date.today(),
            amount=Decimal('3000.00'))
        models.Invoice.objects.create(
            contract=cls.contract, date=datetime.date.today(),
            invoice_number='HOME-INV-1', amount=Decimal('4000.00'),
            invoice_man=cls.user)
        quotation = models.Quotation.objects.create(
            date=datetime.date(2026, 1, 11), customer=cls.customer,
            total_amount=Decimal('12000.00'))
        models.QuotationItem.objects.create(
            quotation=quotation, productcategory=category, product=cls.product,
            service_type='sale', quantity=2, unit_price=Decimal('6000.00'),
            amount=Decimal('12000.00'))
        models.ProductionTask.objects.create(
            contract=cls.plan, date=datetime.date(2026, 1, 12),
            productcategory=category.name, product=cls.product.model,
            quantity=2, production_man=cls.user)
        ProjectNameplate.objects.create(
            plan=cls.plan, content='首页测试铭牌', order_number='ORDER-101',
            power='500', frequency='20',
            factory_date=datetime.date(2026, 1, 20))
        ProjectDocument.objects.create(
            contract=cls.contract,
            relative_path='2026年度/101----HOME-TEST-101----首页测试客户/电气图纸及装箱打印资料/test.pdf',
            filename='test.pdf', size=1024, mtime=timezone.now(),
            source='scan')

    def setUp(self):
        self.client.force_authenticate(user=self.user)

    def test_home_query_count_is_bounded(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as ctx:
            response = self.client.get('/api/home/')
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(ctx), 30, [query['sql'] for query in ctx])

    def test_home_returns_latest_new_business_sections(self):
        response = self.client.get('/api/home/')

        self.assertEqual(response.status_code, 200, response.data)
        data = response.data
        self.assertTrue(data['visible']['quotation'])
        self.assertTrue(data['visible']['task'])
        self.assertTrue(data['visible']['shipping_docs'])
        self.assertTrue(data['visible']['project_file'])
        self.assertEqual(
            data['recent_quotations'][0]['customer_name'], '首页测试客户')
        self.assertEqual(data['recent_quotations'][0]['item_count'], 1)
        self.assertEqual(
            data['recent_tasks'][0]['plan_number'], 'HOME-TEST-101')
        self.assertEqual(
            data['recent_tasks'][0]['product_model'], 'HOME-MODEL-1')
        self.assertEqual(
            data['recent_shipping_docs'][0]['order_number'], 'ORDER-101')
        self.assertEqual(
            data['recent_project_documents'][0]['filename'], 'test.pdf')
        self.assertEqual(
            data['recent_project_documents'][0]['contract_number'],
            'HOME-TEST-101')

    def test_home_charts_include_business_trends(self):
        response = self.client.get('/api/home/')

        self.assertEqual(response.status_code, 200, response.data)
        charts = response.data['charts']
        self.assertEqual(len(charts['monthly_labels']), 12)
        self.assertIn(3000.0, charts['monthly_collection_values'])
        self.assertIn(4000.0, charts['monthly_invoice_values'])
        self.assertIn('感应加热电源', charts['category_sales_labels'])
        self.assertEqual(
            charts['category_sales_values'][
                charts['category_sales_labels'].index('感应加热电源')],
            20000.0)
        self.assertEqual(len(charts['plan_status_labels']), 4)
        self.assertEqual(sum(charts['plan_status_values']), 1)
        year_index = charts['year_labels'].index('2026')
        self.assertEqual(charts['year_values'][year_index], 20000.0)
        assembly_index = charts['assembly_labels'].index('2026')
        self.assertEqual(charts['assembly_values'][assembly_index], 2)
        self.assertIn('首页测试客户', charts['pie_labels'])
        self.assertIn('home_tester', charts['saler_pie_labels'])

    def test_home_month_delivery_includes_all_categories(self):
        category = models.ProductCategory.objects.create(name='普通配件')
        product = models.Product.objects.create(
            productcategory=category, model='HOME-OTHER-1',
            warehouse=models.Warehouse.objects.get(name='首页测试仓库'))
        contract = models.Contract.objects.create(
            order_number=102, date=datetime.date.today(),
            customer=self.customer, contract_number='HOME-TEST-102',
            quantity=4, total_price=Decimal('4000.00'))
        plan = models.Plan.objects.create(
            contract=contract, productcategory=category, product=product,
            quantity=4, production_man=self.user,
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        models.ProductDelivery.objects.create(
            date=datetime.date.today(), contract=plan,
            productcategory=category.name, product=product.model,
            quantity=4, delivery_man=self.user)

        response = self.client.get('/api/home/')

        self.assertEqual(response.status_code, 200, response.data)
        metrics = response.data['metrics']
        self.assertEqual(metrics['month_delivery_count'], 1)
        self.assertEqual(metrics['month_delivery_qty'], 4)

    def test_home_gates_new_sections_by_permission(self):
        limited = models.User.objects.create(
            username='home_limited', password='x', role='no_such_role',
            id_number='110101199001013333', phone='13800003333',
            address='测试地址', department=self.user.department,
            create_date='2026-01-01')
        self.client.force_authenticate(user=limited)

        response = self.client.get('/api/home/')

        self.assertEqual(response.status_code, 200, response.data)
        data = response.data
        for key in ('quotation', 'task', 'project_file', 'shipping_docs'):
            self.assertFalse(data['visible'][key])
        self.assertEqual(data['recent_quotations'], [])
        self.assertEqual(data['recent_tasks'], [])
        self.assertEqual(data['recent_project_documents'], [])
        self.assertEqual(data['recent_shipping_docs'], [])
