from django.core.cache import cache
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
        self.assertEqual(data['role'], 'upkeeper')
        self.assertTrue(data['role_name'])

        listed = self.client.get('/api/api-credential/').json()['results'][0]
        self.assertEqual(listed['app_key'], data['app_key'])
        self.assertNotIn('app_secret', listed)
        self.assertTrue(listed['secret_hashed'])
        self.assertIn('****', listed['secret_masked'])

    def test_role_is_saved_and_validated(self):
        response = self.client.post('/api/api-credential/', {
            'name': '只读集成',
            'role': 'api_reader',
        }, format='json')
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()['role'], 'api_reader')
        self.assertEqual(response.json()['role_name'], 'API只读')

        response = self.client.post('/api/api-credential/', {
            'name': '无效角色',
            'role': 'missing_role',
        }, format='json')
        self.assertEqual(response.status_code, 400, response.content)

    def test_allowed_ips_validation(self):
        response = self.client.post('/api/api-credential/', {
            'name': '错误白名单',
            'allowed_ips': 'not-an-ip',
        }, format='json')
        self.assertEqual(response.status_code, 400, response.content)

    def test_secret_and_reset_actions(self):
        created = self.client.post('/api/api-credential/', {
            'name': '数据看板',
        }, format='json').json()
        credential_id = created['id']

        response = self.client.get(f'/api/api-credential/{credential_id}/secret/')
        self.assertEqual(response.status_code, 409, response.content)

        response = self.client.post(
            f'/api/api-credential/{credential_id}/reset-secret/')
        self.assertEqual(response.status_code, 200, response.content)
        new_secret = response.json()['app_secret']
        self.assertNotEqual(new_secret, created['app_secret'])

        row = models.ApiCredential.objects.get(pk=credential_id)
        self.assertEqual(row.app_secret, '')
        self.assertTrue(row.app_secret_hash)
        from django.contrib.auth.hashers import check_password
        self.assertTrue(check_password(new_secret, row.app_secret_hash))
        self.assertFalse(check_password(created['app_secret'], row.app_secret_hash))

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
        self.assertEqual(row.app_secret, '')
        from django.contrib.auth.hashers import check_password
        self.assertTrue(check_password(created['app_secret'], row.app_secret_hash))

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

        refresh = next(
            item for item in items
            if item['path'] == '/api/auth/refresh/' and item['method'] == 'POST')
        self.assertFalse(refresh['auth_required'])
        backup = next(
            item for item in items
            if item['path'] == '/api/backup/list/' and item['method'] == 'GET')
        self.assertIn('backup_database', backup['permissions'])

    def test_catalog_entries_have_descriptions(self):
        response = self.client.get('/api/api-credential/catalog/')
        self.assertEqual(response.status_code, 200, response.content)
        items = response.json()['items']
        missing = [
            (item['method'], item['path'])
            for item in items if not item['description']]
        self.assertEqual(missing, [])

        stats = next(
            item for item in items
            if item['path'] == '/api/contract/stats/' and item['method'] == 'GET')
        self.assertIn('统计', stats['description'])
        import_row = next(
            item for item in items
            if item['path'] == '/api/invoice/import/' and item['method'] == 'POST')
        self.assertIn('导入', import_row['description'])
        contract_list = next(
            item for item in items
            if item['path'] == '/api/contract/' and item['method'] == 'GET')
        self.assertIn('列表', contract_list['description'])

    def test_catalog_reflects_actual_methods(self):
        response = self.client.get('/api/api-credential/catalog/')
        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['items']
        indexed = {(row['method'], row['path']) for row in rows}

        self.assertIn(('GET', '/api/project-progress/'), indexed)
        self.assertNotIn(('POST', '/api/project-progress/'), indexed)
        self.assertNotIn(('DELETE', '/api/project-progress/{id}/'), indexed)
        self.assertNotIn(
            ('DELETE', '/api/power-model/config/versions/{id}/'), indexed)
        self.assertNotIn(('POST', '/api/menu-columns/'), indexed)
        self.assertNotIn(('DELETE', '/api/menu-columns/{id}/'), indexed)
        self.assertNotIn(('DELETE', '/api/system-setting/{id}/'), indexed)
        self.assertNotIn(('DELETE', '/api/flow-archive/{id}/'), indexed)
        self.assertNotIn(('POST', '/api/log/'), indexed)
        self.assertNotIn(('DELETE', '/api/log/{id}/'), indexed)
        self.assertNotIn(('DELETE', '/api/company/{id}/'), indexed)

    def test_removed_unused_actions_are_not_exposed(self):
        for method, path in (
            ('GET', '/api/auth-role/stats/'),
            ('GET', '/api/customer/export/'),
            ('GET', '/api/product/export/'),
            ('GET', '/api/productcategory/export/'),
            ('POST', '/api/productcategory/batch/'),
            ('GET', '/api/invoice/template/'),
        ):
            response = getattr(self.client, method.lower())(path)
            self.assertIn(response.status_code, (404, 405), (method, path))

    def test_company_delete_is_disabled(self):
        company = cono_models.MyCompany.objects.create(company_name='测试公司')
        response = self.client.delete(f'/api/company/{company.id}/')
        self.assertEqual(response.status_code, 405, response.content)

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


