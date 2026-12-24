from rest_framework.test import APITestCase

from api.core.models import MenuColumn
from cono import models


class MenuColumnTests(APITestCase):
    def setUp(self):
        department = models.Department.objects.create(title='栏目管理测试部')
        self.admin = models.User.objects.create(
            username='menu_column_admin', password='x', role='admin',
            id_number='110101199001017777', phone='13800007777',
            address='测试地址', department=department,
            create_date='2026-01-01')
        self.client.force_authenticate(self.admin)

    def _items(self):
        response = self.client.get('/api/menu-columns/')
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def _by_path(self):
        return {item['path']: item for item in self._items()}

    def test_defaults_include_all_levels(self):
        items = self._items()
        by_path = {item['path']: item for item in items}
        self.assertEqual(by_path['group:business']['title'], '业务单据')
        self.assertEqual(by_path['/contract']['title'], '合同管理')
        self.assertEqual(
            by_path['/contract']['parent_path'], 'group:business')
        self.assertEqual(by_path['/menu-columns']['title'], '栏目管理')
        self.assertEqual(by_path['/database']['title'], '数据库管理')
        self.assertEqual(by_path['/api-management']['title'], 'API管理')
        self.assertEqual(
            by_path['/api-management']['parent_path'], 'group:system')
        self.assertNotIn('/product-category', by_path)

    def test_rename_does_not_change_path(self):
        item = self._by_path()['/contract']
        response = self.client.patch(
            '/api/menu-columns/{}/'.format(item['id']),
            {'title': '合同台账'}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        updated = self._by_path()['/contract']
        self.assertEqual(updated['title'], '合同台账')
        self.assertEqual(updated['path'], '/contract')

    def test_hide_column(self):
        item = self._by_path()['/contract']
        response = self.client.patch(
            '/api/menu-columns/{}/'.format(item['id']),
            {'is_visible': False}, format='json')
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(self._by_path()['/contract']['is_visible'])

    def test_reorder_siblings(self):
        by_path = self._by_path()
        children = [
            item for item in by_path.values()
            if item['parent_path'] == 'group:business'
        ]
        children.sort(key=lambda item: item['sort'])
        reversed_ids = [item['id'] for item in reversed(children)]

        response = self.client.post(
            '/api/menu-columns/reorder/',
            {'parent_path': 'group:business', 'ids': reversed_ids},
            format='json')
        self.assertEqual(response.status_code, 200, response.content)
        reordered = sorted(
            [item for item in self._items()
             if item['parent_path'] == 'group:business'],
            key=lambda item: item['sort'])
        self.assertEqual(
            [item['id'] for item in reordered], reversed_ids)

    def test_any_authenticated_user_can_read(self):
        role = models.AuthRole.objects.create(
            key='menu_column_reader', name='栏目读取角色',
            permissions=[], menus=[])
        user = models.User.objects.create(
            username='menu_column_reader', password='x', role=role.key,
            id_number='110101199001019999', phone='13800009999',
            address='测试地址', department=self.admin.department,
            create_date='2026-01-01')
        self.client.force_authenticate(user)

        self.assertEqual(self.client.get('/api/menu-columns/').status_code, 200)

    def test_permission_options_follow_current_column_names(self):
        item = self._by_path()['/contract']
        response = self.client.patch(
            '/api/menu-columns/{}/'.format(item['id']),
            {'title': '合同台账'}, format='json')
        self.assertEqual(response.status_code, 200, response.content)

        response = self.client.get('/api/auth-role/permission-options/')
        self.assertEqual(response.status_code, 200, response.content)
        groups = response.json()['menu_groups']
        items = {
            item['title']: item
            for group in groups for item in group.get('items', [])
        }
        self.assertEqual(items['合同管理']['display_title'], '合同台账')
        self.assertEqual(items['合同管理']['path'], '/contract')
        # CONO_MENU 的 canonical title 与栏目显示名不同，权限页要显示后者
        self.assertEqual(items['数据备份']['display_title'], '数据库管理')
        self.assertEqual(items['系统设置']['display_title'], '基本设置')

    def test_read_only_user_cannot_rename(self):
        role = models.AuthRole.objects.create(
            key='menu_column_viewer', name='栏目查看角色',
            permissions=['systemsetting_show'], menus=[])
        user = models.User.objects.create(
            username='menu_column_viewer', password='x', role=role.key,
            id_number='110101199001018888', phone='13800008888',
            address='测试地址', department=self.admin.department,
            create_date='2026-01-01')
        self.client.force_authenticate(user)

        item = self._by_path()['/contract']
        response = self.client.patch(
            '/api/menu-columns/{}/'.format(item['id']),
            {'title': '不能改'}, format='json')
        self.assertEqual(response.status_code, 403, response.content)
        self.assertEqual(MenuColumn.objects.get(path='/contract').title, '合同管理')
