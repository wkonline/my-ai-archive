from unittest.mock import patch

from rest_framework.test import APITestCase

from cono import models
from cono.tools.password import PRODUCTION_SALT, hash_password, md5_hash


class LoginPasswordMigrationTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='登录密码测试部')
        self.user = models.User.objects.create(
            username='login_tester', password=hash_password('secret123'),
            role='admin', id_number='110101199001014444',
            phone='13800004444', address='测试地址',
            department=department, create_date='2026-01-01')

    def _login(self, password):
        with patch('api.core.views.auth.verify_captcha', return_value=True):
            return self.client.post('/api/auth/login/', {
                'username': 'login_tester',
                'password': password,
                'captcha_key': 'k',
                'captcha_code': 'c',
            })

    def test_legacy_salt_is_upgraded_after_login(self):
        models.User.objects.filter(pk=self.user.pk).update(
            password=md5_hash(PRODUCTION_SALT, 'secret123'))
        response = self._login('secret123')
        self.assertEqual(response.status_code, 200, response.content)

        self.user.refresh_from_db()
        self.assertEqual(self.user.password, hash_password('secret123'))

    def test_plaintext_password_is_upgraded_after_login(self):
        models.User.objects.filter(pk=self.user.pk).update(password='secret123')
        response = self._login('secret123')
        self.assertEqual(response.status_code, 200, response.content)

        self.user.refresh_from_db()
        self.assertEqual(self.user.password, hash_password('secret123'))

    def test_password_hash_itself_cannot_be_used_to_login(self):
        stored = hash_password('secret123')
        response = self._login(stored)
        self.assertEqual(response.status_code, 401)