class ApiKeyAuthenticationTests(APITestCase):
    def setUp(self):
        cache.clear()
        department = cono_models.Department.objects.create(title='API Key测试部')
        self.admin = cono_models.User.objects.create(
            username='api_key_admin', password='x', role='admin',
            id_number='110101199001018888', phone='13800008888',
            address='测试地址', department=department, create_date='2026-01-01')
        cono_models.AuthRole.objects.create(
            key='api_contract_reader', name='合同只读',
            permissions=['contract_list'], menus=[])
        self.credential = models.ApiCredential.objects.create(
            name='合同集成', app_key='ak_test_contract', app_secret='secret_contract',
            role='api_contract_reader', created_by=self.admin)

    def _use_key(self, secret='secret_contract'):
        self.client.credentials(
            HTTP_X_API_KEY=self.credential.app_key,
            HTTP_X_API_SECRET=secret)

    def test_valid_key_authenticates_with_credential_role(self):
        self._use_key()
        response = self.client.get('/api/contract/')
        self.assertEqual(response.status_code, 200, response.content)
        self.credential.refresh_from_db()
        self.assertIsNotNone(self.credential.last_used_at)

        # 创建人是 admin，但凭证角色只有 contract_list，不能访问客户列表。
        response = self.client.get('/api/customer/')
        self.assertEqual(response.status_code, 403, response.content)

    def test_wrong_secret_is_rejected(self):
        self._use_key(secret='wrong')
        response = self.client.get('/api/contract/')
        self.assertEqual(response.status_code, 401, response.content)

    def test_legacy_plaintext_secret_still_works(self):
        models.ApiCredential.objects.filter(pk=self.credential.pk).update(
            app_secret='legacy_plain', app_secret_hash='')
        self._use_key(secret='legacy_plain')
        response = self.client.get('/api/contract/')
        self.assertEqual(response.status_code, 200, response.content)

    def test_missing_secret_is_rejected(self):
        self.client.credentials(HTTP_X_API_KEY=self.credential.app_key)
        response = self.client.get('/api/contract/')
        self.assertEqual(response.status_code, 401, response.content)

    def test_inactive_credential_is_rejected(self):
        self.credential.is_active = False
        self.credential.save(update_fields=['is_active'])
        self._use_key()
        response = self.client.get('/api/contract/')
        self.assertEqual(response.status_code, 401, response.content)

    def test_expired_credential_is_rejected(self):
        from datetime import timedelta
        from django.utils import timezone
        self.credential.expires_at = timezone.now() - timedelta(minutes=1)
        self.credential.save(update_fields=['expires_at'])
        self._use_key()
        response = self.client.get('/api/contract/')
        self.assertEqual(response.status_code, 401, response.content)

    def test_deleted_credential_is_rejected(self):
        self.credential.is_delete = True
        self.credential.save(update_fields=['is_delete'])
        self._use_key()
        response = self.client.get('/api/contract/')
        self.assertEqual(response.status_code, 401, response.content)

    def test_forwarded_for_header_cannot_spoof_ip_allowlist(self):
        self.credential.allowed_ips = '10.0.0.5'
        self.credential.save(update_fields=['allowed_ips'])
        self._use_key()
        response = self.client.get(
            '/api/contract/', HTTP_X_FORWARDED_FOR='10.0.0.5')
        self.assertEqual(response.status_code, 403, response.content)

        response = self.client.get(
            '/api/contract/', HTTP_X_REAL_IP='10.0.0.5')
        self.assertEqual(response.status_code, 200, response.content)

    def test_rate_limit_is_enforced_per_credential(self):
        self.credential.rate_limit_per_minute = 2
        self.credential.save(update_fields=['rate_limit_per_minute'])
        self._use_key()
        self.assertEqual(self.client.get('/api/contract/').status_code, 200)
        self.assertEqual(self.client.get('/api/contract/').status_code, 200)
        response = self.client.get('/api/contract/')
        self.assertEqual(response.status_code, 429, response.content)

    def test_ip_whitelist_supports_cidr(self):
        self.credential.allowed_ips = '10.0.0.0/8'
        self.credential.save(update_fields=['allowed_ips'])
        self._use_key()
        response = self.client.get('/api/contract/', REMOTE_ADDR='10.1.2.3')
        self.assertEqual(response.status_code, 200, response.content)
        response = self.client.get('/api/contract/', REMOTE_ADDR='192.168.1.5')
        self.assertEqual(response.status_code, 403, response.content)

    def test_api_key_works_on_function_view(self):
        cono_models.AuthRole.objects.create(
            key='api_backup', name='备份只读',
            permissions=['backup_database'], menus=[])
        credential = models.ApiCredential.objects.create(
            name='备份集成', app_key='ak_test_backup', app_secret='secret_backup',
            role='api_backup', created_by=self.admin)
        self.client.credentials(
            HTTP_X_API_KEY=credential.app_key,
            HTTP_X_API_SECRET='secret_backup')
        response = self.client.get('/api/database/info/')
        self.assertEqual(response.status_code, 200, response.content)


class ApiCredentialRoleEscalationTests(APITestCase):
    def setUp(self):
        department = cono_models.Department.objects.create(title='凭证提权测试部')
        cono_models.AuthRole.objects.create(
            key='api_manager', name='API管理员',
            permissions=['api_management_list', 'api_management_edit'], menus=[])
        self.user = cono_models.User.objects.create(
            username='api_manager_user', password='x', role='api_manager',
            id_number='110101199001018887', phone='13800008887',
            address='测试地址', department=department, create_date='2026-01-01')
        self.credential = models.ApiCredential.objects.create(
            name='普通凭证', app_key='ak_manager_test', app_secret='secret_manager',
            role='upkeeper', created_by=self.user)
        self.client.force_authenticate(self.user)

    def test_non_admin_cannot_escalate_credential_role(self):
        response = self.client.put(
            f'/api/api-credential/{self.credential.id}/',
            {'name': '普通凭证', 'role': 'admin'}, format='json')
        self.assertEqual(response.status_code, 400, response.content)
        self.credential.refresh_from_db()
        self.assertEqual(self.credential.role, 'upkeeper')
