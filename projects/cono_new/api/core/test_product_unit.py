from rest_framework.test import APITestCase

from cono import models


class ProductUnitTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='产品单位测试部')
        self.user = models.User.objects.create(
            username='product_unit_tester', password='x', role='admin',
            id_number='110101199001019999', phone='13800009999',
            address='测试地址', department=department, create_date='2026-01-01')
        self.power_category = models.ProductCategory.objects.create(name='感应加热电源')
        self.other_category = models.ProductCategory.objects.create(name='非电源配件')
        self.warehouse = models.Warehouse.objects.create(
            name='产品单位测试仓库', address='测试地址')
        self.client.force_authenticate(self.user)

    def test_default_unit_follows_product_category(self):
        power = models.Product.objects.create(
            productcategory=self.power_category, model='POWER-001',
            warehouse=self.warehouse)
        other = models.Product.objects.create(
            productcategory=self.other_category, model='OTHER-001',
            warehouse=self.warehouse)

        self.assertEqual(power.unit, '台')
        self.assertEqual(other.unit, 'Pic')

    def test_explicit_unit_is_kept(self):
        product = models.Product.objects.create(
            productcategory=self.other_category, model='CUSTOM-001',
            warehouse=self.warehouse, unit='套')

        self.assertEqual(product.unit, '套')

    def test_product_api_returns_unit_and_applies_default(self):
        response = self.client.post('/api/product/', {
            'productcategory': self.power_category.id,
            'model': 'POWER-API-001',
            'warehouse': self.warehouse.id,
        }, format='json')

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['unit'], '台')
