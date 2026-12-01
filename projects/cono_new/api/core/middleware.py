"""新后端的操作日志：把写操作记进新旧系统共用的 cono_userlog 表。

老系统靠 cono.tools.middleware.AuthMiddleware 在每个页面请求时写一条日志，
新版前后端分离后 8001 的请求全走 API，不经过老系统，于是新版上的操作
一条都不会留痕——日志页里只剩老系统那一份账号的记录，看起来像“所有
管理员的日志都记成了同一个人”。

这里按写方法（POST/PUT/PATCH/DELETE）补日志，操作人取 DRF 认证出的
request.user，也就是 JWT 里的那个账号，因此每个管理员各自记各自的行。

只记写操作、且只记成功（<400）的请求：SPA 每翻一页会打好几个 GET，
照老系统那样逐请求记录会把表刷爆，30 天留存根本存不下有效信息。
"""
from cono import models
from cono.tools.user_log_cleanup import cleanup_expired_user_logs_daily

from api.core.http_utils import client_ip

# 这些端点的调用者是登录流程本身，还不代表一次业务操作
SKIP_PATHS = frozenset({
    '/api/auth/login/',
    '/api/auth/refresh/',
    '/api/auth/captcha/',
})

LOGGED_METHODS = frozenset({'POST', 'PUT', 'PATCH', 'DELETE'})


class OperationLogMiddleware:
    """记录新版 API 上的写操作。

    必须放在中间件列表末尾：request.user 由 DRF 在视图里认证时通过
    Request.user 的 setter 写回底层 HttpRequest，只有等视图跑完才读得到。
    直接读 __dict__ 而不用 getattr，避免触发 Django 那个惰性 user 代理
    （它会去查 auth.User 会话，而本项目的账号在 cono.User 里）。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        self._record(request, response)
        return response

    def _record(self, request, response):
        if request.method not in LOGGED_METHODS:
            return
        if request.path in SKIP_PATHS:
            return
        if response.status_code >= 400:
            return

        user = request.__dict__.get('user')
        if not getattr(user, 'pk', None) or not isinstance(user, models.User):
            return

        try:
            cleanup_expired_user_logs_daily()
            models.UserLog.objects.create(
                user_id=user.pk,
                action='{} {}'.format(request.method, request.path)[:255],
                ip=client_ip(request),
            )
        except Exception:
            # 记日志失败不能让已经成功的业务操作变成 500
            pass
