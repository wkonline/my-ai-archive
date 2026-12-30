"""自定义 JWT 认证：查询 core.User 表（老版 user 表），而非 Django 默认 auth.User。"""
import ipaddress
import re
from hmac import compare_digest

from django.core.cache import cache
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.settings import api_settings
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, Throttled

from api.core.http_utils import client_ip
from api.core.maintenance import enforce_maintenance
from api.core.models import ApiCredential, User


def _ip_allowed(credential, request):
    raw = (credential.allowed_ips or '').strip()
    if not raw:
        return True
    try:
        address = ipaddress.ip_address(client_ip(request))
    except ValueError:
        return False
    for token in re.split(r'[\s,]+', raw):
        if not token:
            continue
        try:
            if address in ipaddress.ip_network(token, strict=False):
                return True
        except ValueError:
            continue
    return False


def _check_rate_limit(credential):
    limit = credential.rate_limit_per_minute or 0
    if limit <= 0:
        return
    key = 'api-credential-rate:{}'.format(credential.pk)
    current = cache.get(key)
    if current is None:
        cache.set(key, 1, 60)
        current = 1
    else:
        try:
            current = cache.incr(key)
        except ValueError:
            cache.set(key, 1, 60)
            current = 1
    if current > limit:
        raise Throttled(wait=60, detail='API 调用过于频繁，请稍后再试')


class CoreUserJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is not None:
            enforce_maintenance(result[0])
        return result

    def get_user(self, validated_token):
        try:
            user_id = validated_token[api_settings.USER_ID_CLAIM]
        except KeyError:
            raise AuthenticationFailed("Token contained no recognizable user identification")

        try:
            user = User.objects.get(id=user_id)
        except User.DoesNotExist:
            raise AuthenticationFailed("User not found", code="user_not_found")

        # cono.User 无 is_active 字段，跳过检查

        return user


class ApiKeyAuthentication(BaseAuthentication):
    """用 X-API-Key / X-API-Secret 认证外部系统。

    凭证权限按 ApiCredential.role 计算，不继承创建人的角色；这样管理员
    创建的集成凭证不会自动获得管理员权限。last_used_at 每分钟最多写一次，
    避免每个请求都更新同一行。
    """
    def authenticate(self, request):
        app_key = request.META.get('HTTP_X_API_KEY')
        if not app_key:
            return None
        app_secret = request.META.get('HTTP_X_API_SECRET') or ''
        if not app_secret:
            raise AuthenticationFailed('缺少 X-API-Secret')

        credential = ApiCredential.objects.select_related('created_by').filter(
            app_key=app_key, is_delete=False).first()
        if credential is None:
            raise AuthenticationFailed('API Key 无效')
        if not credential.is_active:
            raise AuthenticationFailed('API 凭证已停用')
        now = timezone.now()
        if credential.expires_at and credential.expires_at <= now:
            raise AuthenticationFailed('API 凭证已过期')
        if credential.app_secret_hash:
            from django.contrib.auth.hashers import check_password
            if not check_password(app_secret, credential.app_secret_hash):
                raise AuthenticationFailed('API Secret 无效')
        elif not compare_digest(credential.app_secret or '', app_secret):
            raise AuthenticationFailed('API Secret 无效')
        if not _ip_allowed(credential, request):
            raise PermissionDenied('IP 不在 API 凭证白名单内')
        _check_rate_limit(credential)
        user = credential.created_by
        if user is None:
            raise AuthenticationFailed('API 凭证的创建人不存在')

        user.api_role = credential.role or 'upkeeper'
        enforce_maintenance(user)
        if (credential.last_used_at is None or
                (now - credential.last_used_at).total_seconds() >= 60):
            ApiCredential.objects.filter(pk=credential.pk).update(last_used_at=now)
        return user, credential
