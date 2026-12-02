import re

from django.conf import settings
from django.http import HttpResponse
from django.utils.deprecation import MiddlewareMixin
from django.shortcuts import redirect
from django.contrib.auth.models import AnonymousUser
from cono import models
from cono.tools.auth_profile import get_session_permissions
from cono.tools.user_log_cleanup import cleanup_expired_user_logs_daily


# 某些路由的 url_name 与其应校验的权限码不一致（历史命名遗留）。
# 在这里做一次映射，避免因为“同名不同义”导致越权或误拦截。
URL_PERMISSION_ALIASES = {
    # 合同产品明细使用既有的 contract_product 权限，而非产品型号的 product_list
    'contract_product_list': 'contract_product',
}


def _permission_candidates(url_name):
    """某个 url_name 可接受的全部权限码。

    建单路由在 URL 里叫 *_create（如 contract_create），而权限码习惯用 *_add，
    两套命名历史上并存，任一方有权限都应放行，否则会出现「有 contract_add 却建不了合同」。
    """
    code = URL_PERMISSION_ALIASES.get(url_name, url_name)
    codes = {code}
    for suffix, other in (('_create', '_add'), ('_add', '_create')):
        if code.endswith(suffix):
            codes.add(code[:-len(suffix)] + other)
    return codes


def _is_attachment_download(path):
    """公告附件下载路径：/announcement/attachment/<uuid>/download/"""
    return bool(re.match(
        r'^/announcement/attachment/[0-9a-fA-F-]{36}/download/?$', path or ''))


# 只记录会改数据的请求，避免浏览和轮询把日志表刷满。
#
# 为什么不按 HTTP 方法判断：老系统大量删除走 GET + ?nid=（如 contract_delete、
# user_delete），一刀切只记 POST 会把删除记录全丢掉。
# 为什么需要显式名单：url_name 的 *_add / *_edit 在 GET 时只是渲染空表单，
# 打开页面并不写库，照记会让“新增”日志与实际操作完全对不上。
_WRITE_URL_NAMES = frozenset({
    # 基础资料
    # department_list 也收 POST：部门列表页的「新增」走 AJAX 提交到这个地址，
    # 只写 add 会漏掉这条最常见的建部门路径。
    'department_list', 'department_add', 'department_edit', 'department_delete',
    'user_add', 'user_edit', 'user_delete', 'user_reset',
    'user_profile_edit', 'user_change_password',
    'customer_add', 'customer_edit', 'customer_delete',
    'warehouse_add', 'warehouse_edit', 'warehouse_delete',
    'productcategory_add', 'productcategory_edit', 'productcategory_delete',
    'productcategory_multi',
    'product_add', 'product_edit', 'product_delete',
    'productlabel_add', 'productlabel_edit', 'productlabel_delete',
    'company_edit',
    'account_vault_add', 'account_vault_edit', 'account_vault_delete',
    'auth_role_add', 'auth_role_edit', 'auth_role_delete',
    'auth_user_permission',
    # 合同 / 计划 / 生产
    'contract_create', 'contract_edit', 'contract_delete',
    'contract_product_multi',
    'plan_add', 'plan_edit', 'plan_delete',
    'task_add', 'task_edit', 'task_delete',
    'electrical_file', 'mechanical_file', 'bill_file',
    'edit_contract_file', 'delete_contract_file',
    # 售后 / 返件
    'service_add', 'service_edit', 'service_delete',
    'servicedetail_add', 'servicedetail_edit', 'servicedetail_delete',
    'servicedetail_batch_add',
    'return_product_add', 'return_product_edit', 'return_product_delete',
    'return_product_batch_add',
    # 发货 / 发票 / 回款
    'delivery_add', 'delivery_edit', 'delivery_delete', 'delivery_multi',
    'invoice_add', 'invoice_create', 'invoice_edit', 'invoice_delete',
    'invoice_multi',
    'collection_add', 'collection_edit', 'collection_delete',
    # 公告（read/read_all 是铃铛轮询，不算操作）
    'announcement_add', 'announcement_edit', 'announcement_delete',
    'announcement_attachment_upload', 'announcement_attachment_delete',
    # 数据库备份/还原
    'backup_database', 'restore_database',
})

# 这些 url_name 的 GET 只渲染表单，真正写库在 POST
_FORM_RENDER_ONLY_GET = frozenset({
    # 列表页的 GET 只是查数据展示，新增走同地址的 AJAX POST
    'department_list',
    'department_add', 'department_edit',
    'user_add', 'user_edit', 'user_reset',
    'user_profile_edit', 'user_change_password',
    'customer_add', 'customer_edit',
    'warehouse_add', 'warehouse_edit',
    'productcategory_add', 'productcategory_edit', 'productcategory_multi',
    'product_add', 'product_edit',
    'productlabel_add', 'productlabel_edit',
    'company_edit',
    'account_vault_add', 'account_vault_edit',
    'auth_role_add', 'auth_role_edit',
    'auth_user_permission',
    'contract_create', 'contract_edit',
    'contract_product_multi',
    'plan_add', 'plan_edit',
    'task_add', 'task_edit',
    'electrical_file', 'mechanical_file', 'bill_file',
    'edit_contract_file',
    'service_add', 'service_edit',
    'servicedetail_add', 'servicedetail_edit', 'servicedetail_batch_add',
    'return_product_add', 'return_product_edit', 'return_product_batch_add',
    'delivery_add', 'delivery_edit', 'delivery_multi',
    'invoice_add', 'invoice_create', 'invoice_edit', 'invoice_multi',
    'collection_add', 'collection_edit',
    'announcement_add', 'announcement_edit',
    'announcement_attachment_upload',
    'backup_database', 'restore_database',
})

