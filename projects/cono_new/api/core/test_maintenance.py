from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from api.core import models
from cono import models as cono_models


class MaintenanceModeTests(APITestCase):
    def setUp(self):
        department = cono_models.Department.objects.create(title='维护模式测试部')
        self.admin = cono_models.User.objects.create(
            username='maintenance_admin', password='x', role='admin',
            id_number='110101199001016666', phone='13800006666',
            address='测试地址', department=department, create_date='2026-01-01')
        self.user = cono_models.User.objects.create(
            username='maintenance_user', password='x', role='upkeeper',
            id_number='110101199001016667', phone='13800006667',
            address='测试地址', department=department, create_date='2026-01-01')
        self.setting = models.SystemSetting.load()
        self.setting.maintenance_mode = True
        self.setting.save()
        self.admin_headers = self._headers(self.admin)
        self.user_headers = self._headers(self.user)

    def _headers(self, user):
        token = RefreshToken.for_user(user).access_token
        return {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def test_non_admin_gets_maintenance_response(self):
        response = self.client.get('/api/auth/menus/', **self.user_headers)
        self.assertEqual(response.status_code, 503, response.content)
        self.assertTrue(response.json()['maintenance'])

    def test_super_admin_is_not_blocked(self):
        response = self.client.get('/api/auth/menus/', **self.admin_headers)
        self.assertEqual(response.status_code, 200, response.content)

    def test_non_admin_cannot_disable_maintenance(self):
        response = self.client.patch(
            '/api/system-setting/1/',
            {'maintenance_mode': False},
            format='json',
            **self.user_headers)
        self.assertEqual(response.status_code, 503, response.content)
        self.setting.refresh_from_db()
        self.assertTrue(self.setting.maintenance_mode)

    def test_super_admin_can_disable_maintenance(self):
        response = self.client.patch(
            '/api/system-setting/1/',
            {'maintenance_mode': False},
            format='json',
            **self.admin_headers)
        self.assertEqual(response.status_code, 200, response.content)
        self.setting.refresh_from_db()
        self.assertFalse(self.setting.maintenance_mode)

        response = self.client.get('/api/auth/menus/', **self.user_headers)
        self.assertEqual(response.status_code, 200, response.content)

    def test_public_site_title_reports_maintenance(self):
        response = self.client.get('/api/site-title/')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()['maintenance_mode'])
