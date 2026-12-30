"""新版 API 操作日志中间件的回归测试。

这条链路此前没有任何测试。它一旦坏掉，表现是「新系统上的操作一条都不进
日志」，而失败被吞掉、页面一切正常，很难从现象反推原因。
"""
import os
import shutil
import tempfile
from io import BytesIO
from unittest.mock import patch
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework_simplejwt.tokens import RefreshToken

from cono import models
from api.core import middleware as log_middleware


class OperationLogMiddlewareTests(TestCase):
    def setUp(self):
        department = models.Department.objects.create(title='日志测试部')
        self.user = models.User.objects.create(
            username='api_log_tester', password='x', role='admin',
            id_number='110101199001010022', phone='13800000001',
            address='测试地址', department=department,
            create_date='2024-01-01')
        self.department = department
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def tearDown(self):
        # User 对 Department 是 PROTECT：先清掉接口建出来的部门与本人日志，
        # 再删员工，最后才能删员工所属的部门。
        models.Department.objects.filter(title='API日志测试部门').delete()
        models.UserLog.objects.filter(user_id=self.user.id).delete()
        self.user.delete()
        models.Department.objects.filter(id=self.department.id).delete()

    def _post_department(self, title='API日志测试部门'):
        return self.client.post(
            '/api/department/',
            data={'title': title},
            content_type='application/json',
            **self.auth)

    def test_write_request_is_logged(self):
        before = models.UserLog.objects.count()

        response = self._post_department()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(models.UserLog.objects.count() - before, 1)
        log = models.UserLog.objects.order_by('-id').first()
        self.assertEqual(log.user_id, self.user.id)
        self.assertEqual(log.action, 'POST /api/department/')

    def test_read_request_is_not_logged(self):
        before = models.UserLog.objects.count()

        response = self.client.get('/api/department/', **self.auth)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(models.UserLog.objects.count() - before, 0)

    def test_failed_request_is_not_logged(self):
        before = models.UserLog.objects.count()

        # 缺 title，序列化校验失败返回 400
        response = self.client.post(
            '/api/department/', data={},
            content_type='application/json', **self.auth)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(models.UserLog.objects.count() - before, 0)

    def test_login_endpoint_is_not_logged(self):
        before = models.UserLog.objects.count()
        self.client.post('/api/auth/login/', data={},
                         content_type='application/json')
        self.assertEqual(models.UserLog.objects.count() - before, 0)

    def test_cleanup_failure_does_not_drop_the_log(self):
        """清理失败不能连带把本次日志丢掉（旧写法两者同在一个 try 里）。"""
        before = models.UserLog.objects.count()

        with patch.object(log_middleware, 'cleanup_expired_user_logs_daily',
                          side_effect=RuntimeError('boom')):
            response = self._post_department()

        self.assertEqual(response.status_code, 201)
        self.assertEqual(models.UserLog.objects.count() - before, 1)

    def test_write_failure_is_logged_not_raised(self):
        """写日志失败不能让已成功的业务操作变 500，但必须留下堆栈。"""
        with patch.object(models.UserLog.objects, 'create',
                          side_effect=RuntimeError('db down')):
            with self.assertLogs('api.core.middleware', level='ERROR') as captured:
                response = self._post_department()

        self.assertEqual(response.status_code, 201)
        self.assertTrue(any('failed to write operation log' in m
                            for m in captured.output))


