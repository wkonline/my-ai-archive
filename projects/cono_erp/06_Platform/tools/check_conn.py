# -*- coding: utf-8 -*-
"""连通性自检：Python 版本、ODBC 驱动、配置、源库、平台库。

部署完第一件事就跑这个，它把"能不能连上"和"连上之后有没有权限"
一次问清楚，不用等同步失败才去猜。

用法：
    python tools/check_conn.py
    python tools/check_conn.py --config config/config.ini
"""
from __future__ import annotations

import argparse
import os
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.settings import ConfigError, Settings  # noqa: E402


def mask(value):
    if not value:
        return "（空）"
    text = str(value)
    return text if len(text) <= 3 else text[:1] + "***" + text[-1:]


def _width(text):
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
               for ch in text)


def line(title, value=""):
    print("  %s%s %s" % (title, " " * max(1, 24 - _width(title)), value))


def section(name):
    print("\n[%s]" % name)


def check_python():
    section("Python")
    line("版本", sys.version.split()[0])
    line("解释器", sys.executable)
    line("64 位", "是" if sys.maxsize > 2 ** 32 else "否（ODBC 驱动要装 32 位的）")


def check_drivers():
    section("ODBC 驱动")
    try:
        import pyodbc
    except ImportError:
        line("pyodbc", "未安装 —— 执行 python -m pip install -r requirements.txt")
        return None
    line("pyodbc 版本", getattr(pyodbc, "version", "未知"))
    drivers = pyodbc.drivers()
    if not drivers:
        line("可用驱动", "（空）—— 一个都没装")
    for name in drivers:
        line("可用驱动", name)
    return pyodbc


def check_config(settings):
    section("配置")
    line("配置文件", settings.config_path)
    line("源库 server", settings.source.server)
    line("源库 database", settings.source.database)
    line("源库 driver", settings.source.driver)
    line("源库账号", settings.source.user)
    line("平台库 server", settings.target.server)
    line("平台库 database", settings.target.database)
    line("平台库 driver", settings.target.driver)
    line("平台库账号", settings.target.user)
    if settings.target.url_override:
        line("平台库连接串", settings.target.url_override)
    for name in (settings.source.password_env, settings.target.password_env):
        line("环境变量 %s" % name,
             "已设置（%s）" % mask(os.environ.get(name)) if os.environ.get(name)
             else "未设置")


def check_source(settings, pyodbc):
    section("源库（金蝶，只读）")
    if pyodbc is None:
        line("跳过", "缺 pyodbc")
        return False
    from connector.source import SourceDatabase, SourceUnavailable
    database = SourceDatabase(settings.source)
    try:
        environment = database.environment()
        line("连接", "成功")
        line("数据库", environment.get("database_name"))
        line("版本", str(environment.get("product_version"))[:70])
        line("登录名", environment.get("login_name"))
        database.assert_read_only_login()
        line("只读校验", "通过")
        return True
    except SourceUnavailable as exc:
        line("连接", "失败：%s" % exc)
        return False
    except Exception as exc:
        line("只读校验", "失败：%s" % exc)
        return False
    finally:
        database.close()


def check_target(settings):
    section("平台库")
    try:
        from sqlalchemy import inspect, text
        from core.store import TargetStore
        store = TargetStore(settings.target.url())
        with store.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        line("连接", "成功")
        tables = inspect(store.engine).get_table_names()
        line("已有表", "%d 个" % len(tables))
        if not tables:
            line("提示", "库是空的，先执行 python manage.py init-db")
        elif "sync_run" not in tables:
            line("提示", "缺 sync_run 等表，执行 python manage.py init-db 补齐")
        return True
    except ConfigError as exc:
        line("配置", "不完整：%s" % exc)
        return False
    except Exception as exc:
        line("连接", "失败：%s" % exc)
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description="CONO ERP 连通性自检")
    parser.add_argument("--config", help="配置文件路径，默认 config/config.ini")
    args = parser.parse_args(argv)

    check_python()
    pyodbc = check_drivers()

    try:
        settings = Settings.load(args.config)
    except ConfigError as exc:
        section("配置")
        line("读取失败", exc)
        print("\n结论：先把 config/config.example.ini 复制成 config/config.ini 并填好。")
        return 2

    check_config(settings)
    source_ok = check_source(settings, pyodbc)
    target_ok = check_target(settings)

    section("结论")
    line("源库", "可用" if source_ok else "不可用")
    line("平台库", "可用" if target_ok else "不可用")
    if source_ok and target_ok:
        print("\n两边都通，可以执行：python manage.py init-db")
        return 0
    print("\n按上面失败的那一行去查，OPERATIONS.md 第五节有对照表。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