_READ_METHODS = frozenset({'GET', 'HEAD', 'OPTIONS'})


def _is_write_request(request):
    """是否为值得记录的业务操作。

    在 process_response 里调用，此时 resolver_match 已解析、状态码已知。
    """
    match = getattr(request, 'resolver_match', None)
    if match is None or match.url_name not in _WRITE_URL_NAMES:
        return False
    # 打开新增/编辑页只是渲染空表单，没有写库
    if request.method in _READ_METHODS and match.url_name in _FORM_RENDER_ONLY_GET:
        return False
    return True


class AuthMiddleware(MiddlewareMixin):
    def process_request(self, request):
        # 1.不用登录就可以访问处理
        if request.path_info in ["/login/", "/image/code/","/register/", "/dify/search/"]:
            return
        # 公告附件下载：正文里是普通 <a>，点开不带 session，要求登录就下不动。
        # token 是 uuid4，猜不到，等同于带能力的一次性链接。
        if _is_attachment_download(request.path_info):
            return
        # 2.获取session
        info_dict = request.session.get("info")
        # 未登录
        if not info_dict:
            return redirect('/login/')

        # 已登录
        request.info_dict_useid=info_dict['id']
        request.info_dict_username=info_dict['username']
        request.info_dict_role=info_dict['role']
        # 角色可被管理员随时改到别的角色，session 里的旧角色会让权限滞后到下次登录。
        # 这里以库里的当前角色为准（顺带处理账号被删除的情况）。
        current = models.User.objects.filter(id=request.info_dict_useid).values('role').first()
        if current is None:
            request.session.clear()
            return redirect('/login/')
        if current['role'] != info_dict['role']:
            request.info_dict_role = current['role']
            info_dict['role'] = current['role']
            request.session['info'] = info_dict
            request.session.modified = True
        cleanup_expired_user_logs_daily()
        return

    def process_response(self, request, response):
        """只记录真正改了数据的操作，浏览和轮询不写日志。

        放在 process_response 而不是 process_request：只有到这里才知道
        url_name 和最终状态码，可以跳过失败的请求，也不会把每个 GET 都记下来。

        已知取舍：表单校验失败会重新渲染页面（200），与成功的 POST 无法只靠
        状态码区分，因此也会留一条记录。用户确实点了提交，保留比丢掉更合理。
        """
        user_id = getattr(request, 'info_dict_useid', None)
        if user_id is None:
            return response
        if response.status_code >= 400:
            return response
        if not _is_write_request(request):
            return response
        try:
            models.UserLog.objects.create(
                user_id=user_id,
                action=request.path,
                ip=request.META.get('REMOTE_ADDR'),
            )
        except Exception:
            # 记日志失败不能影响已经成功的业务操作
            pass
        return response

    def process_view(self, request, view_func, args, kwargs):
        if _is_attachment_download(request.path_info):
            return
        if request.path_info in [
            '/login/', '/logout/', '/image/code/', '/',
            '/ajax/search-companys/', '/ajax/check-contract-number/',
            '/ajax/delivery-customer-info/', '/ajax/get-plan-contract-products/',
            '/register/', '/dify/search/',
        ]:
            return
        # 1.当前用户角色
        role = request.info_dict_role
        # 管理员放行全部功能（与新版 API 的 HasPermission 保持一致）。
        # 否则新增权限码只写进 settings、没同步到 auth_role 表时，管理员会被自己挡在门外。
        if role == 'admin':
            return
        # 2.允许用户修改/重置自己的资料和密码
        url_name = request.resolver_match.url_name
        # 公告对全员可见：读取、标记已读都不校验权限码（公告本就是给全员看的）
        if url_name in ('announcement_list', 'announcement_read', 'announcement_read_all'):
            return
        if url_name in ('user_edit', 'user_reset', 'user_profile', 'user_profile_edit', 'user_change_password'):
            target_id = kwargs.get('nid')
            if target_id is not None and int(target_id) == request.info_dict_useid:
                return
        if url_name in ('user_profile', 'user_profile_edit', 'user_change_password'):
            return
        # 2.自己具备的权限
        user_permission_set = get_session_permissions(role, request.info_dict_useid)
        if url_name == 'service_copy' and (
            'service_add' in user_permission_set or 'service_edit' in user_permission_set
        ):
            return
        if url_name == 'servicedetail_batch_add' and (
            'servicedetail_add' in user_permission_set or 'servicedetail_edit' in user_permission_set
        ):
            return
        if url_name == 'return_product_batch_add' and (
            'return_product_add' in user_permission_set or 'return_product_edit' in user_permission_set
        ):
            return
        # 3.是否具有权限（有权限)
        if _permission_candidates(url_name) & user_permission_set:
            return

        # 4.无权限
        return HttpResponse("无权访问")

#
# class UserActionLogMiddleware(MiddlewareMixin):
#     def process_request(self, request):
#         # 如果用户已登录，可以获取用户信息
#         user = getattr(request, 'user', None)
#         if user and not isinstance(user, AnonymousUser):
#             models.UserLog.objects.create(user_id=request.info_dict_useid,
#                                           action=request.path,
#                                           ip=request.META.get('REMOTE_ADDR')
#                                           )
