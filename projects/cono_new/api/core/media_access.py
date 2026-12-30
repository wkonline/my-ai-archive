"""媒体文件访问控制。

新版前端用 JWT，图片/附件链接却是由浏览器直接请求的，不会带
Authorization 头。登录成功后额外下发一个 HttpOnly 的签名 cookie，
Nginx 把 /media/ 反代到 Django，由这里统一校验：

- 新版：签名 cookie
- 老版：Django session 里的 info
- 移动端/外部集成：Authorization / X-API-Key

cookie 只用于媒体读取，不参与业务接口鉴权。
"""
import time
from urllib.parse import quote, unquote

from django.conf import settings
from django.core import signing

from cono import models

MEDIA_COOKIE_NAME = 'cono_media'
MEDIA_COOKIE_SALT = 'cono.media.access'
MEDIA_COOKIE_MAX_AGE = 7 * 24 * 3600
MEDIA_URL_SALT = 'cono.media.url'
MEDIA_URL_MAX_AGE = 24 * 3600


def issue_media_cookie(response, user, max_age=MEDIA_COOKIE_MAX_AGE):
    payload = {
        'uid': user.pk,
        'exp': int(time.time()) + int(max_age),
    }
    token = signing.dumps(payload, salt=MEDIA_COOKIE_SALT, compress=True)
    response.set_cookie(
        MEDIA_COOKIE_NAME,
        token,
        max_age=max_age,
        httponly=True,
        samesite='Lax',
        secure=bool(getattr(settings, 'SESSION_COOKIE_SECURE', False)),
        path='/',
    )
    return response


def clear_media_cookie(response):
    response.delete_cookie(MEDIA_COOKIE_NAME, path='/')
    return response


def _clean_media_path(path):
    clean = unquote(path or '').strip()
    for prefix in ('/api/media/', '/media/', 'api/media/', 'media/'):
        if clean.startswith(prefix):
            clean = clean[len(prefix):]
            break
    return clean.lstrip('/')


def sign_media_url(path, max_age=MEDIA_URL_MAX_AGE):
    """给媒体路径生成带过期时间的签名，供 <img>/移动端原生图片组件直接访问。

    浏览器可以用 HttpOnly cookie，但 iOS AsyncImage、Android 图片库不会带
    Authorization 头；签名 URL 只授予单个文件的临时读取权，不暴露 JWT。
    """
    clean = _clean_media_path(path)
    payload = {'p': clean, 'exp': int(time.time()) + int(max_age)}
    token = signing.dumps(payload, salt=MEDIA_URL_SALT, compress=True)
    return '/api/media/{}?sig={}'.format(
        quote(clean, safe='/'), quote(token, safe=''))


def verify_media_signature(path, token):
    if not token:
        return False
    try:
        payload = signing.loads(
            token, salt=MEDIA_URL_SALT, max_age=MEDIA_URL_MAX_AGE)
    except signing.BadSignature:
        return False
    return (payload.get('p') == _clean_media_path(path)
            and int(payload.get('exp') or 0) >= time.time())


def _user_from_cookie(request):
    token = request.COOKIES.get(MEDIA_COOKIE_NAME)
    if not token:
        return None
    try:
        payload = signing.loads(
            token, salt=MEDIA_COOKIE_SALT, max_age=MEDIA_COOKIE_MAX_AGE)
    except signing.BadSignature:
        return None
    if not payload.get('uid') or int(payload.get('exp') or 0) < time.time():
        return None
    return models.User.objects.filter(pk=payload['uid']).first()


def _user_from_legacy_session(request):
    try:
        info = request.session.get('info')
    except Exception:
        return None
    if not info or not info.get('id'):
        return None
    return models.User.objects.filter(pk=info['id']).first()


def media_user(request):
    """返回当前媒体访问者；未登录返回 None。"""
    user = getattr(request, 'user', None)
    if user is not None and getattr(user, 'is_authenticated', False):
        return user
    return _user_from_cookie(request) or _user_from_legacy_session(request)
