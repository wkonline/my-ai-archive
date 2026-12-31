# -*- coding: utf-8 -*-
"""ERP API 入口：健康检查 + 标准化数据接口。

网站只调用这里，不接触金蝶表结构。接口契约见
`05_Platform_Design/03_API契约草案.md`。
"""
from __future__ import annotations

import datetime
import ipaddress
import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from api.admin import build_admin_router
from api.security import same_secret
from connector.objects import get_entity
from connector.source import SourceDatabase, SourceUnavailable
from core import query_service
from core.settings import ConfigError, Settings
from core.store import TargetStore
from core.sync import SyncEngine

logger = logging.getLogger(__name__)

VERSION = "0.2.0"


def _now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def check_source(settings):
    """源库连通性 + 只读合规。任何异常都转成状态，不让健康检查 500。"""
    check = {"name": "source", "status": "ok", "detail": {}}
    database = SourceDatabase(settings.source)
    try:
        environment = database.environment()
        database.assert_read_only_login()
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
    except Exception as exc:
        check["status"] = "error"
        check["detail"] = {"message": str(exc), "read_only": False}
        logger.error("源库只读校验失败：%s", exc)
    finally:
        database.close()
    return check


def check_target(settings):
    check = {"name": "target", "status": "ok", "detail": {}}
    if settings.target.url_override:
        # 本地开发用的连接串（sqlite 等），不走 pyodbc
        try:
            store = TargetStore(settings.target.url())
            with store.engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            check["detail"] = {"url": settings.target.url_override,
                               "note": "本地开发连接串，非生产配置"}
        except Exception as exc:
            check["status"] = "error"
            check["detail"] = {"message": str(exc)}
        return check

    try:
        import pyodbc
    except ImportError:
        check["status"] = "skipped"
        check["detail"] = {"message": "未安装 pyodbc"}
        return check

    try:
        connection = pyodbc.connect(
            timeout=settings.target.timeout_seconds, autocommit=True,
            driver=settings.target.driver, server=settings.target.server,
            database=settings.target.database, uid=settings.target.user,
            pwd=settings.target.password, APP="cono-erp-api")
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


def _split_list(raw):
    """逗号分隔的配置项转列表，去掉空白和空项。"""
    return [item.strip() for item in (raw or "").split(",") if item.strip()]


def _network_allowed(request, allowed):
    """allowed 为空表示不限制；否则按 CIDR 白名单校验来源地址。"""
    if not allowed:
        return True
    client = request.client.host if request.client else ""
    try:
        address = ipaddress.ip_address(client)
    except ValueError:
        return False
    for item in allowed.split(","):
        item = item.strip()
        if not item:
            continue
        try:
            if address in ipaddress.ip_network(item, strict=False):
                return True
        except ValueError:
            logger.warning("网段配置无效：%s", item)
    return False


def _record_failed_run(settings, entity_name, mode, error):
    """引擎还没建起来就失败了（配置错、平台库连不上），手动补一条失败记录。"""
    try:
        store = TargetStore(settings.target.url())
        run_id = store.start_run(entity_name, mode)
        store.finish_run(run_id, "failed", error_message=str(error))
        store.record_error(entity_name, "sync", str(error))
    except Exception:
        logger.exception("记录同步失败时再次出错，跳过")


def default_sync_runner(settings):
    """管理界面手动触发同步时的默认执行方式：新建连接，跑完即关。"""
    def run(entity_name, mode="auto"):
        source = None
        try:
            store = TargetStore(settings.target.url())
            source = SourceDatabase(settings.source)
            source.assert_read_only_login()
            SyncEngine(source, store).sync(get_entity(entity_name), mode=mode)
        except Exception as exc:
            logger.exception("手动同步失败：%s", entity_name)
            _record_failed_run(settings, entity_name, mode, exc)
        finally:
            if source is not None:
                source.close()
    return run


