import datetime
import shutil
import tempfile
from decimal import Decimal

from django.test import TestCase, override_settings
from rest_framework_simplejwt.tokens import RefreshToken

from api.core import models


class PlanBulkCreateTests(TestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix='cono-plan-bulk-')
        self.override = override_settings(PROJECT_FILES_ROOT=self.tmp_root)
        self.override.enable()
        self.department = models.Department.objects.create(title='计划批量测试部')
        self.user = models.User.objects.create(
            username='plan_bulk_tester', password='x', role='admin',
            id_number='110101199001010077', phone='13800000006',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        self.customer = models.Customer.objects.create(
            company_name='批量计划客户', saler=self.user)
        self.contract = models.Contract.objects.create(
            order_number=1, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='PLAN-BULK-001',
            quantity=3, total_price=Decimal('300.00'))
        self.warehouse = models.Warehouse.objects.create(
            name='批量计划仓库', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='感应加热电源')
        self.product1 = models.Product.objects.create(
            productcategory=self.category, model='BULK-500',
            warehouse=self.warehouse)
        self.product2 = models.Product.objects.create(
            productcategory=self.category, model='BULK-800',
            warehouse=self.warehouse)
        for product, quantity in ((self.product1, 2), (self.product2, 1)):
            models.Contract_Product.objects.create(
                contract=self.contract, customer=self.customer,
                category=self.category, product=product,
                contract_type='sale', quantity=quantity,
                price=Decimal('100.00'), total_price=Decimal('100.00'))
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _item(self, product, quantity):
        return {
            'contract': self.contract.id,
            'productcategory': self.category.id,
            'product': product.id,
            'quantity': quantity,
            'unit': 1,
            'configuration': '测试配置',
            'effective_date': '2026-01-01',
            'delivery_date': '2026-02-01',
        }

    def _contract_for_category(self, number, category):
        contract = models.Contract.objects.create(
            order_number=1, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number=number,
            quantity=1, total_price=Decimal('100.00'))
        product = models.Product.objects.create(
            productcategory=category, model='MODEL-' + number,
            warehouse=self.warehouse)
        models.Contract_Product.objects.create(
            contract=contract, customer=self.customer, category=category,
            product=product, contract_type='sale', quantity=1,
            price=Decimal('100.00'), total_price=Decimal('100.00'))
        return contract

    def test_project_options_only_include_target_categories(self):
        chopper = models.ProductCategory.objects.create(name='感应斩波电源')
        by_id_10 = models.ProductCategory.objects.get_or_create(
            id=10, defaults={'name': '十号产品分类'})[0]
        by_id_20 = models.ProductCategory.objects.get_or_create(
            id=20, defaults={'name': '二十号产品分类'})[0]
        unrelated = models.ProductCategory.objects.create(name='其他产品分类')
        included = [
            self.contract,
            self._contract_for_category('PLAN-BULK-CHOP', chopper),
            self._contract_for_category('PLAN-BULK-ID10', by_id_10),
            self._contract_for_category('PLAN-BULK-ID20', by_id_20),
        ]
        excluded = self._contract_for_category('PLAN-BULK-OTHER', unrelated)

        response = self.client.get('/api/plan/project-options/', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        ids = {row['id'] for row in response.json()['results']}
        self.assertTrue({contract.id for contract in included} <= ids)
        self.assertNotIn(excluded.id, ids)

    def test_contract_products_returns_both_products(self):
        response = self.client.get(
            '/api/plan/contract-products/',
            {'contract': self.contract.id}, **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        results = response.json()['results']
        self.assertEqual(len(results), 2)
        self.assertEqual(
            [row['product_model'] for row in results], ['BULK-500', 'BULK-800'])
        self.assertEqual([row['quantity'] for row in results], [2, 1])

    def test_bulk_create_saves_all_products(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                '/api/plan/bulk-create/', data={'items': [
                    self._item(self.product1, 2),
                    self._item(self.product2, 1),
                ]}, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['count'], 2)
        plans = models.Plan.objects.filter(
            contract=self.contract, is_delete=False).order_by('product__model')
        self.assertEqual(plans.count(), 2)
        self.assertEqual([plan.quantity for plan in plans], [2, 1])

    def test_bulk_create_rolls_back_when_one_item_invalid(self):
        response = self.client.post(
            '/api/plan/bulk-create/', data={'items': [
                self._item(self.product1, 2),
                self._item(self.product2, 0),
            ]}, content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 400, response.content)
        self.assertFalse(models.Plan.objects.filter(
            contract=self.contract, is_delete=False).exists())
