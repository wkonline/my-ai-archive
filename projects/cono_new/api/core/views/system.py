"""系统模块：公司信息/操作日志/账号密码/权限管理"""
import logging
import re
import secrets
from pathlib import Path
from django.conf import settings
from rest_framework import filters, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.views import APIView
from api.core import models
from api.core.excel_safety import safe_excel_frame
from api.core.serializers.common import (
    CompanySerializer, UserLogSerializer,
    AuthRoleSerializer, AccountVaultSerializer,
    ApiCredentialSerializer, MenuColumnSerializer, SystemSettingSerializer,
)
from api.core.http_utils import client_ip
from api.core.views.base import BaseModelViewSet

logger = logging.getLogger(__name__)


class CompanyViewSet(BaseModelViewSet):
    queryset = models.MyCompany.objects.all()
    serializer_class = CompanySerializer
    permission_codes = 'company_show'
    http_method_names = ['get', 'post', 'put', 'patch', 'head', 'options']
    action_permission_codes = {
        'create': ['company_edit'],
        'update': ['company_edit'],
        'partial_update': ['company_edit'],
        'destroy': ['company_edit'],
    }


class SystemSettingViewSet(BaseModelViewSet):
    """系统设置。全局只有一行（pk=1），前端按单例使用。

    不需要 add/delete：load() 会在读取时自动补出默认行，
    所以这里只保留 list/retrieve 与 update。
    """
    queryset = models.SystemSetting.objects.all()
    serializer_class = SystemSettingSerializer
    permission_codes = 'systemsetting_show'
    action_permission_codes = {
        # 读取对全体登录用户开放：列表页要靠 page_size 决定分页，前端拿不到就会
        # 退回 50 并显式传参，反而绕过管理员配置。分页条数本身不是敏感信息。
        # 设置页的入口可见性由前端 MENU_PERM / 路由守卫的 systemsetting_show 控制。
        'list': [],
        'retrieve': [],
        'update': ['systemsetting_edit'],
        'partial_update': ['systemsetting_edit'],
        'create': ['systemsetting_edit'],
        'destroy': ['systemsetting_edit'],
    }
    catalog_disabled_actions = {'destroy'}

    def get_queryset(self):
        # 读取时确保默认行存在，前端第一次打开设置页就能拿到对象而不是空列表
        models.SystemSetting.load()
        return super().get_queryset()

    def create(self, request, *args, **kwargs):
        # 单例：重复提交按更新处理，避免前端 POST 两次报主键冲突
        obj = models.SystemSetting.load()
        serializer = self.get_serializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self._save_and_invalidate(serializer)
        return Response(serializer.data)

    def _save_and_invalidate(self, serializer):
        serializer.save()
        # 分页大小有 TTL 缓存，改完必须立刻失效，否则要等 10 秒才生效
        from api.core.views.base import invalidate_page_size_cache
        invalidate_page_size_cache()

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        obj = models.SystemSetting.load()
        serializer = self.get_serializer(obj, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self._save_and_invalidate(serializer)
        return Response(serializer.data)

    def partial_update(self, request, *args, **kwargs):
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        # 单例配置不支持删除：删掉也会在下次读取时按默认值重建，
        # 直接返回 405 比留下一个会「假删除」的接口清楚。
        return Response(
            {'detail': '系统设置不支持删除。'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED)


class MenuColumnViewSet(BaseModelViewSet):
    """网站栏目管理：读取配置、改名、显示开关和同级排序。

    栏目路径是前端路由和权限码的锚点，不能改；管理页只调整显示名称、顺序和
    是否显示。列表对所有登录用户开放，侧边栏才能拿到统一配置；写入需要
    systemsetting_edit。
    """
    queryset = models.MenuColumn.objects.all()
    serializer_class = MenuColumnSerializer
    pagination_class = None
    permission_codes = 'systemsetting_show'
    action_permission_codes = {
        'list': [],
        'retrieve': [],
        'update': ['systemsetting_edit'],
        'partial_update': ['systemsetting_edit'],
        'reorder': ['systemsetting_edit'],
    }
    catalog_disabled_actions = {'create', 'destroy'}

    def get_queryset(self):
        from api.core.menu_defaults import ensure_default_menu_columns
        ensure_default_menu_columns()
        return super().get_queryset()

    def create(self, request, *args, **kwargs):
        return Response(
            {'detail': '栏目路径由系统预置，不能新增。'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def destroy(self, request, *args, **kwargs):
        return Response(
            {'detail': '栏目由系统预置，不能删除；不需要时可设为隐藏。'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED)

    @action(detail=False, methods=['post'], url_path='reorder')
    def reorder(self, request):
        """按同级栏目的完整 id 顺序重排，避免前端自己算 sort 出现重复值。"""
        parent_path = request.data.get('parent_path') or ''
        ids = request.data.get('ids') or []
        if not isinstance(ids, list) or not ids:
            return Response({'detail': '请提供栏目顺序。'}, status=400)
        try:
            ids = [int(item) for item in ids]
        except (TypeError, ValueError):
            return Response({'detail': '栏目 id 格式不正确。'}, status=400)
        rows = list(self.get_queryset().filter(parent_path=parent_path))
        if set(ids) != {row.id for row in rows}:
            return Response(
                {'detail': '栏目顺序必须包含该级全部栏目。'}, status=400)
        by_id = {row.id: row for row in rows}
        for index, pk in enumerate(ids):
            row = by_id[pk]
            row.sort = (index + 1) * 10
            row.save(update_fields=['sort', 'update_time'])
        return Response({
            'items': MenuColumnSerializer(
                self.get_queryset().filter(parent_path=parent_path),
                many=True).data,
        })


class SiteTitleView(APIView):
    """站点标题与维护状态，供登录页等未登录场景读取。

    登录页还没有 token，走不了 SystemSettingViewSet（需要认证），但标题必须
    在登录页也正确，否则用户登录前看到的是写死的默认标题。维护状态也要在
    未登录时就能读到，才能直接打开维护页。这里不返回其它配置字段。
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        title = ''
        maintenance_mode = False
        try:
            setting = models.SystemSetting.load()
            title = setting.site_title or ''
            maintenance_mode = bool(setting.maintenance_mode)
        except Exception:
            # 表未迁移或数据库不可达时不能让登录页 500，退回前端默认值
            pass
        return Response({
            'site_title': title,
            'maintenance_mode': maintenance_mode,
        })


class UserLogViewSet(BaseModelViewSet):
    queryset = models.UserLog.objects.select_related('user').all()
    serializer_class = UserLogSerializer
    permission_codes = 'get_log'
    filter_backends = [filters.SearchFilter]
    search_fields = ['user__username', 'action']
    ordering = ['-timestamp']
    # page-view 需要 POST；其余写方法在下面显式拒绝，日志不能被修改或删除。
    http_method_names = ['get', 'post', 'head', 'options']
    catalog_disabled_actions = {'create', 'update', 'partial_update', 'destroy'}
    # 只有“我的日志”对普通用户开放，不能看别人的日志
    action_permission_codes = {'mine': [], 'page_view': []}

    def create(self, request, *args, **kwargs):
        return Response(
            {'detail': '操作日志不支持手工新增。'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def update(self, request, *args, **kwargs):
        return Response(
            {'detail': '操作日志不支持修改。'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def partial_update(self, request, *args, **kwargs):
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        return Response(
            {'detail': '操作日志不支持删除。'},
            status=status.HTTP_405_METHOD_NOT_ALLOWED)

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.order_by('-timestamp')

    @action(detail=False, methods=['get'], url_path='mine')
    def mine(self, request):
        """当前登录用户自己的最近操作（个人中心“我的资料”页用）"""
        qs = self.get_queryset().filter(user=request.user)[:10]
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=False, methods=['post'], url_path='page-view')
    def page_view(self, request):
        """记录前端页面访问（打开列表/详情页）。

        页面内一次加载会打很多接口 GET，逐个记录会把日志刷满；改由前端路由
        只在新页面打开时上报一次，action 形如“查看 合同详情（/contract/1）”。
        """
        data = request.data if isinstance(request.data, dict) else {}
        path = str(data.get('path') or '').strip()
        title = str(data.get('title') or '').strip()[:60]
        if getattr(settings, 'CONO_READ_ONLY', False):
            return Response({'status': True, 'read_only': True})
        # 180 是给「查看 」+ 括号留足余量，保证拼出来的 action 不超过 255 被硬截断
        if not path.startswith('/') or len(path) > 180:
            return Response({'detail': '无效的页面路径'},
                            status=status.HTTP_400_BAD_REQUEST)

        action = '查看 {}（{}）'.format(title, path) if title else '查看 {}'.format(path)
        try:
            models.UserLog.objects.create(
                user_id=request.user.pk,
                action=action[:255],
                ip=client_ip(request),
            )
        except Exception:
            # 页面浏览是附带记录，写不进去不能影响用户继续用系统
            logger.exception('failed to write page-view log (path=%s)', path)
        return Response({'status': True})

    @action(detail=False, methods=['get'], url_path='export')
    def export(self, request):
        """操作日志导出"""
        import datetime
        from io import BytesIO
        from django.http import HttpResponse
        import pandas as pd
        qs = self.get_queryset()
        qs = self.filter_queryset(qs)
        data = [{
            '日期': str(log.timestamp),
            '用户': log.user.username if log.user else '',
            '操作内容': log.action,
            '记录IP': log.ip,
        } for log in qs]
        df = pd.DataFrame(data)
        df = safe_excel_frame(df)
        output = BytesIO()
        df.to_excel(output, index=False, engine='openpyxl')
        output.seek(0)
        response = HttpResponse(
            output.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        filename = 'log_data_{}.xlsx'.format(datetime.datetime.now().strftime('%Y%m%d'))
        response['Content-Disposition'] = 'attachment; filename="{}"'.format(filename)
        return response




def _permission_labels():
    """从老项目 cono/tools/auth_profile.py 读取权限中文描述。"""
    try:
        src = Path(__file__).resolve().parents[3] / 'cono' / 'tools' / 'auth_profile.py'
        text = src.read_text(encoding='utf-8')
        m = re.search(r'PERMISSION_LABELS = \{(.*?)\n\}', text, re.S)
        labels = {}
        if m:
            for line in m.group(1).splitlines():
                mm = re.match(r"\s*'([^']+)':\s*'([^']+)',", line)
                if mm:
                    labels[mm.group(1)] = mm.group(2)
        return labels
    except Exception:
        return {}


def _ensure_default_roles():
    """补齐内置角色（admin/upkeeper），逻辑统一由 cono.tools.auth_profile 维护。

    业务员/客户经理/财务经理等已改为普通角色，被删除后不再自动重建。
    """
    from cono.tools.auth_profile import ensure_default_roles
    ensure_default_roles()


class AuthRoleViewSet(BaseModelViewSet):
    queryset = models.AuthRole.objects.all()
    serializer_class = AuthRoleSerializer
    permission_codes = 'auth_role_list'
    filter_backends = [filters.SearchFilter]
    search_fields = ['name', 'key']

    def get_queryset(self):
        _ensure_default_roles()
        return super().get_queryset()

    @action(detail=False, methods=['get'], url_path='permission-options')
    def permission_options(self, request):
        """返回已分组的权限与栏目，供角色编辑页直接渲染。

        权限分组沿用 cono.tools.auth_profile；栏目分组读取「栏目管理」当前配置，
        同时返回 canonical title 和 display_title，改名后授权关系不变。
        """
        _ensure_default_roles()
        from cono.tools.auth_profile import (
            ROLE_NAMES, all_permission_codes, grouped_permission_items,
        )
        from api.core.permissions import grouped_menu_columns

        return Response({
            'role_names': ROLE_NAMES,
            'permission_groups': grouped_permission_items(),
            'menu_groups': grouped_menu_columns(),
            'all_codes': all_permission_codes(),
            'permission_labels': _permission_labels(),
        })

    def destroy(self, request, *args, **kwargs):
        """删除角色：内置角色（admin/upkeeper）不可删，仍有用户使用的角色也不可删。

        不自动把用户改到别的角色：角色切换会静默改变用户权限，必须由管理员显式操作。
        """
        role = self.get_object()
        from cono.tools.auth_profile import is_builtin_role
        if is_builtin_role(role.key):
            return Response({'detail': f'内置角色 {role.key} 不可删除'}, status=400)
        in_use = models.User.objects.filter(role=role.key).count()
        if in_use:
            return Response(
                {'detail': f'还有 {in_use} 个用户属于该角色，请先在用户管理里改角色'}, status=400)
        role.delete()
        return Response(status=204)


class ApiCredentialViewSet(BaseModelViewSet):
    """API 凭证管理。

    Key/Secret 由后端生成；列表只返回脱敏后的 Secret，查看和重置需要单独权限。
    """
    queryset = models.ApiCredential.objects.all()
    serializer_class = ApiCredentialSerializer
    permission_codes = 'api_management_list'
    filter_backends = [filters.SearchFilter]
    search_fields = ['name', 'app_key', 'remark']
    action_permission_codes = {
        'create': ['api_management_add'],
        'update': ['api_management_edit'],
        'partial_update': ['api_management_edit'],
        'destroy': ['api_management_delete'],
        'secret': ['api_management_secret'],
        'reset_secret': ['api_management_secret'],
        'catalog': ['api_management_list'],
    }

    @staticmethod
    def _generate_credentials():
        return (
            'ak_' + secrets.token_hex(16),
            secrets.token_urlsafe(32),
        )

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        app_key, app_secret = self._generate_credentials()
        obj = serializer.save(
            app_key=app_key,
            app_secret=app_secret,
            created_by=request.user,
        )
        data = serializer.data
        data['app_secret'] = app_secret
        response = Response(data, status=status.HTTP_201_CREATED)
        response['Cache-Control'] = 'no-store'
        return response

    @staticmethod
    def _secret_response(secret):
        response = Response({'app_secret': secret})
        response['Cache-Control'] = 'no-store'
        return response

    @action(detail=False, methods=['get'], url_path='catalog')
    def catalog(self, request):
        from api.core.api_catalog import build_api_catalog
        items = build_api_catalog()
        return Response({'items': items, 'count': len(items)})

    @action(detail=True, methods=['get'], url_path='secret')
    def secret(self, request, pk=None):
        obj = self.get_object()
        if obj.app_secret_hash:
            return Response(
                {'detail': 'Secret 已哈希保存，无法再次查看；如需新密钥请重置'},
                status=status.HTTP_409_CONFLICT)
        return self._secret_response(obj.app_secret)

    @action(detail=True, methods=['post'], url_path='reset-secret')
    def reset_secret(self, request, pk=None):
        obj = self.get_object()
        secret = self._generate_credentials()[1]
        obj.app_secret = secret
        obj.app_secret_hash = ''
        obj.app_secret_hint = ''
        obj.save(update_fields=[
            'app_secret', 'app_secret_hash', 'app_secret_hint', 'update_time'])
        return self._secret_response(secret)


class AccountVaultViewSet(BaseModelViewSet):
    queryset = models.AccountVault.objects.all()
    serializer_class = AccountVaultSerializer
    permission_codes = 'account_vault_list'
    filter_backends = [filters.SearchFilter]
    search_fields = ['name', 'account', 'category']
