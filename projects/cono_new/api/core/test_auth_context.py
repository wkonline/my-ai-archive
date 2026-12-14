from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from cono import models


class AuthContextRefreshTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='菜单刷新测试部')
        self.role = models.AuthRole.objects.create(
            key='menu_refresh_tester', name='菜单刷新测试角色',
            permissions=[], menus=[{'title': '旧栏目', 'url': '/old'}])
        self.user = models.User.objects.create(
            username='menu_refresh_tester', password='x', role=self.role.key,
            id_number='110101199001012222', phone='13800002222',
            address='测试地址', department=department, create_date='2026-01-01')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def test_new_menu_is_returned_without_relogin(self):
        first = self.client.get('/api/auth/menus/', **self.auth)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(
            [item['title'] for item in first.json()['menus']], ['旧栏目'])

        self.role.menus = [
            {'title': '旧栏目', 'url': '/old'},
            {'title': '新增栏目', 'url': '/new'},
        ]
        self.role.save(update_fields=['menus'])

        second = self.client.get('/api/auth/menus/', **self.auth)
        self.assertEqual(second.status_code, 200)
        self.assertIn('新增栏目', [item['title'] for item in second.json()['menus']])
