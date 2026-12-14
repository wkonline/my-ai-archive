import datetime
import json
from io import StringIO

from django.core.management import call_command
from django.test import Client, TestCase

from cono import models


class CustomerContactTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='客户联系人测试部')
        cls.user = models.User.objects.create(
            username='customer_contact_tester', password='x', role='admin',
            id_number='110101199001010066', phone='13800000000',
            address='测试地址', department=department,
            create_date=datetime.date(2024, 1, 1))

    def setUp(self):
        self.client = Client()
        session = self.client.session
        session['info'] = {
            'id': self.user.id,
            'username': self.user.username,
            'role': self.user.role,
        }
        session.save()

    def _customer(self, **kwargs):
        data = {
            'company_name': '测试客户',
            'address': '测试地址',
            'saler': self.user,
        }
        data.update(kwargs)
        return models.Customer.objects.create(**data)

    def test_customer_form_has_contact_editor_and_no_legacy_fields(self):
        response = self.client.get('/customer/add/')
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'name="contact_person"')
        self.assertNotContains(response, 'name="phone"')
        self.assertContains(response, 'name="contact_name"')
        self.assertContains(response, 'name="contact_primary"')

    def test_customer_add_saves_contacts_without_legacy_writeback(self):
        response = self.client.post('/customer/add/', {
            'company_name': '新增联系人客户',
            'address': '地址',
            'saler': self.user.id,
            'contact_id': ['', ''],
            'contact_name': ['张三', '李四'],
            'contact_phone': ['111', '222'],
            'contact_title': ['', '采购'],
            'contact_remark': ['', ''],
            'contact_primary': '1',
        })
        self.assertRedirects(response, '/customer/list/')
        customer = models.Customer.objects.get(company_name='新增联系人客户')
        self.assertEqual(customer.contacts.count(), 2)
        self.assertEqual(customer.primary_contact_name, '李四')
        self.assertEqual(customer.primary_contact_phone, '222')
        self.assertFalse(customer.contact_person)
        self.assertFalse(customer.phone)

    def test_customer_edit_soft_deletes_removed_contacts(self):
        customer = self._customer(contact_person='旧联系人', phone='000')
        keep = models.CustomerContact.objects.create(
            customer=customer, name='保留', phone='111', is_primary=True)
        removed = models.CustomerContact.objects.create(
            customer=customer, name='删除', phone='222', is_primary=False)
        response = self.client.post('/customer/{}/edit/'.format(customer.id), {
            'company_name': customer.company_name,
            'address': customer.address,
            'saler': self.user.id,
            'contact_id': [str(keep.id)],
            'contact_name': ['保留改'],
            'contact_phone': ['333'],
            'contact_title': [''],
            'contact_remark': [''],
            'contact_primary': '0',
        })
        self.assertRedirects(response, '/customer/list/')
        keep.refresh_from_db()
        removed.refresh_from_db()
        self.assertEqual(keep.name, '保留改')
        self.assertEqual(keep.phone, '333')
        self.assertTrue(keep.is_primary)
        self.assertTrue(removed.is_delete)
        customer.refresh_from_db()
        self.assertEqual(customer.contact_person, '旧联系人')
        self.assertEqual(customer.phone, '000')

    def test_customer_list_hides_legacy_columns(self):
        self._customer(contact_person='旧联系人', phone='000')
        response = self.client.get('/customer/list/')
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, '<th>联系人</th>')
        self.assertNotContains(response, '<th>电话</th>')

    def test_primary_contact_properties_prefer_contact_table(self):
        customer = self._customer(contact_person='旧联系人', phone='000')
        self.assertEqual(customer.primary_contact_name, '旧联系人')
        models.CustomerContact.objects.create(
            customer=customer, name='新联系人', phone='139', is_primary=True)
        customer.refresh_from_db()
        self.assertEqual(customer.primary_contact_name, '新联系人')
        self.assertEqual(customer.primary_contact_phone, '139')

    def test_backfill_command_creates_primary_contact(self):
        customer = self._customer(contact_person='王五', phone='333')
        out = StringIO()
        call_command('backfill_customer_contacts', '--dry-run', stdout=out)
        self.assertFalse(customer.contacts.exists())
        call_command('backfill_customer_contacts', stdout=out)
        contact = customer.contacts.get()
        self.assertEqual(contact.name, '王五')
        self.assertEqual(contact.phone, '333')
        self.assertTrue(contact.is_primary)

    def test_delivery_customer_info_uses_primary_contact(self):
        customer = self._customer(contact_person='旧联系人', phone='000')
        models.CustomerContact.objects.create(
            customer=customer, name='主联系人', phone='139', is_primary=True)
        response = self.client.get(
            '/ajax/delivery-customer-info/', {'customer': customer.id})
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data['contact_person'], '主联系人')
        self.assertEqual(data['phone'], '139')

    def test_delivery_list_falls_back_only_when_snapshot_empty(self):
        customer = self._customer(contact_person='旧联系人', phone='000')
        models.CustomerContact.objects.create(
            customer=customer, name='主联系人', phone='139', is_primary=True)
        category = models.ProductCategory.objects.create(name='发货测试产品')
        warehouse = models.Warehouse.objects.create(name='发货测试仓库', address='地址')
        product = models.Product.objects.create(
            productcategory=category, model='DELIVERY-1', warehouse=warehouse)
        contract = models.Contract.objects.create(
            date=datetime.date.today(), customer=customer,
            contract_number='DELIVERY-C1', total_price=100)
        plan = models.Plan.objects.create(
            contract=contract, productcategory=category, product=product,
            quantity=10, production_man=self.user, configuration='x',
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        models.ProductDelivery.objects.create(
            customer=customer, date=datetime.date.today(), contract=plan,
            productcategory='发货测试产品', product='DELIVERY-1', quantity=1,
            delivery_man=self.user, receiver='历史收货人', receiver_phone='138')
        models.ProductDelivery.objects.create(
            customer=customer, date=datetime.date.today(), contract=plan,
            productcategory='发货测试产品', product='DELIVERY-1', quantity=1,
            delivery_man=self.user, receiver='', receiver_phone='')
        response = self.client.get('/delivery/list/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '历史收货人')
        self.assertContains(response, '138')
        self.assertContains(response, '主联系人')
        self.assertContains(response, '139')

    def test_delivery_add_and_edit_templates_render(self):
        add_response = self.client.get('/delivery/add/')
        self.assertEqual(add_response.status_code, 200)
        self.assertContains(add_response, 'id_receiver_contact')

        customer = self._customer(contact_person='旧联系人', phone='000')
        models.CustomerContact.objects.create(
            customer=customer, name='主联系人', phone='139', is_primary=True)
        category = models.ProductCategory.objects.create(name='编辑发货产品')
        warehouse = models.Warehouse.objects.create(name='编辑发货仓库', address='地址')
        product = models.Product.objects.create(
            productcategory=category, model='DELIVERY-EDIT-1', warehouse=warehouse)
        contract = models.Contract.objects.create(
            date=datetime.date.today(), customer=customer,
            contract_number='DELIVERY-EDIT-C1', total_price=100)
        plan = models.Plan.objects.create(
            contract=contract, productcategory=category, product=product,
            quantity=10, production_man=self.user, configuration='x',
            effective_date=datetime.date.today(),
            delivery_date=datetime.date.today())
        delivery = models.ProductDelivery.objects.create(
            customer=customer, date=datetime.date.today(), contract=plan,
            productcategory='编辑发货产品', product='DELIVERY-EDIT-1', quantity=1,
            delivery_man=self.user, receiver='历史收货人', receiver_phone='138')
        edit_response = self.client.get('/delivery/{}/edit/'.format(delivery.id))
        self.assertEqual(edit_response.status_code, 200)
        self.assertContains(edit_response, '历史收货人')
        self.assertContains(edit_response, 'DELIVERY_PRESERVE_RECEIVER = true')
