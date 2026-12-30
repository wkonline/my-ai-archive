import os
import shutil
import tempfile
from unittest.mock import patch

from django.test import override_settings
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from cono import models
from cono.tools.password import hash_password


class MediaAccessTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='媒体测试部')
        cls.user = models.User.objects.create(
            username='media_tester', password=hash_password('secret123'),
            role='admin', id_number='110101199001013333',
            phone='13800003333', address='测试地址',
            department=department, create_date='2026-01-01')

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.media_root, 'contract'), exist_ok=True)
        with open(os.path.join(self.media_root, 'contract', 'test.txt'), 'w') as f:
            f.write('media content')
        self.settings_override = override_settings(MEDIA_ROOT=self.media_root)
        self.settings_override.enable()

    def tearDown(self):
        self.settings_override.disable()
        shutil.rmtree(self.media_root, ignore_errors=True)

    def _login(self):
        with patch('api.core.views.auth.verify_captcha', return_value=True):
            return self.client.post('/api/auth/login/', {
                'username': 'media_tester',
                'password': 'secret123',
                'captcha_key': 'k',
                'captcha_code': 'c',
            })

    def test_anonymous_media_is_rejected(self):
        response = self.client.get('/api/media/contract/test.txt')
        self.assertEqual(response.status_code, 401)

    def test_login_sets_media_cookie_and_cookie_can_read(self):
        login = self._login()
        self.assertEqual(login.status_code, 200, login.data)
        self.assertIn('cono_media', login.cookies)

        response = self.client.get('/api/media/contract/test.txt')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'media content')

    def test_jwt_header_can_read_media(self):
        token = RefreshToken.for_user(self.user).access_token
        response = self.client.get(
            '/api/media/contract/test.txt',
            HTTP_AUTHORIZATION='Bearer {}'.format(token))
        self.assertEqual(response.status_code, 200)

    def test_logout_clears_media_cookie(self):
        self._login()
        response = self.client.post('/api/auth/logout/')
        self.assertEqual(response.status_code, 204)
        self.assertIn('cono_media', response.cookies)

        media = self.client.get('/api/media/contract/test.txt')
        self.assertEqual(media.status_code, 401)

    def test_signed_url_allows_native_image_components(self):
        from api.core.media_access import sign_media_url
        url = sign_media_url('contract/test.txt')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'media content')

    def test_tampered_signed_url_is_rejected(self):
        from api.core.media_access import sign_media_url
        url = sign_media_url('contract/test.txt')
        response = self.client.get(url.replace('contract/test.txt', 'contract/other.txt'))
        self.assertEqual(response.status_code, 401)

    def test_x_accel_redirect_is_used_when_configured(self):
        token = RefreshToken.for_user(self.user).access_token
        with override_settings(MEDIA_X_ACCEL_PREFIX='/_protected_media/'):
            response = self.client.get(
                '/api/media/contract/test.txt',
                HTTP_AUTHORIZATION='Bearer {}'.format(token))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response['X-Accel-Redirect'], '/_protected_media/contract/test.txt')

    def test_legacy_session_can_read_media(self):
        session = self.client.session
        session['info'] = {'id': self.user.pk, 'username': self.user.username,
                           'role': self.user.role}
        session.save()

        response = self.client.get('/api/media/contract/test.txt')
        self.assertEqual(response.status_code, 200)
