import time

from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet
from rest_framework.pagination import PageNumberPagination
from api.core.authentication import ApiKeyAuthentication, CoreUserJWTAuthentication
from api.core.permissions import HasPermission


# 系统设置里的每页条数缓存。列表页请求量大，而生产库在另一台机器上，
# 每个分页请求都回表查一次设置会白白多一次跨机往返。
# 保存设置时会主动失效（见 SystemSettingViewSet），TTL 只是兜底：
# 多 worker 时只有处理保存请求的那个进程会失效，其余进程最多滞后 TTL 秒；
# 直接改库或由老系统改库时也靠它生效。
_PAGE_SIZE_CACHE = {'value': None, 'expire_at': 0.0}
_PAGE_SIZE_TTL = 10.0


def get_default_page_size():
    """读取系统设置里的默认每页条数，异常时退回 50。

    设置表还没迁移、数据库不可达等情况下不能让整个列表页 500，
    所以这里吞掉异常用默认值。
    """
    now = time.monotonic()
    if _PAGE_SIZE_CACHE['value'] is not None and now < _PAGE_SIZE_CACHE['expire_at']:
        return _PAGE_SIZE_CACHE['value']
    value = 50
    try:
        from api.core.models import SystemSetting
        value = SystemSetting.load().page_size or 50
    except Exception:
        value = 50
    _PAGE_SIZE_CACHE['value'] = value
    _PAGE_SIZE_CACHE['expire_at'] = now + _PAGE_SIZE_TTL
    return value


def invalidate_page_size_cache():
    """保存系统设置后立即失效，免得管理员改完还要等 TTL 到期。"""
    _PAGE_SIZE_CACHE['value'] = None
    _PAGE_SIZE_CACHE['expire_at'] = 0.0


class StandardPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = 'page_size'
    max_page_size = 200

    def get_page_size(self, request):
        # 请求显式带了 page_size 就按请求来（字典缓存等需要一次拉大页）
        if request.query_params.get(self.page_size_query_param):
            return super().get_page_size(request)
        return min(get_default_page_size(), self.max_page_size)


# 表单里 remote 搜索下拉（客户、产品档案等）的最大返回条数。前端输入即查，这个值
# 只做防爆保护，不能设成 20/30 这类小值——一次拉不全，用户就会以为数据缺失。
DROPDOWN_SEARCH_LIMIT = 500


class BaseModelViewSet(ModelViewSet):
    """通用 CRUD ViewSet：默认软删除过滤，支持 permission_codes 权限校验。

    - permission_codes: 列表/读取所需权限（如 contract_list）
    - action_permission_codes: {action: codes} 覆盖具体动作权限
    """
    pagination_class = StandardPagination
    search_fields = []
    authentication_classes = [CoreUserJWTAuthentication, ApiKeyAuthentication]
    permission_classes = [HasPermission]
    permission_codes = None
    action_permission_codes = None
    # 路由仍保留（兼容旧客户端），但接口目录不再展示这些动作。
    catalog_disabled_actions = frozenset()

    def get_queryset(self):
        qs = super().get_queryset()
        if hasattr(self.queryset.model, 'is_delete'):
            qs = qs.filter(is_delete=False)
        return qs

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        try:
            self.perform_destroy(instance)
        except ProtectedError as e:
            # 硬删除遇到外键保护时必须返回 400，不能让 Django 抛 500：
            # 例如删除还有合同的客户、被产品引用的分类等。
            names = sorted({
                str(obj._meta.verbose_name) for obj in e.protected_objects})
            return Response(
                {'detail': '该记录已被{}引用，无法删除。'.format('、'.join(names))},
                status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)

    def perform_destroy(self, instance):
        """软删除：有 is_delete 字段则置 True，否则硬删除。

        子类覆盖时必须调用 super()，否则删除会静默失效。
        """
        if hasattr(instance, 'is_delete'):
            instance.is_delete = True
            instance.save(update_fields=['is_delete'])
            return
        instance.delete()
