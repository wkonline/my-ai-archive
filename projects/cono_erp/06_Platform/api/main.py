# -*- coding: utf-8 -*-
"""ERP API 入口（M1：健康检查）。

数据端点（/api/v1/products 等）在 M4 实现，接口契约见
`05_Platform_Design/03_API契约草案.md`。
"""
from __future__ import annotations

import datetime
import logging

from fastapi import FastAPI

from connector.source import SourceDatabase, SourceUnavailable
from core.settings import ConfigError, Settings

logger = logging.getLogger(__name__)

VERSION = "0.1.0"


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def check_source(settings):
    """源库连通性 + 只读合规。任何异常都转成状态，不让健康检查 500。"""
    check = {"name": "source", "status": "ok", "detail": {}}
    database = SourceDatabase(settings.source)
    try:
        environment = database.environment()
        permissions = database.assert_read_only_login()
        check["detail"] = {
            "database": environment.get("database_name"),
            "product_version": environment.get("product_version"),
            "login": environment.get("login_name"),
            "read_only": True,
        }
        logger.info("源库连通：%s (%s)", environment.get("database_name"),
                    environment.get("product_version"))
    except SourceUnavailable as exc:
        check["status"] = "error"
        check["detail"] = {"message": str(exc)}
        logger.warning("源库不可用：%s", exc)
    except Exception as exc:  # 只读校验失败
        check["status"] = "error"
        check["detail"] = {"message": str(exc), "read_only": False}
        logger.error("源库只读校验失败：%s", exc)
    finally:
        database.close()
    return check


def check_target(settings):
    check = {"name": "target", "status": "ok", "detail": {}}
    try:
        import pyodbc
    except ImportError:
        check["status"] = "skipped"
        check["detail"] = {"message": "未安装 pyodbc"}
        return check

    def value(name):
        return "{" + str(name).replace("}", "}}") + "}"

    connection_string = ";".join([
        "DRIVER=" + value(settings.target.driver),
        "SERVER=" + value(settings.target.server),
        "DATABASE=" + value(settings.target.database),
        "UID=" + value(settings.target.user),
        "PWD=" + value(settings.target.password),
        "APP=cono-erp-api",
    ]) + ";"
    try:
        connection = pyodbc.connect(connection_string,
                                    timeout=settings.target.timeout_seconds,
                                    autocommit=True)
        try:
            cursor = connection.cursor()
            try:
                cursor.execute("SELECT DB_NAME() AS name")
                row = cursor.fetchone()
                check["detail"] = {"database": row[0] if row else None}
            finally:
                cursor.close()
        finally:
            connection.close()
    except Exception as exc:
        check["status"] = "error"
        check["detail"] = {"message": str(exc)}
        logger.warning("平台库不可用：%s", exc)
    return check


def create_app(settings=None):
    app = FastAPI(
        title="CONO ERP Integration API",
        version=VERSION,
        description="金蝶 K3 只读集成平台。数据端点见 /docs。",
    )

    @app.get("/health", tags=["health"], summary="进程存活")
    def health():
        return {"status": "ok", "version": VERSION, "generated_at": _now()}

    @app.get("/health/deep", tags=["health"], summary="依赖与同步新鲜度")
    def health_deep():
        if settings is None:
            return {"status": "not_configured", "version": VERSION,
                    "generated_at": _now(),
                    "checks": [{"name": "config", "status": "error",
                                "detail": {"message": "未加载配置"}}]}
        checks = [check_source(settings), check_target(settings)]
        status = "ok" if all(c["status"] in ("ok", "skipped") for c in checks) else "degraded"
        return {"status": status, "version": VERSION, "generated_at": _now(),
                "checks": checks}

    return app


def load_settings_or_none():
    try:
        return Settings.load()
    except ConfigError as exc:
        logger.warning("配置未加载：%s", exc)
        return None


app = create_app(load_settings_or_none())