class PageViewLogTests(TestCase):
    """前端路由上报的页面浏览日志。"""

    def setUp(self):
        self.department = models.Department.objects.create(title='页面日志测试部')
        self.user = models.User.objects.create(
            username='page_view_tester', password='x', role='admin',
            id_number='110101199001010033', phone='13800000002',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def tearDown(self):
        models.UserLog.objects.filter(user_id=self.user.id).delete()
        self.user.delete()
        models.Department.objects.filter(id=self.department.id).delete()

    def _post(self, payload):
        return self.client.post('/api/log/page-view/', data=payload,
                                content_type='application/json', **self.auth)

    def test_log_crud_write_methods_are_rejected(self):
        log = models.UserLog.objects.create(
            user=self.user, action='原始日志', ip='127.0.0.1')
        cases = (
            ('post', '/api/log/', {'action': '手工新增'}),
            ('put', f'/api/log/{log.id}/', {'action': '修改'}),
            ('patch', f'/api/log/{log.id}/', {'action': '修改'}),
        )
        for method, path, payload in cases:
            response = getattr(self.client, method)(
                path, data=payload, content_type='application/json', **self.auth)
            self.assertEqual(response.status_code, 405, (method, path))
        response = self.client.delete(f'/api/log/{log.id}/', **self.auth)
        self.assertEqual(response.status_code, 405)
        log.refresh_from_db()
        self.assertEqual(log.action, '原始日志')

    def test_page_view_is_logged_once(self):
        """上报一次只留一条，且不能被中间件再记一条 POST /api/log/page-view/。"""
        before = models.UserLog.objects.count()

        response = self._post({'path': '/contract', 'title': '合同管理'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(models.UserLog.objects.count() - before, 1)
        log = models.UserLog.objects.order_by('-id').first()
        self.assertEqual(log.action, '查看 合同管理（/contract）')
        self.assertEqual(log.user_id, self.user.id)

    def test_page_view_without_title(self):
        response = self._post({'path': '/contract'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(models.UserLog.objects.order_by('-id').first().action,
                         '查看 /contract')

    def test_invalid_path_is_rejected(self):
        for bad in ({'path': 'contract'}, {'path': ''}, {},
                    {'path': '/' + 'a' * 200}):
            before = models.UserLog.objects.count()
            response = self._post(bad)
            self.assertEqual(response.status_code, 400, bad)
            self.assertEqual(models.UserLog.objects.count() - before, 0, bad)

    def test_write_failure_does_not_break_page(self):
        """页面浏览是附带记录，写库失败不能让接口 500。"""
        with patch.object(models.UserLog.objects, 'create',
                          side_effect=RuntimeError('db down')):
            with self.assertLogs('api.core.views.system', level='ERROR'):
                response = self._post({'path': '/contract'})
        self.assertEqual(response.status_code, 200)


class MiddlewareUserResolutionTests(TestCase):
    """中间件读 request.user 的方式，决定未认证请求会不会拖垮成功请求。"""

    def setUp(self):
        self.department = models.Department.objects.create(title='用户解析测试部')
        self.user = models.User.objects.create(
            username='resolve_tester', password='x', role='admin',
            id_number='110101199001010044', phone='13800000003',
            address='测试地址', department=self.department,
            create_date='2024-01-01')

    def tearDown(self):
        models.UserLog.objects.filter(user_id=self.user.id).delete()
        self.user.delete()
        models.Department.objects.filter(id=self.department.id).delete()

    def test_lazy_user_failure_does_not_raise(self):
        """未认证请求上的 SimpleLazyObject 一旦被解析（isinstance 就会触发）会去查
        auth_user 表，数据库抖动时抛异常。中间件在视图成功返回后才执行，异常外泄
        会让一次成功的业务操作变成 500，所以这里必须只记 warning、不抛。"""
        from django.utils.functional import SimpleLazyObject

        def factory():
            raise RuntimeError('auth_user 不可达')

        class FakeRequest:
            method = 'POST'
            path = '/api/anything/'
            META = {}

        request = FakeRequest()
        request.user = SimpleLazyObject(factory)

        class FakeResponse:
            status_code = 200

        # 不抛异常即通过
        with self.assertLogs('api.core.middleware', level='WARNING'):
            log_middleware.OperationLogMiddleware(
                lambda r: FakeResponse())._record(request, FakeResponse())


class ContractAmountValidationTests(TestCase):
    """新增合同金额为 0 时必须拒绝，避免忘填单价后生成零金额合同。"""

    def setUp(self):
        self.department = models.Department.objects.create(title='合同金额测试部')
        self.user = models.User.objects.create(
            username='contract_tester', password='x', role='admin',
            id_number='110101199001010055', phone='13800000004',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}
        self.warehouse = models.Warehouse.objects.create(
            name='合同测试仓库', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='合同测试产品')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='CONTRACT-TEST-1',
            warehouse=self.warehouse)
        self.customer = models.Customer.objects.create(
            company_name='合同测试客户', saler=self.user)

    def _post_contract(self, price):
        return self.client.post(
            '/api/contract/',
            data={
                'date': '2024-01-01',
                'customer': self.customer.id,
                'contract_number': 'CONTRACT-TEST-{}'.format(price),
                'products': [{
                    'category': self.category.id,
                    'product': self.product.id,
                    'contract_type': 'sale',
                    'quantity': 1,
                    'price': price,
                }],
            },
            content_type='application/json',
            **self.auth)

    def test_zero_amount_contract_is_rejected(self):
        response = self._post_contract('0')

        self.assertEqual(response.status_code, 400)
        self.assertIn('合同金额不能为 0', response.json()['detail'])
        self.assertFalse(models.Contract.objects.filter(
            contract_number='CONTRACT-TEST-0').exists())

    def test_positive_amount_contract_is_accepted(self):
        response = self._post_contract('100.00')

        self.assertEqual(response.status_code, 201)
        contract = models.Contract.objects.get(
            contract_number='CONTRACT-TEST-100.00')
        self.assertEqual(contract.total_price, Decimal('100.00'))


class InvoiceBatchImportTests(TestCase):
    """批量导入发票时，开票人应为当前登录用户，而不是 id 最小的默认用户。"""

    def setUp(self):
        self.department = models.Department.objects.create(title='发票导入测试部')
        self.default_user = models.User.objects.create(
            username='default_invoice_man', password='x', role='upkeeper',
            id_number='110101199001010066', phone='13800000005',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        self.user = models.User.objects.create(
            username='invoice_importer', password='x', role='admin',
            id_number='110101199001010077', phone='13800000006',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}
        self.customer = models.Customer.objects.create(
            company_name='发票导入客户', saler=self.user)
        self.contract = models.Contract.objects.create(
            order_number=1, date='2024-01-01', customer=self.customer,
            contract_number='INVOICE-IMPORT-1', quantity=1,
            total_price=Decimal('100.00'))

    def test_import_uses_current_user_as_invoice_man(self):
        import pandas as pd
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile

        frame = pd.DataFrame([{
            '发票号码': 'INV-IMPORT-1',
            '订单单号': 'INVOICE-IMPORT-1',
            '购货单位': '发票导入客户',
            '日期': '2024-01-02',
            '开票金额': 50,
        }])
        buffer = BytesIO()
        frame.to_excel(buffer, index=False, engine='openpyxl')
        upload = SimpleUploadedFile(
            'invoice.xlsx', buffer.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

        response = self.client.post(
            '/api/invoice/import/', data={'file': upload}, **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['success'], 1)
        invoice = models.Invoice.objects.get(invoice_number='INV-IMPORT-1')
        self.assertEqual(invoice.invoice_man_id, self.user.id)
        self.assertNotEqual(invoice.invoice_man_id, self.default_user.id)

    def test_import_only_selected_preview_rows(self):
        import json
        import pandas as pd
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile

        frame = pd.DataFrame([
            {
                '发票号码': 'INV-SELECT-1',
                '订单单号': 'INVOICE-IMPORT-1',
                '购货单位': '发票导入客户',
                '日期': '2024-01-02',
                '开票金额': 30,
            },
            {
                '发票号码': 'INV-SELECT-2',
                '订单单号': 'INVOICE-IMPORT-1',
                '购货单位': '发票导入客户',
                '日期': '2024-01-03',
                '开票金额': 70,
            },
        ])
        buffer = BytesIO()
        frame.to_excel(buffer, index=False, engine='openpyxl')
        upload = SimpleUploadedFile(
            'invoice.xlsx', buffer.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

        response = self.client.post(
            '/api/invoice/import/',
            data={'file': upload, 'row_nos': json.dumps([2])},
            **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()['success'], 1)
        self.assertTrue(models.Invoice.objects.filter(
            invoice_number='INV-SELECT-1').exists())
        self.assertFalse(models.Invoice.objects.filter(
            invoice_number='INV-SELECT-2').exists())


class ContractProductSearchTests(TestCase):
    """历史导入的产品明细 customer 可能是默认用户 id=1 的客户，
    搜索/展示必须以合同所属客户为准。"""

    def setUp(self):
        self.department = models.Department.objects.create(title='合同产品测试部')
        self.user = models.User.objects.create(
            username='contract_product_tester', password='x', role='admin',
            id_number='110101199001010088', phone='13800000007',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}
        self.warehouse = models.Warehouse.objects.create(
            name='合同产品测试仓库', address='测试地址')
        self.category = models.ProductCategory.objects.create(name='合同产品测试分类')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='CONTRACT-PRODUCT-TEST-1',
            warehouse=self.warehouse)
        self.default_customer = models.Customer.objects.create(
            company_name='默认客户', saler=self.user)
        self.contract_customer = models.Customer.objects.create(
            company_name='合同真实客户', saler=self.user)
        self.contract = models.Contract.objects.create(
            order_number=1, date='2024-01-01', customer=self.contract_customer,
            contract_number='CONTRACT-PRODUCT-SEARCH-1', quantity=1,
            total_price=Decimal('100.00'))
        # 模拟老版导入：明细 customer 落到默认客户，与合同客户不一致
        models.Contract_Product.objects.create(
            contract=self.contract,
            category=self.category, product=self.product,
            contract_type='sale', quantity=1, price=Decimal('100.00'),
            total_price=Decimal('100.00'))


    def test_contract_list_includes_products(self):
        response = self.client.get('/api/contract/', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        rows = response.json()['results']
        row = next(item for item in rows if item['id'] == self.contract.id)
        self.assertEqual(len(row['products']), 1)
        product = row['products'][0]
        self.assertEqual(product['category_name'], '合同产品测试分类')
        self.assertEqual(product['product_model'], 'CONTRACT-PRODUCT-TEST-1')
        self.assertEqual(product['contract_type_display'], '销售服务')
        self.assertEqual(product['quantity'], 1)

    def test_orders_by_contract_order_number_desc(self):
        contract = models.Contract.objects.create(
            order_number=2, date='2024-01-02',
            customer=self.contract_customer,
            contract_number='CONTRACT-PRODUCT-SEARCH-2', quantity=1,
            total_price=Decimal('200.00'))
        models.Contract_Product.objects.create(
            contract=contract,
            category=self.category, product=self.product,
            contract_type='sale', quantity=1, price=Decimal('200.00'),
            total_price=Decimal('200.00'))

        response = self.client.get('/api/contract-product/', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        numbers = [
            row['contract_order_number']
            for row in response.json()['results']
        ]
        self.assertEqual(numbers, [2, 1])

    def test_search_by_contract_customer_name(self):
        response = self.client.get(
            '/api/contract-product/', {'keyword': '合同真实客户'}, **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data['count'], 1)
        self.assertEqual(data['results'][0]['customer_name'], '合同真实客户')


class ContractListOrderingTests(TestCase):
    def setUp(self):
        self.department = models.Department.objects.create(title='合同排序测试部')
        self.user = models.User.objects.create(
            username='contract_order_tester', password='x', role='admin',
            id_number='110101199001010099', phone='13800000008',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}
        self.customer = models.Customer.objects.create(
            company_name='合同排序测试客户', saler=self.user)
        for number in (2, 10, 5):
            models.Contract.objects.create(
                order_number=number, date='2024-01-01', customer=self.customer,
                contract_number='ORDER-TEST-{}'.format(number), quantity=1,
                total_price=Decimal('100.00'))

    def test_default_order_is_order_number_desc(self):
        response = self.client.get('/api/contract/', **self.auth)

        self.assertEqual(response.status_code, 200, response.content)
        order_numbers = [row['order_number'] for row in response.json()['results']]
        self.assertEqual(order_numbers, [10, 5, 2])


class UserAvatarTests(TestCase):
    def setUp(self):
        self.tmp_media = tempfile.mkdtemp(prefix='cono-avatar-')
        self.media_override = override_settings(MEDIA_ROOT=self.tmp_media)
        self.media_override.enable()
        self.department = models.Department.objects.create(title='头像测试部')
        self.user = models.User.objects.create(
            username='avatar_tester', password='x', role='saler',
            id_number='110101199001010033', phone='13800000002',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def tearDown(self):
        self.media_override.disable()
        shutil.rmtree(self.tmp_media, ignore_errors=True)
        models.UserLog.objects.filter(user_id=self.user.id).delete()
        self.user.delete()
        self.department.delete()

    def test_me_includes_avatar(self):
        response = self.client.get('/api/user/me/', **self.auth)
        self.assertEqual(response.status_code, 200)
        self.assertIn('avatar', response.json())

    def test_profile_options_lists_departments(self):
        response = self.client.get('/api/user/profile-options/', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        departments = response.json().get('departments') or []
        self.assertTrue(any(row['id'] == self.department.id for row in departments))

    def test_update_profile_sets_system_avatar(self):
        response = self.client.post(
            '/api/user/profile/', data={'avatar': '/QQimage/QQ01.jpg'},
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.avatar, '/QQimage/QQ01.jpg')

    def test_update_profile_ignores_department(self):
        other = models.Department.objects.create(title='个人资料改部门')
        try:
            response = self.client.post(
                '/api/user/profile/', data={'department': other.id},
                content_type='application/json', **self.auth)
            self.assertEqual(response.status_code, 200, response.content)
            self.user.refresh_from_db()
            self.assertEqual(self.user.department_id, self.department.id)
        finally:
            other.delete()

    def test_update_profile_ignores_admin_only_fields(self):
        self.user.refresh_from_db()
        old_role = self.user.role
        old_date = self.user.create_date
        response = self.client.post(
            '/api/user/profile/',
            data={'role': 'admin', 'create_date': '2020-01-01'},
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, old_role)
        self.assertEqual(self.user.create_date, old_date)

    def test_update_profile_accepts_signed_avatar_url(self):
        from api.core.media_access import sign_media_url
        models.User.objects.filter(pk=self.user.pk).update(
            avatar='/media/avatars/old.png')
        signed = sign_media_url('/media/avatars/old.png')
        response = self.client.post(
            '/api/user/profile/', data={'avatar': signed},
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        self.user.refresh_from_db()
        self.assertEqual(self.user.avatar, '/media/avatars/old.png')

    def test_update_profile_rejects_external_avatar(self):
        response = self.client.post(
            '/api/user/profile/', data={'avatar': 'https://evil.example/x.png'},
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 400)

    def test_upload_avatar(self):
        buf = BytesIO()
        Image.new('RGB', (4, 4), (200, 30, 30)).save(buf, 'PNG')
        upload = SimpleUploadedFile('avatar.png', buf.getvalue(), content_type='image/png')
        response = self.client.post(
            '/api/user/avatar/', data={'file': upload}, **self.auth)
        self.assertEqual(response.status_code, 200, response.content)
        avatar = response.json()['avatar']
        self.assertTrue(avatar.startswith('/api/media/avatars/'))
        self.user.refresh_from_db()
        self.assertTrue(self.user.avatar.startswith('/media/avatars/'))
        saved = os.path.join(
            self.tmp_media, 'avatars',
            os.path.basename(avatar.split('?', 1)[0]))
        self.assertTrue(os.path.isfile(saved))


class ProductImageTests(TestCase):
    def setUp(self):
        self.tmp_media = tempfile.mkdtemp(prefix='cono-product-image-')
        self.media_override = override_settings(MEDIA_ROOT=self.tmp_media)
        self.media_override.enable()
        department = models.Department.objects.create(title='产品图片测试部')
        self.user = models.User.objects.create(
            username='product_image_tester', password='x', role='admin',
            id_number='110101199001010055', phone='13800000004',
            address='测试地址', department=department,
            create_date='2024-01-01')
        self.category = models.ProductCategory.objects.create(name='图片测试分类')
        self.warehouse = models.Warehouse.objects.create(
            name='图片测试仓库', address='测试地址')
        self.product = models.Product.objects.create(
            productcategory=self.category, model='IMG-TEST-001',
            warehouse=self.warehouse, description='测试产品')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}

    def tearDown(self):
        self.media_override.disable()
        shutil.rmtree(self.tmp_media, ignore_errors=True)

    @staticmethod
    def _png():
        buf = BytesIO()
        Image.new('RGB', (8, 8), (20, 120, 220)).save(buf, 'PNG')
        return SimpleUploadedFile(
            'product.png', buf.getvalue(), content_type='image/png')

    def test_upload_and_delete_product_image(self):
        response = self.client.post(
            '/api/product/{}/images/'.format(self.product.id),
            data={'file': self._png()}, **self.auth)
        self.assertEqual(response.status_code, 201, response.content)
        payload = response.json()
        self.assertTrue(payload['url'].startswith('/api/media/product_images/'))
        saved = os.path.join(
            self.tmp_media, 'product_images', str(self.product.id),
            os.path.basename(payload['url'].split('?', 1)[0]))
        self.assertTrue(os.path.isfile(saved))

        anonymous = self.client.get(payload['url'].split('?', 1)[0])
        self.assertEqual(anonymous.status_code, 401)

        media = self.client.get(payload['url'])
        self.assertEqual(media.status_code, 200)
        self.assertEqual(media['Content-Type'], 'image/jpeg')

        detail = self.client.get(
            '/api/product/{}/'.format(self.product.id), **self.auth)
        self.assertEqual(detail.status_code, 200)
        images = detail.json()['images']
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0]['id'], payload['id'])

        deleted = self.client.delete(
            '/api/product/{}/images/{}/'.format(self.product.id, payload['id']),
            **self.auth)
        self.assertEqual(deleted.status_code, 204, deleted.content)
        self.assertFalse(os.path.isfile(saved))
        self.assertEqual(
            self.client.get(
                '/api/product/{}/'.format(self.product.id), **self.auth
            ).json()['images'],
            [],
        )

    def test_rejects_non_image(self):
        upload = SimpleUploadedFile(
            'note.txt', b'not an image', content_type='text/plain')
        response = self.client.post(
            '/api/product/{}/images/'.format(self.product.id),
            data={'file': upload}, **self.auth)
        self.assertEqual(response.status_code, 400)

    @staticmethod
    def _image(fmt, mode='RGB'):
        buf = BytesIO()
        Image.new(mode, (8, 8), (20, 120, 220)).save(buf, fmt)
        return SimpleUploadedFile(
            'product.{}'.format(fmt.lower()),
            buf.getvalue(),
            content_type='image/{}'.format(fmt.lower()),
        )

    def test_accepts_common_image_formats(self):
        for fmt in ('GIF', 'BMP', 'TIFF', 'WEBP'):
            response = self.client.post(
                '/api/product/{}/images/'.format(self.product.id),
                data={'file': self._image(fmt)}, **self.auth)
            self.assertEqual(response.status_code, 201, response.content)
            self.assertTrue(response.json()['url'].split('?', 1)[0].endswith('.jpg'))

    def test_accepts_heic_and_avif(self):
        for fmt in ('HEIF', 'AVIF'):
            response = self.client.post(
                '/api/product/{}/images/'.format(self.product.id),
                data={'file': self._image(fmt)}, **self.auth)
            self.assertEqual(response.status_code, 201, response.content)
            self.assertTrue(response.json()['url'].split('?', 1)[0].endswith('.jpg'))


class ReadOnlyModeTests(TestCase):
    def setUp(self):
        self.tmp_media = tempfile.mkdtemp(prefix='cono-readonly-')
        self.media_override = override_settings(
            MEDIA_ROOT=self.tmp_media, CONO_READ_ONLY=True)
        self.media_override.enable()
        self.department = models.Department.objects.create(title='只读测试部')
        self.user = models.User.objects.create(
            username='readonly_tester', password='x', role='saler',
            id_number='110101199001010044', phone='13800000003',
            address='测试地址', department=self.department,
            create_date='2024-01-01')
        token = RefreshToken.for_user(self.user).access_token
        self.auth = {'HTTP_AUTHORIZATION': 'Bearer {}'.format(token)}
        self.announcement = models.Announcement.objects.create(
            title='只读公告', content='只读测试', publisher=self.user)
        self.attachment = models.AnnouncementAttachment(
            announcement=self.announcement, name='readonly.txt', size=1)
        self.attachment.file.save('readonly.txt', ContentFile(b'x'), save=True)

    def tearDown(self):
        self.media_override.disable()
        shutil.rmtree(self.tmp_media, ignore_errors=True)
        models.AnnouncementRead.objects.filter(announcement=self.announcement).delete()
        models.UserLog.objects.filter(user_id=self.user.id).delete()
        self.announcement.delete()
        self.user.delete()
        self.department.delete()

    def test_profile_update_blocked(self):
        response = self.client.post(
            '/api/user/profile/', data={'phone': '13900000000'},
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 403)

    def test_upload_blocked(self):
        upload = SimpleUploadedFile('x.txt', b'x', content_type='text/plain')
        response = self.client.post(
            '/api/announcement/upload-attachment/', data={'file': upload}, **self.auth)
        self.assertEqual(response.status_code, 403)

    def test_announcement_read_is_noop(self):
        response = self.client.post(
            '/api/announcement/{}/read/'.format(self.announcement.id), **self.auth)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(models.AnnouncementRead.objects.filter(
            announcement=self.announcement, user=self.user).exists())

    def test_page_view_is_noop(self):
        before = models.UserLog.objects.count()
        response = self.client.post(
            '/api/log/page-view/', data={'path': '/readonly', 'title': '只读'},
            content_type='application/json', **self.auth)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(models.UserLog.objects.count(), before)

    def test_download_skips_counter(self):
        response = self.client.get(
            '/api/announcement/attachment/{}/download/'.format(self.attachment.token))
        self.assertEqual(response.status_code, 200)
        b''.join(response.streaming_content)
        self.attachment.refresh_from_db()
        self.assertEqual(self.attachment.download_count, 0)

    def test_list_and_login_not_blocked(self):
        self.assertEqual(
            self.client.get('/api/announcement/', **self.auth).status_code, 200)
        response = self.client.post(
            '/api/auth/login/', data={'username': 'x', 'password': 'y'},
            content_type='application/json')
        self.assertEqual(response.status_code, 400)
