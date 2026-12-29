import datetime
from io import StringIO

from django.core.management import call_command
from rest_framework.test import APITestCase

from cono import models


class ShippingCompletedTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='发货完结测试部')
        self.user = models.User.objects.create(
            username='shipping_completed_tester', password='x', role='admin',
            id_number='110101199001018888', phone='13800008888',
            address='测试地址', department=department,
            create_date=datetime.date(2026, 1, 1))
        warehouse = models.Warehouse.objects.create(
            name='发货完结测试仓库', address='仓库地址')
        category = models.ProductCategory.objects.create(name='感应加热电源')
        product = models.Product.objects.create(
            productcategory=category, model='SHIP-MODEL', warehouse=warehouse)
        self.customer_pending = models.Customer.objects.create(
            company_name='仍需发货客户')
        self.customer_completed = models.Customer.objects.create(
            company_name='历史已发完客户')
        self.contract_pending = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer_pending,
            contract_number='SHIP-KEEP', total_price=100)
        self.contract_completed = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer_completed,
            contract_number='SHIP-DONE', total_price=100)
        for customer, contract in (
            (self.customer_pending, self.contract_pending),
            (self.customer_completed, self.contract_completed),
        ):
            models.Contract_Product.objects.create(
                contract=contract, category=category,
                product=product, quantity=10, price=10, total_price=100)
            models.Plan.objects.create(
                contract=contract, productcategory=category, product=product,
                quantity=10, production_man=self.user,
                effective_date=datetime.date(2026, 1, 1),
                delivery_date=datetime.date(2026, 1, 2))
        self.client.force_authenticate(self.user)

    def _pending_customer_ids(self):
        response = self.client.get('/api/delivery/pending-customers/')
        self.assertEqual(response.status_code, 200, response.content)
        return {row['id'] for row in response.json()}

    def _pending_contract_numbers(self, customer):
        response = self.client.get(
            '/api/delivery/pending-contracts/', {'customer': customer.id})
        self.assertEqual(response.status_code, 200, response.content)
        return {row['contract_number'] for row in response.json()}

    def test_marked_contract_is_excluded_from_pending_lists(self):
        self.contract_completed.shipping_completed = True
        self.contract_completed.save(update_fields=['shipping_completed'])

        ids = self._pending_customer_ids()
        self.assertIn(self.customer_pending.id, ids)
        self.assertNotIn(self.customer_completed.id, ids)
        self.assertEqual(
            self._pending_contract_numbers(self.customer_completed), set())

    def test_old_delete_clears_stale_shipping_completed_flag(self):
        plan = self.contract_pending.plans.get(is_delete=False)
        delivery = models.ProductDelivery.objects.create(
            date=datetime.date(2026, 1, 3), contract=plan,
            productcategory=plan.productcategory.name,
            product=plan.product.model, quantity=10,
            delivery_man=self.user)
        self.contract_pending.shipping_completed = True
        self.contract_pending.save(update_fields=['shipping_completed'])
        session = self.client.session
        session['info'] = {
            'id': self.user.id, 'username': self.user.username,
            'role': self.user.role,
        }
        session.save()

        with self.settings(ROOT_URLCONF='cono_new.urls'):
            response = self.client.get(
                '/delivery/delete/', {'nid': delivery.id})
        self.assertEqual(response.status_code, 200, response.content)

        self.contract_pending.refresh_from_db()
        self.assertFalse(self.contract_pending.shipping_completed)
        self.assertIn(
            self.customer_pending.id, self._pending_customer_ids())

        plan.refresh_from_db()
        self.assertEqual(plan.completed_status, models.Plan.STATUS_PENDING)
        from django.test import RequestFactory
        from cono.views.delivery import delivery_add
        request = RequestFactory().get('/delivery/add/')
        request.info_dict_useid = self.user.id
        request.info_dict_username = self.user.username
        request.info_dict_role = self.user.role
        with self.settings(ROOT_URLCONF='cono_new.urls'):
            add_response = delivery_add(request)
        self.assertEqual(add_response.status_code, 200)
        self.assertContains(add_response, self.contract_pending.contract_number)

    def test_marked_contract_can_still_be_included_for_edit(self):
        self.contract_completed.shipping_completed = True
        self.contract_completed.save(update_fields=['shipping_completed'])

        response = self.client.get('/api/delivery/pending-contracts/', {
            'customer': self.customer_completed.id,
            'include_contract': self.contract_completed.id,
        })
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            [row['contract_number'] for row in response.json()],
            ['SHIP-DONE'])

    def test_backfill_only_marks_non_excluded_contracts(self):
        out = StringIO()
        call_command(
            'backfill_shipping_completed', exclude=['SHIP-KEEP'],
            stdout=out)

        self.contract_pending.refresh_from_db()
        self.contract_completed.refresh_from_db()
        self.assertFalse(self.contract_pending.shipping_completed)
        self.assertFalse(self.contract_completed.shipping_completed)
        self.assertIn('预演模式', out.getvalue())

        out = StringIO()
        call_command(
            'backfill_shipping_completed', exclude=['SHIP-KEEP'],
            apply=True, stdout=out)

        self.contract_pending.refresh_from_db()
        self.contract_completed.refresh_from_db()
        self.assertFalse(self.contract_pending.shipping_completed)
        self.assertTrue(self.contract_completed.shipping_completed)
        self.assertIn('已将 1 张合同标记为发货完结', out.getvalue())