def create_app(settings=None, store=None, sync_runner=None):
    app = FastAPI(
        title="CONO ERP Integration API",
        version=VERSION,
        description="金蝶 K3 只读集成平台。数据端点见 /docs。",
    )
    origins = _split_list(settings.api.cors_origins) if settings else []
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["X-API-Key", "Content-Type"],
        )

    state = {"store": store}

    def get_store():
        if state["store"] is None:
            if settings is None:
                raise HTTPException(status_code=503, detail="未加载配置")
            state["store"] = TargetStore(settings.target.url())
        return state["store"]

    def require_key(x_api_key: Optional[str] = Header(default=None,
                                                      alias="X-API-Key")):
        env = settings.api.api_key_env if settings else "CONO_ERP_API_KEY"
        expected = os.environ.get(env)
        if not expected:
            raise HTTPException(status_code=503, detail="服务端未配置 API Key")
        if not same_secret(x_api_key, expected):
            raise HTTPException(status_code=401, detail="API Key 无效")
        return True

    def get_or_404(entity, source_key):
        try:
            return query_service.get_object(get_store(), entity, source_key)
        except query_service.NotFound as exc:
            raise HTTPException(status_code=404, detail=str(exc))

    @app.middleware("http")
    async def restrict_network(request: Request, call_next):
        allowed = settings.api.allowed_networks if settings else ""
        if not _network_allowed(request, allowed):
            return JSONResponse(status_code=403, content={"detail": "来源地址不在允许网段"})
        return await call_next(request)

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

    api = APIRouter(prefix="/api/v1", dependencies=[Depends(require_key)],
                    tags=["data"])

    @api.get("/products", summary="产品列表")
    def products(page: int = Query(1, ge=1),
                 page_size: int = Query(50, ge=1, le=500),
                 search: Optional[str] = None,
                 code: Optional[str] = None,
                 name: Optional[str] = None):
        return query_service.list_objects(
            get_store(), "product", page=page, page_size=page_size,
            filters={"code": code, "name": name}, search=search,
            search_fields=("code", "name", "model"))

    @api.get("/products/{source_key}", summary="产品详情")
    def product(source_key: str):
        return get_or_404("product", source_key)

    @api.get("/customers", summary="客户列表")
    def customers(page: int = Query(1, ge=1),
                  page_size: int = Query(50, ge=1, le=500),
                  search: Optional[str] = None,
                  code: Optional[str] = None):
        return query_service.list_objects(
            get_store(), "customer", page=page, page_size=page_size,
            filters={"code": code}, search=search,
            search_fields=("code", "name", "short_name"))

    @api.get("/customers/{source_key}", summary="客户详情")
    def customer(source_key: str):
        return get_or_404("customer", source_key)

    @api.get("/suppliers", summary="供应商列表")
    def suppliers(page: int = Query(1, ge=1),
                  page_size: int = Query(50, ge=1, le=500),
                  search: Optional[str] = None):
        return query_service.list_objects(
            get_store(), "supplier", page=page, page_size=page_size,
            search=search, search_fields=("code", "name"))

    @api.get("/warehouses", summary="仓库列表")
    def warehouses(page: int = Query(1, ge=1),
                   page_size: int = Query(50, ge=1, le=500)):
        return query_service.list_objects(
            get_store(), "warehouse", page=page, page_size=page_size)

    @api.get("/inventory", summary="库存（按仓库、产品过滤）")
    def inventory(page: int = Query(1, ge=1),
                  page_size: int = Query(50, ge=1, le=500),
                  warehouse: Optional[str] = None,
                  item: Optional[str] = None):
        return query_service.list_inventory(
            get_store(), page=page, page_size=page_size,
            warehouse=warehouse, item=item)

    @api.get("/sales-orders", summary="销售订单（含明细）")
    def sales_orders(page: int = Query(1, ge=1),
                     page_size: int = Query(50, ge=1, le=500),
                     customer: Optional[str] = None,
                     date_from: Optional[str] = None,
                     date_to: Optional[str] = None):
        return query_service.list_sales_orders(
            get_store(), page=page, page_size=page_size, customer=customer,
            date_from=date_from, date_to=date_to)

    @api.get("/sales-orders/{source_key}", summary="销售订单详情")
    def sales_order(source_key: str):
        return get_or_404("sales_order", source_key)

    app.include_router(api)

    runner = sync_runner
    if runner is None and settings is not None:
        runner = default_sync_runner(settings)
    if runner is None:
        def runner(entity_name, mode="auto"):
            raise HTTPException(status_code=503, detail="未加载配置，无法同步")
    app.include_router(build_admin_router(settings, get_store, runner))
    return app


def load_settings_or_none():
    try:
        return Settings.load()
    except ConfigError as exc:
        logger.warning("配置未加载：%s", exc)
        return None


app = create_app(load_settings_or_none())
