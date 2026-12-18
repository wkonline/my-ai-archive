from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from cono import models


class DatabaseManagementApiTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='数据库管理测试部')
        self.role = models.AuthRole.objects.create(
            key='db_backup_operator', name='数据库备份员',
            permissions=['backup_database', 'restore_database'], menus=[])
        self.user = models.User.objects.create(
            username='db_backup_operator', password='x', role=self.role.key,
            id_number='110101199001018888', phone='13800008888',
            address='测试地址', department=department, create_date='2026-01-01')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def test_info_returns_current_and_standby(self):
        response = self.client.get('/api/database/info/', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertIn('current', data)
        self.assertIn('standby', data)
        self.assertIn('primary', data)
        self.assertIn('is_on_primary', data)
        self.assertFalse(data['can_switch'])

    def test_switch_requires_system_setting_edit(self):
        response = self.client.post(
            '/api/database/switch/',
            {'target': 'standby', 'root_password': 'x'},
            format='json', **self.auth)
        self.assertEqual(response.status_code, 403, response.content)
