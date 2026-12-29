"""老系统操作日志（cono_userlog）的回归测试。

日志中间件按 url_name 白名单记录写操作，新增路由时最容易漏掉的是
「列表页顺带接受的 POST」——模板里用 AJAX 提交到 /xxx/list/，而
_WRITE_URL_NAMES 往往只登记了 /xxx/add/，操作就永远查不到。
"""
import datetime

from django.conf import settings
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


class HomeRecentCustomerTests(TestCase):
    """首页最新回款/发票的客户必须从合同读取。

    invoice.customer / collection.customer 已删除，首页若继续
    select_related('customer') 会直接 500。
    """

    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='首页回归测试部')
        cls.user = models.User.objects.create(
            username='home_tester', password='x', role='admin',
            id_number='110101199001010088', phone='13800000000',
            address='测试地址', department=department,
            create_date='2024-01-01')
        cls.customer = models.Customer.objects.create(
            company_name='首页回归客户', saler=cls.user)
        cls.contract = models.Contract.objects.create(
            date=datetime.date(2026, 1, 10), customer=cls.customer,
            contract_number='HOME-1', total_price=100)
        models.Collection.objects.create(
            contract=cls.contract, date=datetime.date(2026, 1, 11),
            amount=10)
        models.Invoice.objects.create(
            date=datetime.date(2026, 1, 12), contract=cls.contract,
            invoice_number='HOME-INV-1', amount=20, invoice_man=cls.user)

    def test_home_renders_recent_collections_and_invoices(self):
        client = Client()
        session = client.session
        session['info'] = {
            'id': self.user.id,
            'username': self.user.username,
            'role': self.user.role,
        }
        session.save()

        response = client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '首页回归客户')
        self.assertContains(response, '产品报价单')
        self.assertContains(response, 'API管理')
        new_app = settings.NEW_APP_URL.rstrip('/')
        self.assertContains(response, new_app + '/quotation')
        self.assertContains(response, new_app + '/api-management')
        # 顶栏常驻新版入口和首页引导弹窗
        self.assertContains(response, '新版系统')
        self.assertContains(response, '推荐')
        self.assertContains(response, '新版系统已上线')
        self.assertContains(response, '进入新版')
        self.assertContains(response, '继续使用老版')
        self.assertContains(response, '不再提示')
        self.assertContains(response, 'new-app-modal')
        self.assertContains(response, '经营分析')
        self.assertContains(response, '近12个月回款与开票')
        self.assertContains(response, '生产计划状态')
        self.assertContains(response, '本年度产品分类销售')
        self.assertContains(response, '全站栏目')
        self.assertContains(response, '业务动态')
        self.assertContains(response, 'financeChart')
        self.assertContains(response, 'planChart')
        self.assertContains(response, 'categoryChart')
        self.assertNotContains(response, 'new-app-banner')
        self.assertNotContains(response, '尝鲜版')


class LegacyNewOnlyMenuTests(TestCase):
    """老系统角色菜单是存量数据，新增的新版栏目要按权限补进来。"""

    @classmethod
    def setUpTestData(cls):
        department = models.Department.objects.create(title='新版栏目测试部')
        cls.user = models.User.objects.create(
            username='saler_menu_tester', password='x', role='saler',
            id_number='110101199001010099', phone='13800000000',
            address='测试地址', department=department,
            create_date='2024-01-01')
        models.AuthRole.objects.create(
            key='saler', name='销售', permissions=['quotation_list'], menus=[])

    def test_quotation_menu_is_added_from_settings_when_role_menus_are_stale(self):
        client = Client()
        session = client.session
        session['info'] = {
            'id': self.user.id,
            'username': self.user.username,
            'role': self.user.role,
        }
        session.save()

        response = client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '产品报价单')
        self.assertNotContains(response, 'API管理')


class WriteWhitelistConsistencyTests(TestCase):
    """白名单与排除集合必须自洽，否则记录规则会失效。"""

    def test_form_render_only_subset_of_write_names(self):
        # _FORM_RENDER_ONLY_GET 只对白名单里的条目生效；多出来的条目说明
        # 白名单漏了对应路由，那些 GET 会照记（比如每次打开列表都记一条）。
        stale = _FORM_RENDER_ONLY_GET - _WRITE_URL_NAMES
        self.assertFalse(stale, '这些 url_name 已不在白名单里: {}'.format(sorted(stale)))
