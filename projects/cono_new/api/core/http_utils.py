def client_ip(request):
    """取真实客户端 IP。

    Nginx 与 API 都在 host 网络，REMOTE_ADDR 恒为 127.0.0.1；
    直接用它会让日志全是 127.0.0.1、验证码限流全站共用一个配额。
    只信任 Nginx 覆盖写入的 X-Real-IP，不解析可被客户端伪造的
    X-Forwarded-For，否则 API 凭证的 IP 白名单和限流都能绕过。
    """
    real_ip = (request.META.get('HTTP_X_REAL_IP') or '').strip()
    if real_ip:
        return real_ip
    return request.META.get('REMOTE_ADDR', '')
