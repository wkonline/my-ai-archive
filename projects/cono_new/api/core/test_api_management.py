from rest_framework.test import APITestCase

from api.core import models
from cono import models as cono_models


class ApiManagementTests(APITestCase):
    def setUp(self):
        department = cono_models.Department.objects.create(title='API管理测试部')
        self.admin = cono_models.User.objects.create(
            username='api_admin', password='x', role='admin',
            id_number='110101199001017777', phone='13800007777',
            address='测试地址', department=department, create_date='2026-01-01')
        self.user = cono_models.User.objects.create(
            username='api_reader', password='x', role='api_reader',
            id_number='110101199001017778', phone='13800007778',
            address='测试地址', department=department, create_date='2026-01-01')
        cono_models.AuthRole.objects.create(
            key='api_reader', name='API只读', permissions=['api_management_list'],
            menus=[])
        self.client.force_authenticate(self.admin)

    def test_create_generates_key_and_secret_once(self):
        response = self.client.post('/api/api-credential/', {
            'name': 'ERP 对接',
            'remark': '测试凭证',
            'is_active': True,
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertTrue(data['app_key'].startswith('ak_'))
        self.assertGreaterEqual(len(data['app_secret']), 20)
        self.assertIn('secret_masked', data)
        self.assertNotIn(data['app_secret'], data['secret_masked'])

        listed = self.client.get('/api/api-credential/').json()['results'][0]
        self.assertEqual(listed['app_key'], data['app_key'])
        self.assertNotIn('app_secret', listed)
        self.assertIn('****', listed['secret_masked'])

    def test_secret_and_reset_actions(self):
        created = self.client.post('/api/api-credential/', {
            'name': '数据看板',
        }, format='json').json()
        credential_id = created['id']

        response = self.client.get(f'/api/api-credential/{credential_id}/secret/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['app_secret'], created['app_secret'])

        response = self.client.post(
            f'/api/api-credential/{credential_id}/reset-secret/')
        self.assertEqual(response.status_code, 200, response.content)
        new_secret = response.json()['app_secret']
        self.assertNotEqual(new_secret, created['app_secret'])

        row = models.ApiCredential.objects.get(pk=credential_id)
        self.assertEqual(row.app_secret, new_secret)

    def test_update_keeps_generated_key_and_secret(self):
        created = self.client.post('/api/api-credential/', {
            'name': '旧名称',
        }, format='json').json()
        credential_id = created['id']

        response = self.client.put(f'/api/api-credential/{credential_id}/', {
            'name': '新名称',
            'is_active': False,
            'remark': '已停用',
        }, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        updated = response.json()
        self.assertEqual(updated['name'], '新名称')
        self.assertEqual(updated['app_key'], created['app_key'])
        row = models.ApiCredential.objects.get(pk=credential_id)
        self.assertEqual(row.app_secret, created['app_secret'])

    def test_expired_credential_is_flagged(self):
        created = self.client.post('/api/api-credential/', {
            'name': '过期凭证',
            'expires_at': '2020-01-01T00:00:00',
        }, format='json').json()
        self.assertTrue(created['expired'])
        self.assertEqual(created['name'], '过期凭证')

    def test_catalog_lists_drf_endpoints(self):
        response = self.client.get('/api/api-credential/catalog/')
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertGreater(data['count'], 0)
        items = data['items']
        contract = next(
            item for item in items
            if item['path'] == '/api/contract/' and item['method'] == 'GET')
        self.assertIn('contract_list', contract['permissions'])
        self.assertTrue(contract['auth_required'])

        detail = next(
            item for item in items
            if item['path'] == '/api/contract/{id}/' and item['method'] == 'DELETE')
        self.assertIn('contract_delete', detail['permissions'])

        public = next(
            item for item in items if item['path'] == '/api/site-title/')
        self.assertFalse(public['auth_required'])

    def test_permissions_are_separate(self):
        self.client.force_authenticate(self.user)
        response = self.client.get('/api/api-credential/')
        self.assertEqual(response.status_code, 200, response.content)
        response = self.client.post('/api/api-credential/', {
            'name': '无权限创建',
        }, format='json')
        self.assertEqual(response.status_code, 403, response.content)

    def test_delete_is_soft(self):
        created = self.client.post('/api/api-credential/', {
            'name': '待删除',
        }, format='json').json()
        response = self.client.delete(
            f"/api/api-credential/{created['id']}/")
        self.assertEqual(response.status_code, 204, response.content)
        self.assertFalse(
            models.ApiCredential.objects.filter(
                pk=created['id'], is_delete=False).exists())
        self.assertTrue(
            models.ApiCredential.objects.filter(
                pk=created['id'], is_delete=True).exists())
