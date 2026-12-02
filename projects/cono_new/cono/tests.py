"""老系统操作日志（cono_userlog）的回归测试。

日志中间件按 url_name 白名单记录写操作，新增路由时最容易漏掉的是
「列表页顺带接受的 POST」——模板里用 AJAX 提交到 /xxx/list/，而
_WRITE_URL_NAMES 往往只登记了 /xxx/add/，操作就永远查不到。
"""
from django.test import Client, TestCase

from cono import models
from cono.tools.middleware import _FORM_RENDER_ONLY_GET, _WRITE_URL_NAMES


class DepartmentListLogTests(TestCase):
    """部门列表页内联新增：写库必须留痕，GET 不能留痕。"""

    def setUp(self):
        self.department = models.Department.objects.create(title='日志测试部')
        self.user = models.User.objects.create(
            username='log_tester', password='x', role='admin',
            id_number='110101199001010011', phone='13800000000',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        self.client = Client(raise_request_exception=False)
        session = self.client.session
        session['info'] = {
            'id': self.user.id,
            'username': self.user.username,
            'role': self.user.role,
        }
        session.save()

    def tearDown(self):
        models.Department.objects.filter(title='日志回归测试部门').delete()
        models.UserLog.objects.filter(user_id=self.user.id).delete()
        # User 对 Department 是 PROTECT，必须先删员工再删部门
        self.user.delete()
        models.Department.objects.filter(id=self.department.id).delete()

    def test_inline_create_is_logged(self):
        before = models.UserLog.objects.count()

        response = self.client.post('/department/list/', {'title': '日志回归测试部门'})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(models.Department.objects.filter(
            title='日志回归测试部门').exists())
        self.assertEqual(models.UserLog.objects.count() - before, 1)
        self.assertEqual(
            models.UserLog.objects.order_by('-id').first().action, '/department/list/')

    def test_list_get_is_not_logged(self):
        before = models.UserLog.objects.count()

        response = self.client.get('/department/list/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(models.UserLog.objects.count() - before, 0)


class WriteWhitelistConsistencyTests(TestCase):
    """白名单与排除集合必须自洽，否则记录规则会失效。"""

    def test_form_render_only_subset_of_write_names(self):
        # _FORM_RENDER_ONLY_GET 只对白名单里的条目生效；多出来的条目说明
        # 白名单漏了对应路由，那些 GET 会照记（比如每次打开列表都记一条）。
        stale = _FORM_RENDER_ONLY_GET - _WRITE_URL_NAMES
        self.assertFalse(stale, '这些 url_name 已不在白名单里: {}'.format(sorted(stale)))
