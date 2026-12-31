"""本机地址，用来在启动时告诉使用者局域网里该访问哪个地址。

监听 0.0.0.0 时日志里只有 0.0.0.0，没法直接点开，也没法告诉别人网址，
所以这里把本机出口地址和主机名解析出来的地址都列出来。
"""
from __future__ import annotations

import socket

LOOPBACK_PREFIXES = ("127.",)


def _default_route_address():
    """取本机默认出口地址。UDP connect 不发包，只让系统选路由。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return None
    finally:
        sock.close()


def lan_addresses():
    """本机所有非回环 IPv4 地址，去重，出口地址排最前。"""
    candidates = []
    address = _default_route_address()
    if address:
        candidates.append(address)
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            candidates.append(info[4][0])
    except OSError:
        pass

    result = []
    for item in candidates:
        if not item or item.startswith(LOOPBACK_PREFIXES) or item in result:
            continue
        result.append(item)
    return result


def is_loopback_host(host):
    """监听地址是否只对本机开放。"""
    return (host or "").strip() in ("127.0.0.1", "localhost", "::1")


def port_in_use(host, port):
    """端口是否已被占用。监听 0.0.0.0 时按「任意地址」探测。"""
    probe_host = "" if host in ("0.0.0.0", "::", "") else host
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((probe_host, int(port)))
        return False
    except OSError:
        return True
    finally:
        sock.close()


def access_urls(host, port, path="/admin"):
    """按监听地址列出访问地址：0.0.0.0 展开成本机 + 各局域网地址。"""
    port = int(port)
    suffix = ":%d%s" % (port, path)
    if host in ("0.0.0.0", "::", ""):
        return ["http://127.0.0.1%s" % suffix] + [
            "http://%s%s" % (address, suffix) for address in lan_addresses()]
    if host in ("127.0.0.1", "localhost"):
        return ["http://127.0.0.1%s" % suffix]
    return ["http://%s%s" % (host, suffix)]
