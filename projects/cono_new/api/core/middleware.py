"""新后端的操作日志：把写操作记进新旧系统共用的 cono_userlog 表。

老系统靠 cono.tools.middleware.AuthMiddleware 在每个页面请求时写一条日志，
新版前后端分离后 8001 的请求全走 API，不经过老系统，于是新版上的操作
一条都不会留痕——日志页里只剩老系统那一份账号的记录，看起来像“所有
管理员的日志都记成了同一个人”。

这里按写方法（POST/PUT/PATCH/DELETE）补日志，操作人取 DRF 认证出的
request.user，也就是 JWT 里的那个账号，因此每个管理员各自记各自的行。
页面浏览（打开列表/详情页）另由前端路由上报 POST /api/log/page-view/。

只记写操作、且只记成功（<400）的请求：SPA 每翻一页会打好几个 GET，
照老系统那样逐请求记录会把表刷爆，30 天留存根本存不下有效信息。
"""
import logging
import re

from django.conf import settings
from django.http import JsonResponse

from cono import models
from cono.tools.user_log_cleanup import cleanup_expired_user_logs_daily

from api.core.http_utils import client_ip

logger = logging.getLogger(__name__)

SAFE_METHODS = frozenset({'GET', 'HEAD', 'OPTIONS'})
READ_ONLY_ALLOWED_PATHS = frozenset({
    '/api/auth/login/',
    '/api/auth/refresh/',
    '/api/auth/captcha/',
    '/api/announcement/read-all/',
    '/api/log/page-view/',
})
READ_ONLY_ALLOWED_RE = re.compile(r'^/api/announcement/\d+/read/$')


class ReadOnlyMiddleware:
    """云端只读站点：只放行登录、刷新、公告已读等少量写接口。

    业务写接口统一返回 403，避免云端用户改到副本数据。真正的兜底还有两层：
    MySQL 副本 super_read_only，以及公告下载/已读/操作日志在只读模式下不落库。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if getattr(settings, 'CONO_READ_ONLY', False) \
                and request.method not in SAFE_METHODS:
            path = request.path
            if path not in READ_ONLY_ALLOWED_PATHS \
                    and not READ_ONLY_ALLOWED_RE.match(path):
                return JsonResponse(
                    {'detail': '云端为只读模式，暂不支持修改'},
                    status=403,
                )
        return self.get_response(request)


# 这些端点由流程本身调用，不单独记一条：
# - 登录/刷新/验证码：还不是业务操作
# - page-view：由前端路由上报，本身已经记了一条“查看页面”
SKIP_PATHS = frozenset({
    '/api/auth/login/',
    '/api/auth/refresh/',
    '/api/auth/captcha/',
    '/api/auth/captcha/',
    '/api/log/page-view/',
})

LOGGED_METHODS = frozenset({'POST', 'PUT', 'PATCH', 'DELETE'})


class OperationLogMiddleware:
    """记录新版 API 上的写操作。

    必须放在中间件列表末尾：request.user 由 DRF 在视图里认证时通过
    Request.user 的 setter 写回底层 HttpRequest，只有等视图跑完才读得到。

    读 request.__dict__['user'] 而不是 getattr：DRF 认证成功时把 cono.User
    直接赋给 HttpRequest.user，这里取得到；而未认证的请求上，Django 的
    AuthenticationMiddleware 会把 user 放成 SimpleLazyObject，getattr 会触发
    它去查 auth_user 表——本项目账号在 cono.User 里，这次查询既无用，一旦
    数据库抖动还会抛异常。而 _record 是在视图已成功返回之后才执行的，
    那里抛异常会让一次成功的业务操作变成 500。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        self._record(request, response)
        return response

    def _record(self, request, response):
        if getattr(settings, 'CONO_READ_ONLY', False):
            return
        if request.method not in LOGGED_METHODS:
            return
        if request.path in SKIP_PATHS:
            return
        if response.status_code >= 400:
            return

        # 取 user 与判断类型都必须包在 try 里：未认证请求上 Django 把 user 放成
        # SimpleLazyObject，连 isinstance() 都会触发它去查 auth_user 表。本项目账号
        # 在 cono.User 里，这次查询无用，数据库抖动时还会抛异常；而 _record 是在视图
        # 已成功返回之后才执行的，那里抛异常会让一次成功的业务操作变成 500。
        try:
            user = request.__dict__.get('user')
            if not isinstance(user, models.User):
                # 匿名请求、认证失败、或认证类返回了别的 User 类型。留一条 debug 线索，
                # 排查「操作没进日志」时能区分「没进中间件」和「进了但没认出用户」。
                logger.debug(
                    'skip operation log: no cono.User (method=%s path=%s user=%r)',
                    request.method, request.path, user)
                return
        except Exception:
            logger.warning('cannot resolve request.user for operation log',
                           exc_info=True)
            return

        # 清理和写入必须分开：清理是一次 DELETE，生产上若权限不足或锁等待失败，
        # 不能连带把本次操作日志一起丢掉。
        try:
            cleanup_expired_user_logs_daily()
        except Exception:
            logger.warning('operation log cleanup failed, continue writing log',
                           exc_info=True)

        try:
            models.UserLog.objects.create(
                user_id=user.pk,
                action='{} {}'.format(request.method, request.path)[:255],
                ip=client_ip(request),
            )
        except Exception:
            # 记日志失败不能让已经成功的业务操作变成 500，
            # 但必须留下堆栈：否则线上表现为「操作不进日志」且无从查起。
            logger.exception(
                'failed to write operation log (method=%s path=%s user_id=%s)',
                request.method, request.path, user.pk)
