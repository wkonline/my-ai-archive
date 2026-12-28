import datetime

from django.test import TestCase

from api.core.serializers.common import CustomerSerializer, ProductDeliverySerializer
from cono import models


class DeliveryContactSnapshotApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.department = models.Department.objects.create(title='API联系人测试部')
        cls.user = models.User.objects.create(
            username='api_contact_tester', password='x', role='admin',
            id_number='110101199001010077', phone='13800000003',
            address='测试地址', department=cls.department,
            create_date=datetime.date(2024, 1, 1))
        cls.customer = models.Customer.objects.create(
            company_name='API联系人客户', address='客户地址', saler=cls.user)
        cls.contact = models.CustomerContact.objects.create(
            customer=cls.customer, name='API主联系人', phone='13900000001',
            is_primary=True)
        category = models.ProductCategory.objects.create(name='API发货产品')
        warehouse = models.Warehouse.objects.create(name='API发货仓库', address='仓库地址')
        product = models.Product.objects.create(
            productcategory=category, model='API-DELIVERY-1', warehouse=warehouse)
        cls.contract = models.Contract.objects.create(
            date=datetime.date.today(), customer=cls.customer,
            contract_number='API-DELIVERY-C1', total_price=100)
        cls.plan = models.Plan.objects.create(
            contract=cls.contract, productcategory=category, product=product,
            quantity=10, production_man=cls.user, configuration='x',
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        cls.delivery = models.ProductDelivery.objects.create(
            date=datetime.date.today(), contract=cls.plan,
            productcategory='API发货产品', product='API-DELIVERY-1', quantity=1,
            delivery_man=cls.user, receiver='', receiver_phone='')

    def test_serializer_falls_back_to_primary_contact_when_snapshot_empty(self):
        data = ProductDeliverySerializer(self.delivery).data
        self.assertEqual(data['contact_person'], 'API主联系人')
        self.assertEqual(data['phone'], '13900000001')
        self.assertEqual(data['address'], '客户地址')

    def test_serializer_derives_customer_from_plan_contract(self):
        data = ProductDeliverySerializer(self.delivery).data
        self.assertEqual(data['customer'], self.customer.id)
        self.assertEqual(data['customer_name'], 'API联系人客户')

    def test_serializer_keeps_existing_snapshot(self):
        self.delivery.receiver = '历史收货人'
        self.delivery.receiver_phone = '13800000009'
        self.delivery.save(update_fields=['receiver', 'receiver_phone'])
        data = ProductDeliverySerializer(self.delivery).data
        self.assertEqual(data['contact_person'], '历史收货人')
        self.assertEqual(data['phone'], '13800000009')

    def test_validate_fills_blank_snapshot(self):
        serializer = ProductDeliverySerializer(data={
            'contract': self.plan.id,
            'date': datetime.date.today().isoformat(),
            'productcategory': 'API发货产品',
            'product': 'API-DELIVERY-1',
            'quantity': 1,
            'receiver': '',
            'receiver_phone': '',
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data['receiver'], 'API主联系人')
        self.assertEqual(serializer.validated_data['receiver_phone'], '13900000001')

    def test_validate_does_not_overwrite_snapshot_on_partial_update(self):
        self.delivery.receiver = '历史收货人'
        self.delivery.receiver_phone = '13800000009'
        self.delivery.save(update_fields=['receiver', 'receiver_phone'])
        serializer = ProductDeliverySerializer(
            self.delivery, data={'quantity': 2}, partial=True)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertNotIn('receiver', serializer.validated_data)
        self.assertNotIn('receiver_phone', serializer.validated_data)

    def test_customer_serializer_does_not_write_legacy_contact_fields(self):
        serializer = CustomerSerializer(data={
            'company_name': 'API客户联系人写入测试',
            'saler': self.user.id,
            'contacts': [{
                'name': 'API联系人', 'phone': '13900000002', 'is_primary': True,
            }],
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        customer = serializer.save()
        self.assertEqual(customer.primary_contact_name, 'API联系人')
        self.assertFalse(customer.contact_person)
        self.assertFalse(customer.phone)
