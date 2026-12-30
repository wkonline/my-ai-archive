from rest_framework.test import APITestCase

from cono import models as cono_models


class PermissionMatrixTests(APITestCase):
    def setUp(self):
        self.department = cono_models.Department.objects.create(title='权限矩阵测试部')
        self.counter = 0

    def _user(self, role, permissions):
        self.counter += 1
        suffix = self.counter
        user = cono_models.User.objects.create(
            username='perm_user_{}'.format(suffix), password='x', role=role,
            id_number='11010119900101{:04d}'.format(suffix),
            phone='1380000{:04d}'.format(suffix),
            address='测试地址', department=self.department,
            create_date='2026-01-01')
        cono_models.AuthRole.objects.create(
            key=role, name='权限测试角色{}'.format(suffix),
            permissions=permissions, menus=[])
        return user

    def test_contract_upload_requires_edit_permission(self):
        reader = self._user('contract_reader', ['contract_list'])
        self.client.force_authenticate(reader)
        response = self.client.post('/api/contract/upload/', {}, format='multipart')
        self.assertEqual(response.status_code, 403, response.content)

        editor = self._user('contract_editor', ['contract_list', 'contract_add'])
        self.client.force_authenticate(editor)
        response = self.client.post('/api/contract/upload/', {}, format='multipart')
        self.assertEqual(response.status_code, 400, response.content)

    def test_invoice_import_requires_add_permission(self):
        reader = self._user('invoice_reader', ['invoice_list'])
        self.client.force_authenticate(reader)
        response = self.client.post('/api/invoice/import/', {}, format='multipart')
        self.assertEqual(response.status_code, 403, response.content)

        editor = self._user('invoice_editor', ['invoice_list', 'invoice_add'])
        self.client.force_authenticate(editor)
        response = self.client.post('/api/invoice/import/', {}, format='multipart')
        self.assertEqual(response.status_code, 400, response.content)

    def test_contract_product_import_requires_batch_permission(self):
        reader = self._user('product_reader', ['contract_product'])
        self.client.force_authenticate(reader)
        response = self.client.post('/api/contract-product/import/', {}, format='multipart')
        self.assertEqual(response.status_code, 403, response.content)

        editor = self._user('product_editor', ['contract_product_multi'])
        self.client.force_authenticate(editor)
        response = self.client.post('/api/contract-product/import/', {}, format='multipart')
        self.assertEqual(response.status_code, 400, response.content)

    def test_delivery_batch_requires_add_permission(self):
        reader = self._user('delivery_reader', ['delivery_list'])
        self.client.force_authenticate(reader)
        response = self.client.post('/api/delivery/batch-create/', {}, format='json')
        self.assertEqual(response.status_code, 403, response.content)

        editor = self._user('delivery_editor', ['delivery_list', 'delivery_add'])
        self.client.force_authenticate(editor)
        response = self.client.post('/api/delivery/batch-create/', {}, format='json')
        self.assertEqual(response.status_code, 400, response.content)

    def test_contract_file_create_requires_edit_permission(self):
        reader = self._user('contract_file_reader', ['contract_file_list'])
        self.client.force_authenticate(reader)
        response = self.client.post('/api/contract-file/', {}, format='json')
        self.assertEqual(response.status_code, 403, response.content)

        editor = self._user('contract_file_editor', ['contract_file'])
        self.client.force_authenticate(editor)
        response = self.client.post('/api/contract-file/', {}, format='json')
        self.assertEqual(response.status_code, 400, response.content)

    def test_contract_product_writes_require_batch_permission(self):
        reader = self._user('contract_product_reader', ['contract_product'])
        self.client.force_authenticate(reader)
        response = self.client.post('/api/contract-product/', {}, format='json')
        self.assertEqual(response.status_code, 403, response.content)

        editor = self._user('contract_product_editor', ['contract_product_multi'])
        self.client.force_authenticate(editor)
        response = self.client.post('/api/contract-product/', {}, format='json')
        self.assertEqual(response.status_code, 400, response.content)

    def test_export_requires_download_permission(self):
        reader = self._user('export_reader', ['service_list', 'plan_list'])
        self.client.force_authenticate(reader)
        self.assertEqual(self.client.get('/api/service/export/').status_code, 403)
        self.assertEqual(self.client.get('/api/plan/export/').status_code, 403)

        exporter = self._user('exporter', [
            'service_download_excel', 'plan_download_excel'])
        self.client.force_authenticate(exporter)
        self.assertEqual(self.client.get('/api/service/export/').status_code, 200)
        self.assertEqual(self.client.get('/api/plan/export/').status_code, 200)

    def test_service_batches_require_batch_permission(self):
        reader = self._user('service_reader', [
            'servicedetail_list', 'return_product_list'])
        self.client.force_authenticate(reader)
        response = self.client.post('/api/servicedetail/batch/', {}, format='json')
        self.assertEqual(response.status_code, 403, response.content)
        response = self.client.post('/api/return-product/batch/', {}, format='json')
        self.assertEqual(response.status_code, 403, response.content)

        editor = self._user('service_editor', [
            'servicedetail_list', 'servicedetail_batch_add',
            'return_product_list', 'return_product_batch_add'])
        self.client.force_authenticate(editor)
        response = self.client.post('/api/servicedetail/batch/', {}, format='json')
        self.assertEqual(response.status_code, 400, response.content)
        response = self.client.post('/api/return-product/batch/', {}, format='json')
        self.assertEqual(response.status_code, 400, response.content)
