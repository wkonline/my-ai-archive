from rest_framework.test import APITestCase

from cono import models


class ProductLabelLibraryTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='铭牌库测试部')
        self.admin = models.User.objects.create(
            username='label_library_admin', password='x', role='admin',
            id_number='110101199001013333', phone='13800003333',
            address='测试地址', department=department, create_date='2026-01-01')
        warehouse = models.Warehouse.objects.create(name='测试仓库', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='感应加热电源')
        other_category = models.ProductCategory.objects.create(name='其他电源')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='KLD-500', warehouse=warehouse)
        self.other_product = models.Product.objects.create(
            productcategory=other_category, model='KLD-800', warehouse=warehouse)
        self.label = models.ProductLabel.objects.create(
            product=self.product, power='500', frequency='20', sup_capacity='630',
            sup_voltage='380', sup_frequency='50', sup_current='1000',
            max_in_temp='40', max_pressure='0.4', min_flow='30', min_pressure='0.2')
        self.client.force_authenticate(self.admin)

    def test_options_marks_products_with_existing_label(self):
        response = self.client.get('/api/product-label/options/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn({'id': self.category.id, 'name': self.category.name}, data['categories'])
        product = next(p for p in data['products'] if p['id'] == self.product.id)
        self.assertEqual(product['label_id'], self.label.id)
        self.assertEqual(product['productcategory_name'], self.category.name)

    def test_lookup_returns_current_parameters(self):
        response = self.client.get(
            '/api/product-label/lookup/', {'product': self.product.id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['power'], '500')

        self.label.power = '550'
        self.label.save(update_fields=['power'])

        response = self.client.get(
            '/api/product-label/lookup/', {'product': self.product.id})
        self.assertEqual(response.json()['power'], '550')

    def test_lookup_returns_null_for_product_without_label(self):
        response = self.client.get(
            '/api/product-label/lookup/', {'product': self.other_product.id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {})

    def test_list_filters_by_product_category(self):
        response = self.client.get(
            '/api/product-label/', {'productcategory': self.category.id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 1)
        self.assertEqual(response.json()['results'][0]['product'], self.product.id)
