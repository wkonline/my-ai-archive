# -*- coding: utf-8 -*-
"""命令行入口：建库、同步、查看状态。

用法：
  python manage.py init-db
  python manage.py sync --entity product
  python manage.py sync --all --mode full
  python manage.py status
  python manage.py serve            # 常驻，按间隔调度

配置来自 config/config.ini，密码只从环境变量读。
"""
from __future__ import annotations

import argparse
import logging
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from sqlalchemy import text  # noqa: E402

from connector.objects import ENTITIES, get_entity  # noqa: E402
from connector.source import SourceDatabase  # noqa: E402
from core.logging_setup import setup_logging
from core.netinfo import access_urls, is_loopback_host, port_in_use  # noqa: E402
from core.scheduler import Scheduler  # noqa: E402
from core.settings import ConfigError, Settings, looks_like_placeholder  # noqa: E402
from core.store import TargetStore  # noqa: E402
from core.sync import RetryPolicy, SyncEngine  # noqa: E402

logger = logging.getLogger("cono_erp.manage")

DEFAULT_INTERVALS = {
    "product": 3600,
    "customer": 3600,
    "supplier": 3600,
    "warehouse": 3600,
    "stock_place": 3600,
    "stock_place_group": 86400,
    "unit": 86400,
    "item_class": 86400,
    "department": 86400,
    "employee": 86400,
    "currency": 86400,
    "inventory_current": 900,
    "inventory_balance": 86400,
    "sales_order": 900,
    "sales_order_line": 900,
}


def build_parser():
    parser = argparse.ArgumentParser(prog="manage.py", description="CONO ERP 集成平台")
    parser.add_argument("--config", help="配置文件路径，默认 config/config.ini")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="在平台库建表")

    sync = sub.add_parser("sync", help="执行一次同步")
    target = sync.add_mutually_exclusive_group(required=True)
    target.add_argument("--entity", help="实体名，如 product")
    target.add_argument("--all", action="store_true", help="同步全部实体")
    sync.add_argument("--mode", default="auto",
                      choices=("auto", "full", "incremental"),
                      help="auto：有水位列走增量，否则全量重比对")

    sub.add_parser("status", help="查看同步状态与最近运行")

    serve = sub.add_parser("serve", help="常驻调度")
    serve.add_argument("--once", action="store_true", help="只跑一轮后退出")

    api = sub.add_parser("api", help="启动 API 与管理界面")
    api.add_argument("--host", help="监听地址，默认取配置")
    api.add_argument("--port", type=int, help="监听端口，默认取配置")
    return parser


def load_settings(args):
    try:
        return Settings.load(args.config)
    except ConfigError as exc:
        sys.stderr.write("配置错误：%s\n" % exc)
        raise SystemExit(2)


def open_store(settings):
    """连平台库并试一条 SELECT 1，连不上就给一句人话，不要抛堆栈。"""
    try:
        store = TargetStore(settings.target.url())
        with store.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return store
    except ConfigError as exc:
        sys.stderr.write("平台库配置不完整：%s\n" % exc)
        raise SystemExit(2)
    except Exception as exc:
        sys.stderr.write("平台库连接失败：%s\n" % exc)
        sys.stderr.write("请检查配置文件 [target] 段的 server / database / driver，"
                         "以及环境变量 %s 是否已设置。\n" % settings.target.password_env)
        raise SystemExit(2)


def build_engine(settings, store, retry=None):
    source = SourceDatabase(settings.source)
    source.assert_read_only_login()
    return SyncEngine(source, store, retry=retry)


def cmd_init_db(settings):
    store = open_store(settings)
    store.create_schema()
    print("平台库已就绪：%s / %s" % (settings.target.server, settings.target.database))
    return 0


def cmd_sync(settings, args):
    store = open_store(settings)
    engine = build_engine(settings, store)
    entities = list(ENTITIES) if args.all else [get_entity(args.entity)]
    failed = 0
    for entity in entities:
        try:
            stats = engine.sync(entity, mode=args.mode)
        except Exception as exc:
            failed += 1
            print("失败  %-20s %s" % (entity.name, exc))
        else:
            print("完成  %-20s 读取 %d，新增 %d，更新 %d，未变 %d，删除 %d" % (
                entity.name, stats["read"], stats["inserted"], stats["updated"],
                stats["unchanged"], stats["deleted"]))
    return 1 if failed else 0


