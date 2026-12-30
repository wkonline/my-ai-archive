import datetime

from rest_framework.test import APITestCase

from cono import models


class DeliveryGroupedApiTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='发货分组测试部')
        self.user = models.User.objects.create(
            username='delivery_group_tester', password='x', role='admin',
            id_number='110101199001017778', phone='13800007778',
            address='测试地址', department=department,
            create_date=datetime.date(2026, 1, 1))
        self.customer = models.Customer.objects.create(
            company_name='发货分组测试客户', address='客户地址')
        warehouse = models.Warehouse.objects.create(
            name='发货分组测试仓库', address='仓库地址')
        category = models.ProductCategory.objects.create(name='感应加热电源')
        self.product_1 = models.Product.objects.create(
            productcategory=category, model='GROUP-MODEL-1', warehouse=warehouse)
        self.product_2 = models.Product.objects.create(
            productcategory=category, model='GROUP-MODEL-2', warehouse=warehouse)
        self.contract = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer,
            contract_number='GROUP-CONTRACT-1', total_price=100)
        self.plan_1 = models.Plan.objects.create(
            contract=self.contract, productcategory=category, product=self.product_1,
            quantity=10, production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 1, 2))
        self.plan_2 = models.Plan.objects.create(
            contract=self.contract, productcategory=category, product=self.product_2,
            quantity=5, production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 1, 2))
        for plan, product, quantity in (
            (self.plan_1, self.product_1, 2), (self.plan_2, self.product_2, 3),
        ):
            models.ProductDelivery.objects.create(
                date=datetime.date(2026, 1, 3),
                contract=plan, productcategory=category.name,
                product=product.model, quantity=quantity,
                delivery_man=self.user, receiver='张三',
                receiver_phone='13900000000', receiver_address='收货地址')
        self.client.force_authenticate(self.user)

    def test_grouped_list_returns_products_under_one_delivery(self):
        response = self.client.get('/api/delivery/grouped/')
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row['contract_number'], 'GROUP-CONTRACT-1')
        self.assertEqual(row['customer_name'], '发货分组测试客户')
        self.assertEqual(row['total_quantity'], 5)
        self.assertEqual(row['item_count'], 2)
        self.assertEqual(
            [item['product'] for item in row['items']],
            ['GROUP-MODEL-1', 'GROUP-MODEL-2'])
        self.assertEqual(
            [item['quantity'] for item in row['items']], [2, 3])

    def test_delivery_rows_use_product_unit(self):
        models.Product.objects.filter(pk=self.product_2.pk).update(unit='Pic')

        response = self.client.get('/api/delivery/grouped/')
        self.assertEqual(response.status_code, 200, response.content)
        items = response.json()['results'][0]['items']
        self.assertEqual([item['unit'] for item in items], ['台', 'Pic'])

        response = self.client.get(
            '/api/delivery/batch-detail/',
            {'ids': ','.join(str(value) for value in self._delivery_ids())})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            [item['unit'] for item in response.json()['items']], ['台', 'Pic'])

        response = self.client.get(
            '/api/delivery/contract-items/', {'contract': self.contract.id})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(
            [item['unit'] for item in response.json()['items']], ['台', 'Pic'])

    def test_unplanned_contract_product_uses_product_unit(self):
        models.Product.objects.filter(pk=self.product_2.pk).update(unit='Pic')
        contract = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer,
            contract_number='GROUP-UNIT-1', total_price=40)
        product = models.Contract_Product.objects.create(
            contract=contract,
            category=self.product_2.productcategory, product=self.product_2,
            quantity=4, price=10, total_price=40)

        response = self.client.get(
            '/api/delivery/contract-items/', {'contract': contract.id})
        self.assertEqual(response.status_code, 200, response.content)
        items = response.json()['items']
        self.assertEqual(items[0]['contract_product'], product.id)
        self.assertEqual(items[0]['unit'], 'Pic')

        response = self.client.get(
            '/api/delivery/pending-contracts/', {'customer': self.customer.id})
        self.assertEqual(response.status_code, 200, response.content)
        row = next(
            item for item in response.json()
            if item['contract_number'] == 'GROUP-UNIT-1')
        self.assertEqual(row['products'][0]['unit'], 'Pic')

    def test_flat_list_remains_available_for_contract_detail(self):
        response = self.client.get('/api/delivery/')
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(len(rows), 2)
        self.assertTrue(all('productcategory' in row for row in rows))

    def _delivery_ids(self):
        return list(models.ProductDelivery.objects.order_by('id').values_list('id', flat=True))

    def test_batch_detail_returns_editable_items(self):
        response = self.client.get(
            '/api/delivery/batch-detail/',
            {'ids': ','.join(str(value) for value in self._delivery_ids())})
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['customer_name'], '发货分组测试客户')
        self.assertEqual(data['receiver'], '张三')
        self.assertEqual(len(data['items']), 2)
        self.assertEqual([item['quantity'] for item in data['items']], [2, 3])
        self.assertEqual([item['max_quantity'] for item in data['items']], [10, 5])

    def test_batch_update_changes_common_fields_and_quantities(self):
        ids = self._delivery_ids()
        response = self.client.post('/api/delivery/batch-update/', {
            'ids': ids,
            'date': '2026-01-05',
            'receiver': '李四',
            'receiver_phone': '13700000000',
            'receiver_address': '新收货地址',
            'items': [
                {'id': ids[0], 'quantity': 4},
                {'id': ids[1], 'quantity': 2},
            ],
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['updated'], 2)
        deliveries = list(models.ProductDelivery.objects.filter(
            pk__in=ids).order_by('id'))
        self.assertEqual([delivery.quantity for delivery in deliveries], [4, 2])
        self.assertEqual(deliveries[0].receiver, '李四')
        self.assertEqual(deliveries[0].receiver_address, '新收货地址')
        self.assertEqual(deliveries[0].date, datetime.date(2026, 1, 5))

    def test_batch_update_rejects_quantity_over_remaining(self):
        ids = self._delivery_ids()
        response = self.client.post('/api/delivery/batch-update/', {
            'ids': ids,
            'items': [{'id': ids[0], 'quantity': 99}],
        }, format='json')
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(
            models.ProductDelivery.objects.get(pk=ids[0]).quantity, 2)

    def test_batch_delete_soft_deletes_all_deliveries(self):
        ids = self._delivery_ids()
        response = self.client.post(
            '/api/delivery/batch-delete/', {'ids': ids}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['removed'], 2)
        self.assertFalse(models.ProductDelivery.objects.filter(
            pk__in=ids, is_delete=False).exists())

    def test_batch_delete_clears_manual_shipping_completed_flag(self):
        self.contract.shipping_completed = True
        self.contract.save(update_fields=['shipping_completed'])

        ids = self._delivery_ids()
        response = self.client.post(
            '/api/delivery/batch-delete/', {'ids': ids}, format='json')
        self.assertEqual(response.status_code, 200, response.content)

        self.contract.refresh_from_db()
        self.assertFalse(self.contract.shipping_completed)
        response = self.client.get('/api/delivery/pending-customers/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn(
            self.customer.id, [row['id'] for row in response.json()])

    def test_batch_delete_restores_pending_contracts(self):
        ids = self._delivery_ids()
        response = self.client.post(
            '/api/delivery/batch-delete/', {'ids': ids}, format='json')
        self.assertEqual(response.status_code, 200, response.content)

        response = self.client.get('/api/delivery/pending-customers/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn(
            self.customer.id, [row['id'] for row in response.json()])

        response = self.client.get(
            '/api/delivery/pending-contracts/', {'customer': self.customer.id})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()
        self.assertEqual(len(rows), 1)
        products = {p['product']: p for p in rows[0]['products']}
        self.assertEqual(products['GROUP-MODEL-1']['remaining'], 10)
        self.assertEqual(products['GROUP-MODEL-2']['remaining'], 5)
        self.plan_1.refresh_from_db()
        self.plan_2.refresh_from_db()
        self.assertEqual(self.plan_1.completed_status, models.Plan.STATUS_PENDING)
        self.assertEqual(self.plan_2.completed_status, models.Plan.STATUS_PENDING)

    def test_pending_contracts_includes_remaining_products(self):
        response = self.client.get(
            '/api/delivery/pending-contracts/', {'customer': self.customer.id})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()
        self.assertEqual(len(rows), 1)
        products = {p['product']: p for p in rows[0]['products']}
        self.assertEqual(products['GROUP-MODEL-1']['remaining'], 8)
        self.assertEqual(products['GROUP-MODEL-2']['remaining'], 2)

    def test_pending_contracts_excludes_fully_shipped_but_can_include_for_edit(self):
        models.ProductDelivery.objects.filter(
            contract=self.plan_1).update(quantity=10)
        models.ProductDelivery.objects.filter(
            contract=self.plan_2).update(quantity=5)
        response = self.client.get(
            '/api/delivery/pending-contracts/', {'customer': self.customer.id})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json(), [])

        response = self.client.get('/api/delivery/pending-contracts/', {
            'customer': self.customer.id,
            'include_contract': self.contract.id,
        })
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.json()), 1)

        response = self.client.get('/api/delivery/pending-customers/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertNotIn(self.customer.id, [row['id'] for row in response.json()])

    def test_contract_product_without_plan_appears_and_can_be_shipped(self):
        contract = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer,
            contract_number='GROUP-CONTRACT-2', total_price=40)
        product = models.Contract_Product.objects.create(
            contract=contract,
            category=self.product_1.productcategory, product=self.product_1,
            quantity=4, price=10, total_price=40)

        response = self.client.get(
            '/api/delivery/pending-contracts/', {'customer': self.customer.id})
        self.assertEqual(response.status_code, 200, response.content)
        rows = {row['contract_number']: row for row in response.json()}
        self.assertIn('GROUP-CONTRACT-2', rows)
        item = rows['GROUP-CONTRACT-2']['products'][0]
        self.assertIsNone(item['plan'])
        self.assertEqual(item['contract_product'], product.id)
        self.assertEqual(item['remaining'], 4)

        response = self.client.get(
            '/api/delivery/contract-items/', {'contract': contract.id})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['items'][0]['contract_product'], product.id)

        response = self.client.post('/api/delivery/batch-create/', {
            'customer': self.customer.id,
            'contract': contract.id,
            'date': '2026-01-04',
            'receiver': '张三',
            'receiver_phone': '13900000000',
            'receiver_address': '收货地址',
            'items': [{'contract_product': product.id, 'quantity': 2}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        plan = models.Plan.objects.get(contract=contract)
        self.assertEqual(plan.quantity, 4)
        self.assertEqual(
            models.ProductDelivery.objects.get(contract=plan).quantity, 2)

    def test_pending_customers_only_returns_customers_with_remaining(self):
        empty_customer = models.Customer.objects.create(
            company_name='没有未发货合同的客户')
        response = self.client.get('/api/delivery/pending-customers/')
        self.assertEqual(response.status_code, 200, response.content)
        ids = [row['id'] for row in response.json()]
        self.assertIn(self.customer.id, ids)
        self.assertNotIn(empty_customer.id, ids)

    def test_pending_customers_includes_contract_product_without_plan(self):
        customer = models.Customer.objects.create(
            company_name='只有合同产品没有计划的客户')
        contract = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=customer,
            contract_number='GROUP-CONTRACT-3', total_price=20)
        models.Contract_Product.objects.create(
            contract=contract,
            category=self.product_1.productcategory, product=self.product_1,
            quantity=2, price=10, total_price=20)

        response = self.client.get('/api/delivery/pending-customers/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn(customer.id, [row['id'] for row in response.json()])


class DeliveryPowerCategoryFilterTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='发货快捷筛选测试部')
        self.user = models.User.objects.create(
            username='delivery_power_filter', password='x', role='admin',
            id_number='110101199001019999', phone='13800009999',
            address='测试地址', department=department,
            create_date=datetime.date(2026, 1, 1))
        self.customer = models.Customer.objects.create(
            company_name='发货快捷筛选客户', address='客户地址')
        warehouse = models.Warehouse.objects.create(
            name='发货快捷筛选仓库', address='仓库地址')
        heating = models.ProductCategory.objects.create(name='感应加热电源')
        chopper = models.ProductCategory.objects.create(name='感应斩波电源')
        other = models.ProductCategory.objects.create(name='普通产品')
        self.contract = models.Contract.objects.create(
            date=datetime.date(2026, 1, 1), customer=self.customer,
            contract_number='POWER-FILTER-1', total_price=300)

        for index, category in enumerate((heating, chopper, other), start=1):
            product = models.Product.objects.create(
                productcategory=category, model='POWER-FILTER-{}'.format(index),
                warehouse=warehouse)
            plan = models.Plan.objects.create(
                contract=self.contract, productcategory=category, product=product,
                quantity=10, production_man=self.user,
                effective_date=datetime.date(2026, 1, 1),
                delivery_date=datetime.date(2026, 1, 2))
            models.ProductDelivery.objects.create(
                date=datetime.date.today(),
                contract=plan, productcategory=category.name,
                product=product.model, quantity=index,
                delivery_man=self.user, receiver='张三',
                receiver_phone='13900000000', receiver_address='收货地址')
        self.client.force_authenticate(self.user)

    def test_stats_defaults_to_all_categories(self):
        response = self.client.get('/api/delivery/stats/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['total_qty'], 6)
        self.assertEqual(data['delivery_count'], 3)
        self.assertEqual(sum(data['values']), 6)
        self.assertIn(
            '普通产品', [row['name'] for row in data['product_categories']])

    def test_stats_ignores_previous_year(self):
        other = models.ProductCategory.objects.get(name='普通产品')
        product = models.Product.objects.get(model='POWER-FILTER-3')
        plan = models.Plan.objects.create(
            contract=self.contract, productcategory=other, product=product,
            quantity=99, production_man=self.user,
            effective_date=datetime.date(2026, 1, 1),
            delivery_date=datetime.date(2026, 1, 2))
        models.ProductDelivery.objects.create(
            date=datetime.date(datetime.date.today().year - 1, 1, 1),
            contract=plan, productcategory=other.name, product=product.model,
            quantity=99, delivery_man=self.user)

        response = self.client.get('/api/delivery/stats/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['total_qty'], 6)
        self.assertEqual(data['delivery_count'], 3)
        self.assertEqual(sum(data['values']), 6)

    def test_grouped_defaults_to_all_categories(self):
        response = self.client.get('/api/delivery/grouped/', {'power_only': 0})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            sorted(item['productcategory'] for item in rows[0]['items']),
            ['感应加热电源', '感应斩波电源', '普通产品'])

    def test_flat_list_defaults_to_all_categories(self):
        response = self.client.get('/api/delivery/')
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(
            sorted(row['productcategory'] for row in rows),
            ['感应加热电源', '感应斩波电源', '普通产品'])

    def test_pending_lists_include_non_power_products(self):
        response = self.client.get('/api/delivery/pending-customers/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn(self.customer.id, [row['id'] for row in response.json()])

        response = self.client.get(
            '/api/delivery/pending-contracts/', {'customer': self.customer.id})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()
        self.assertEqual(len(rows), 1)
        products = {p['productcategory']: p for p in rows[0]['products']}
        self.assertEqual(products['普通产品']['remaining'], 7)

    def test_batch_create_allows_non_power_plan(self):
        plan = models.Plan.objects.get(productcategory__name='普通产品')
        response = self.client.post('/api/delivery/batch-create/', {
            'contract': self.contract.id,
            'date': '2026-01-04',
            'items': [{'plan': plan.id, 'quantity': 1}],
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(
            models.ProductDelivery.objects.filter(
                contract=plan, is_delete=False).count(), 2)

    def test_single_create_allows_non_power_plan(self):
        plan = models.Plan.objects.get(productcategory__name='普通产品')
        response = self.client.post('/api/delivery/', {
            'contract': plan.id,
            'date': '2026-01-04',
            'productcategory': '普通产品',
            'product': 'POWER-FILTER-3',
            'quantity': 1,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(models.ProductDelivery.objects.filter(
            contract=plan, is_delete=False, quantity=1).exists())

    def test_batch_update_allows_non_power_delivery(self):
        delivery = models.ProductDelivery.objects.get(
            productcategory='普通产品')
        response = self.client.post('/api/delivery/batch-update/', {
            'ids': [delivery.id],
            'items': [{'id': delivery.id, 'quantity': 2}],
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        delivery.refresh_from_db()
        self.assertEqual(delivery.quantity, 2)

    def test_batch_delete_allows_non_power_delivery(self):
        delivery = models.ProductDelivery.objects.get(
            productcategory='普通产品')
        response = self.client.post(
            '/api/delivery/batch-delete/', {'ids': [delivery.id]}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        delivery.refresh_from_db()
        self.assertTrue(delivery.is_delete)

    def test_stats_power_only_filters_categories(self):
        response = self.client.get('/api/delivery/stats/', {'power_only': 1})
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['total_qty'], 3)
        self.assertEqual(data['delivery_count'], 2)
        self.assertEqual(sum(data['values']), 3)
        self.assertNotIn(
            '普通产品', [row['name'] for row in data['product_categories']])

    def test_power_only_filters_both_power_categories(self):
        response = self.client.get('/api/delivery/', {'power_only': 1})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(
            sorted(row['productcategory'] for row in rows),
            ['感应加热电源', '感应斩波电源'])

    def test_grouped_power_only_filters_items(self):
        response = self.client.get('/api/delivery/grouped/', {'power_only': 1})
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            sorted(item['productcategory'] for item in rows[0]['items']),
            ['感应加热电源', '感应斩波电源'])

    def test_power_only_also_matches_plan_category_when_snapshot_is_empty(self):
        models.ProductDelivery.objects.filter(
            productcategory='普通产品').update(productcategory='')
        plan = models.Plan.objects.get(productcategory__name='普通产品')
        plan.productcategory = models.ProductCategory.objects.get(name='感应加热电源')
        plan.save(update_fields=['productcategory'])

        response = self.client.get('/api/delivery/', {'power_only': 1})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(len(response.json()['results']), 3)
