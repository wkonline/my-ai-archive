import datetime
from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from api.core import models


class CancelNonPowerPlansTests(TestCase):
    def setUp(self):
        department = models.Department.objects.create(title='取消计划测试部')
        self.user = models.User.objects.create(
            username='cancel_plan_tester', password='x', role='admin',
            id_number='110101199001017780', phone='13800007780',
            address='测试地址', department=department,
            create_date=datetime.date(2026, 1, 1))
        self.customer = models.Customer.objects.create(
            company_name='取消计划测试客户', address='客户地址',
            saler=self.user)
        warehouse = models.Warehouse.objects.create(
            name='取消计划测试仓库', address='仓库地址')
        self.allowed_category = models.ProductCategory.objects.create(
            name='感应加热电源')
        self.other_category = models.ProductCategory.objects.create(
            name='其他产品分类')
        allowed_product = models.Product.objects.create(
            productcategory=self.allowed_category, model='CANCEL-ALLOWED',
            warehouse=warehouse)
        other_product = models.Product.objects.create(
            productcategory=self.other_category, model='CANCEL-OTHER',
            warehouse=warehouse)
        contract = models.Contract.objects.create(
            order_number=1, date=datetime.date(2026, 1, 1),
            customer=self.customer, contract_number='CANCEL-PLAN-1',
            quantity=2, total_price=200)
        self.allowed_plan = models.Plan.objects.create(
            contract=contract, productcategory=self.allowed_category,
            product=allowed_product, quantity=1, production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 2, 1))
        self.other_plan = models.Plan.objects.create(
            contract=contract, productcategory=self.other_category,
            product=other_product, quantity=1, production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 2, 1))

    def _run(self, *args):
        call_command('cancel_non_power_plans', *args, stdout=StringIO())

    def test_preview_does_not_cancel(self):
        self._run()
        self.allowed_plan.refresh_from_db()
        self.other_plan.refresh_from_db()
        self.assertFalse(self.allowed_plan.is_delete)
        self.assertFalse(self.other_plan.is_delete)

    def test_apply_cancels_only_non_target_categories(self):
        self._run('--apply')
        self.allowed_plan.refresh_from_db()
        self.other_plan.refresh_from_db()
        self.assertFalse(self.allowed_plan.is_delete)
        self.assertTrue(self.other_plan.is_delete)

    def test_plan_with_business_is_skipped_unless_included(self):
        models.ProductionTask.objects.create(
            contract=self.other_plan, date=datetime.date(2026, 1, 2),
            productcategory=self.other_category.name,
            product='CANCEL-OTHER', quantity=1, production_man=self.user)

        self._run('--apply')
        self.other_plan.refresh_from_db()
        self.assertFalse(self.other_plan.is_delete)

        self._run('--apply', '--include-with-business')
        self.other_plan.refresh_from_db()
        self.assertTrue(self.other_plan.is_delete)