def format_status(store):
    """把同步状态渲染成文本，便于人工核对与测试。"""
    rows = []
    for entity in ENTITIES:
        state = store.get_state(entity.name) or {}
        rows.append((entity.name,
                     state.get("last_mode") or "-",
                     state.get("last_status") or "未同步",
                     state.get("last_watermark") or "-",
                     state.get("last_success_at") or "-",
                     store.count_records(entity.name)))
    lines = ["%-20s %-12s %-8s %-20s %-20s %s" % (
        "实体", "模式", "状态", "水位", "最近成功", "记录数")]
    for row in rows:
        lines.append("%-20s %-12s %-8s %-20s %-20s %d" % row)

    runs = store.recent_runs(limit=10)
    if runs:
        lines.append("")
        lines.append("最近运行：")
        for run in runs:
            lines.append("  #%s %-20s %-12s %-8s 读 %s 增 %s 更 %s 删 %s %s" % (
                run["id"], run["entity"], run["mode"], run["status"],
                run["rows_read"], run["rows_inserted"], run["rows_updated"],
                run["rows_deleted"], run.get("error_message") or ""))
    return "\n".join(lines)


def cmd_status(settings):
    print(format_status(open_store(settings)))
    return 0


def cmd_serve(settings, args):
    store = open_store(settings)
    engine = build_engine(settings, store, retry=RetryPolicy(attempts=3, base_delay=5))
    scheduler = Scheduler(engine, ENTITIES, DEFAULT_INTERVALS)
    if args.once:
        results = scheduler.run_once()
        return 0 if all(item["ok"] for item in results) else 1
    logger.info("调度启动，共 %d 个实体", len(ENTITIES))
    scheduler.run_forever()
    return 0


def cmd_api(settings, args):
    import uvicorn

    # api.main 在导入时会按 CONO_ERP_CONFIG 建一个模块级实例，
    # 不指过去就会报"配置未加载"，还会白建一个用不上的 app
    os.environ.setdefault("CONO_ERP_CONFIG", settings.config_path)
    from api.main import create_app

    host = args.host or settings.api.host
    port = args.port or settings.api.port
    if not os.environ.get(settings.api.api_key_env):
        logger.warning("未设置 %s，数据接口会拒绝请求", settings.api.api_key_env)
    if not os.environ.get(settings.api.admin_key_env):
        logger.warning("未设置 %s，管理界面无法登录", settings.api.admin_key_env)
    for name in (settings.api.api_key_env, settings.api.admin_key_env):
        value = os.environ.get(name) or ""
        if looks_like_placeholder(value):
            logger.warning("%s 还是示例占位值（%s），登录和接口调用都会失败；"
                           "在 config\\env.bat 里换成自己编的随机串",
                           name, value[:12] + "...")
        if value and not value.isascii():
            logger.warning("%s 含非 ASCII 字符，浏览器能登录，但脚本调用接口要 URL 编码；"
                           "建议换成随机 ASCII 串", name)
    if port_in_use(host, port):
        logger.error("端口 %d 已被占用，服务起不来（浏览器会报「拒绝连接」）", port)
        logger.error("查占用进程：netstat -ano | findstr :%d，"
                     "或在 config.ini 里换个端口（如 8100）", port)
        return 1
    if is_loopback_host(host):
        logger.warning("监听 %s，只有这台机器能访问；局域网要用就把 [api] host 改成 0.0.0.0", host)
    if port in (8000, 8001, 8002):
        logger.warning("端口 %d 和网站用的端口重叠（8000 老版 / 8001 前端 / "
                       "8002 新版 API）；同机部署请改用 8100", port)

    urls = access_urls(host, port)
    logger.info("管理界面：%s", urls[0])
    for url in urls[1:]:
        logger.info("局域网可访问：%s", url)
    if host in ("0.0.0.0", "::"):
        api_urls = access_urls(host, port, "/api/v1")
        logger.info("网站调用地址：%s", api_urls[-1] if len(api_urls) > 1 else api_urls[0])
        if not settings.api.allowed_networks:
            logger.warning("监听 0.0.0.0 但没配 allowed_networks："
                           "同一局域网里任何机器都能打开管理界面")
        logger.warning("当前是明文 HTTP，管理密钥会以明文经过局域网；"
                       "只在可信内网使用")
    uvicorn.run(create_app(settings), host=host, port=port)
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        settings = load_settings(args)
    except ConfigError as exc:
        print("配置错误：%s" % exc, file=sys.stderr)
        return 2
    setup_logging(settings.logging.directory, settings.logging.level,
                  settings.logging.keep_days)

    if args.command == "init-db":
        return cmd_init_db(settings)
    if args.command == "sync":
        return cmd_sync(settings, args)
    if args.command == "status":
        return cmd_status(settings)
    if args.command == "serve":
        return cmd_serve(settings, args)
    if args.command == "api":
        return cmd_api(settings, args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
