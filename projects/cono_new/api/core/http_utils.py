def client_ip(request):
    """取真实客户端 IP。

    Nginx 与 API 都在 host 网络，REMOTE_ADDR 恒为 127.0.0.1；
    直接用它会让日志全是 127.0.0.1、验证码限流全站共用一个配额。
    """
    xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('HTTP_X_REAL_IP') or request.META.get('REMOTE_ADDR', '')
