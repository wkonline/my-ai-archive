# -*- coding: utf-8 -*-
"""查登录密钥：确认服务端到底在用哪个值。

管理界面提示「密钥不正确」时，原因基本只有三种：env.bat 里还是示例占位值、
粘贴时带了引号或空格、把 API_KEY 当成 ADMIN_KEY 输了。
这里把服务端实际用的值用指纹展示，不打印原文。

用法：
    python tools\\check_key.py              # 看当前进程读到的两个密钥
    python tools\\check_key.py --compare    # 输入一串，看它匹配哪一个
"""
from __future__ import annotations

import getpass
import hashlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.settings import Settings, looks_like_placeholder  # noqa: E402


def fingerprint(value):
    """指纹：前 8 位 sha256，够比对，又不泄露原文。"""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:8]


def describe(name):
    value = os.environ.get(name, "")
    if not value:
        return "%s：未设置" % name, None
    line = "%s：长度 %d，指纹 %s" % (name, len(value), fingerprint(value))
    if looks_like_placeholder(value):
        line += "  <-- 还是示例占位值，登录一定失败"
    return line, value


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    config = os.environ.get("CONO_ERP_CONFIG") or None
    try:
        settings = Settings.load(config) if config else Settings.load()
    except Exception as exc:  # 配置坏了也要能看密钥
        print("读配置失败（不影响看密钥）：%s" % exc)
        settings = None

    api_env = settings.api.api_key_env if settings else "CONO_ERP_API_KEY"
    admin_env = settings.api.admin_key_env if settings else "CONO_ERP_ADMIN_KEY"

    print("服务端当前读到的密钥：")
    admin_line, admin_value = describe(admin_env)
    api_line, api_value = describe(api_env)
    print("  " + admin_line)
    print("  " + api_line)
    print()
    print("注意：这里读的是当前命令行的环境变量。服务如果在别的窗口启动，")
    print("      那边读到的才生效——重启服务前改的 env.bat 不算数。")

    if "--compare" not in args:
        return 0

    print()
    try:
        candidate = getpass.getpass("粘贴你输入的密钥（不回显）：")
    except (EOFError, KeyboardInterrupt):
        return 2
    candidate = candidate.strip().strip('"').strip("'")
    print("  输入长度 %d，指纹 %s" % (len(candidate), fingerprint(candidate)))

    if admin_value and candidate == admin_value:
        print("  匹配 ADMIN_KEY，管理界面可以登录")
        return 0
    if api_value and candidate == api_value:
        print("  匹配的是 API_KEY，不是 ADMIN_KEY；管理界面要用 ADMIN_KEY")
        return 1
    print("  两个都不匹配。核对 env.bat 里 %s 那一行" % admin_env)
    if candidate != candidate.strip():
        print("  提示：输入的串首尾有空格")
    return 1


if __name__ == "__main__":
    sys.exit(main())
