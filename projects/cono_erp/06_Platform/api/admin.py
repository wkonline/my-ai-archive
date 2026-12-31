# -*- coding: utf-8 -*-
"""管理界面：仪表盘、同步任务、数据浏览、运行历史、错误、字段映射、日志、设置。

只读平台库，不直接连金蝶；手动同步通过回调交给调用方执行，
这样测试里可以换成假引擎，不需要真实数据库。
"""
from __future__ import annotations

import inspect
import logging
import os

from fastapi import APIRouter, BackgroundTasks, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from api.security import key_digest, same_secret
from connector.objects import ENTITIES, get_entity
from core import mapping, query_service

logger = logging.getLogger(__name__)

TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
COOKIE_NAME = "cono_admin"

ENTITY_LABELS = {
    "product": "产品资料",
    "customer": "客户资料",
    "supplier": "供应商",
    "warehouse": "仓库",
    "stock_place": "货位",
    "stock_place_group": "货位组",
    "unit": "计量单位",
    "item_class": "存货类别",
    "department": "部门",
    "employee": "职员",
    "currency": "币别",
    "inventory_current": "即时库存",
    "inventory_balance": "期间库存",
    "sales_order": "销售订单",
    "sales_order_line": "销售订单明细",
}

DATA_COLUMNS = 8


def entity_label(name):
    return ENTITY_LABELS.get(name, name)


_REQUEST_FIRST = None


def _render(templates, request, name, context, status_code=200):
    """兼容 starlette 新旧两种 TemplateResponse 签名。

    新版是 (request, name, context)，旧版是 (name, context)。
    部署环境按 requirements 锁的是旧版，开发机可能装到新版。
    按签名判断而不是靠捕获 TypeError，否则模板里的真实错误会被吞掉。
    """
    global _REQUEST_FIRST
    if _REQUEST_FIRST is None:
        params = list(inspect.signature(templates.TemplateResponse).parameters)
        _REQUEST_FIRST = bool(params) and params[0] == "request"
    context = dict(context, request=request)
    if _REQUEST_FIRST:
        return templates.TemplateResponse(request, name, context,
                                          status_code=status_code)
    return templates.TemplateResponse(name, context, status_code=status_code)


def _table_summary(entity):
    """表多的时候只列第一张，避免把表格挤变形。"""
    names = [table.name for table in entity.tables]
    if len(names) <= 2:
        return ", ".join(names)
    return "%s 等 %d 张" % (names[0], len(names))


def _tail(path, lines):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8", errors="replace") as handle:
        return "".join(handle.readlines()[-lines:])


def _client(request):
    client = request.client
    if not client:
        return "-"
    # 老版本 starlette 的 client 是普通元组，没有 .host
    return getattr(client, "host", None) or (client[0] if isinstance(client, tuple) else "-")


def _mask(value):
    return "已设置" if value else "未设置"


def build_admin_router(settings, get_store, sync_runner):
    router = APIRouter(prefix="/admin")
    templates = Jinja2Templates(directory=TEMPLATE_DIR)

    def admin_key():
        env = settings.api.admin_key_env if settings else "CONO_ERP_ADMIN_KEY"
        return os.environ.get(env)

    def is_authorised(request):
        expected = admin_key()
        if not expected:
            return False
        header = request.headers.get("X-Admin-Key")
        if same_secret(header, expected):
            return True
        return same_secret(request.cookies.get(COOKIE_NAME), key_digest(expected))

    def require_admin(request: Request):
        if not admin_key():
            raise HTTPException(status_code=503, detail="服务端未配置管理密钥")
        if not is_authorised(request):
            raise HTTPException(status_code=303, headers={"Location": "/admin/login"})

    def audit(request, action, target=None, detail=None):
        try:
            get_store().record_audit(_client(request), action, target, detail)
        except Exception:
            logger.exception("写审计失败：%s", action)

    def entity_rows():
        store = get_store()
        rows = []
        for entity in ENTITIES:
            state = store.get_state(entity.name) or {}
            rows.append({
                "name": entity.name,
                "label": entity_label(entity.name),
                "tables": _table_summary(entity),
                "mode": state.get("last_mode") or "-",
                "status": state.get("last_status"),
                "records": store.count_records(entity.name),
                "watermark": state.get("last_watermark"),
                "last_success_at": state.get("last_success_at"),
            })
        return rows

    def summary_of(rows):
        summary = {"entities": 0, "ok": 0, "never": 0, "failed": 0, "records": 0}
        for row in rows:
            summary["entities"] += 1
            summary["records"] += row["records"]
            if row["status"] == "success":
                summary["ok"] += 1
            elif row["status"] == "failed":
                summary["failed"] += 1
            else:
                summary["never"] += 1
        return summary

    # ------------------------------------------------------------ 登录

    @router.get("/login", response_class=HTMLResponse, include_in_schema=False)
    def login_form(request: Request):
        return _render(templates, request, "login.html", {})

    @router.post("/login", include_in_schema=False)
    def login(request: Request, key: str = Form("")):
        expected = admin_key()
        if not expected:
            return _render(templates, request, "login.html",
                           {"error": "服务端未配置管理密钥"}, status_code=503)
        if not same_secret(key, expected):
            logger.warning("管理界面登录失败，来源 %s", _client(request))
            audit(request, "login.failed")
            return _render(templates, request, "login.html",
                           {"error": "密钥不正确"}, status_code=401)
        response = RedirectResponse("/admin", status_code=303)
        response.set_cookie(COOKIE_NAME, key_digest(expected), httponly=True,
                            samesite="lax", max_age=8 * 3600)
        audit(request, "login.ok")
        return response

    @router.post("/logout", include_in_schema=False)
    def logout(request: Request):
        if is_authorised(request):
            audit(request, "logout")
        response = RedirectResponse("/admin/login", status_code=303)
        response.delete_cookie(COOKIE_NAME)
        return response

    # ------------------------------------------------------------ 页面

    @router.get("", response_class=HTMLResponse, include_in_schema=False)
    def dashboard(request: Request, queued: str = Query(default="")):
        require_admin(request)
        rows = entity_rows()
        flash = ("已提交同步任务：%s" % entity_label(queued)) if queued else None
        return _render(templates, request, "dashboard.html", {
            "page": "dashboard", "summary": summary_of(rows), "flash": flash,
            "runs": get_store().recent_runs(limit=5),
            "errors": get_store().recent_errors(limit=5),
        })

    @router.get("/sync", response_class=HTMLResponse, include_in_schema=False)
    def sync_page(request: Request, queued: str = Query(default="")):
        require_admin(request)
        rows = entity_rows()
        flash = ("已提交同步任务：%s" % entity_label(queued)) if queued else None
        return _render(templates, request, "sync.html",
                       {"page": "sync", "rows": rows, "flash": flash})

    @router.post("/sync/{entity_name}", include_in_schema=False)
    def trigger_sync(entity_name: str, background: BackgroundTasks,
                     request: Request, mode: str = Form("auto")):
        require_admin(request)
        try:
            get_entity(entity_name)
        except KeyError:
            raise HTTPException(status_code=404, detail="未知实体：%s" % entity_name)
        if mode not in ("auto", "full", "incremental"):
            raise HTTPException(status_code=422, detail="模式只能是 auto/full/incremental")
        background.add_task(sync_runner, entity_name, mode)
        logger.info("管理界面提交同步：%s (%s)", entity_name, mode)
        audit(request, "sync.trigger", entity_name, "mode=%s" % mode)
        return RedirectResponse("/admin/sync?queued=%s" % entity_name, status_code=303)

    @router.get("/data", response_class=HTMLResponse, include_in_schema=False)
    def data_page(request: Request, entity: str = Query(default="product"),
                  search: str = Query(default=""),
                  page: int = Query(default=1, ge=1),
                  page_size: int = Query(default=20, ge=1, le=200)):
        require_admin(request)
        try:
            get_entity(entity)
        except KeyError:
            raise HTTPException(status_code=404, detail="未知实体：%s" % entity)
        result = query_service.list_objects(
            get_store(), entity, page=page, page_size=page_size,
            search=search or None)
        columns = list(result["items"][0].keys()) if result["items"] else []
        if len(columns) > DATA_COLUMNS:
            columns = columns[:DATA_COLUMNS]
        return _render(templates, request, "data.html", {
            "result": dict(result, page=page, page_size=page_size),
            "entity": entity, "search": search, "columns": columns,
            "entities": [{"name": item.name, "label": entity_label(item.name)}
                         for item in ENTITIES],
        })

    @router.get("/runs", response_class=HTMLResponse, include_in_schema=False)
    def runs(request: Request, limit: int = Query(default=100, ge=1, le=500)):
        require_admin(request)
        return _render(templates, request, "runs.html",
                       {"page": "runs", "runs": get_store().recent_runs(limit=limit)})

    @router.get("/errors", response_class=HTMLResponse, include_in_schema=False)
    def errors(request: Request, limit: int = Query(default=100, ge=1, le=500)):
        require_admin(request)
        return _render(templates, request, "errors.html",
                       {"page": "errors",
                        "errors": get_store().recent_errors(limit=limit)})

    @router.get("/mappings", response_class=HTMLResponse, include_in_schema=False)
    def mappings(request: Request, entity: str = Query(default="product")):
        require_admin(request)
        try:
            get_entity(entity)
        except KeyError:
            raise HTTPException(status_code=404, detail="未知实体：%s" % entity)
        context = {
            "page": "mappings", "entity": entity,
            "entities": [{"name": item.name, "label": entity_label(item.name)}
                         for item in ENTITIES],
        }
        try:
            mapper = mapping.load(entity)
        except FileNotFoundError:
            context["missing"] = "config/mappings/%s.yaml" % entity
            return _render(templates, request, "mappings.html", context)
        fields = mapper.fields
        context["fields"] = fields
        context["summary"] = {
            "total": len(fields),
            "confirmed": sum(1 for field in fields if field.get("status") == "confirmed"),
            "pending": sum(1 for field in fields if field.get("status") != "confirmed"),
        }
        return _render(templates, request, "mappings.html", context)

    @router.get("/logs", response_class=HTMLResponse, include_in_schema=False)
    def logs(request: Request, lines: int = Query(default=200, ge=10, le=5000)):
        require_admin(request)
        directory = settings.logging.directory if settings else "logs"
        path = os.path.join(directory, "erp.log")
        return _render(templates, request, "logs.html",
                       {"page": "logs", "log_file": path, "lines": lines,
                        "content": _tail(path, lines)})

    @router.get("/settings", response_class=HTMLResponse, include_in_schema=False)
    def settings_page(request: Request):
        require_admin(request)
        sections = []
        if settings is not None:
            sections.append({"title": "金蝶源库（只读）", "rows": [
                ("服务器", settings.source.server),
                ("账套库", settings.source.database),
                ("驱动", settings.source.driver),
                ("账号", settings.source.user),
                ("密码", _mask(os.environ.get(settings.source.password_env))),
                ("超时（秒）", settings.source.timeout_seconds),
                ("每页行数", settings.source.page_size),
            ]})
            sections.append({"title": "平台库", "rows": [
                ("服务器", settings.target.server),
                ("数据库", settings.target.database),
                ("驱动", settings.target.driver),
                ("账号", settings.target.user),
                ("密码", _mask(os.environ.get(settings.target.password_env))),
                ("超时（秒）", settings.target.timeout_seconds),
            ]})
            sections.append({"title": "接口", "rows": [
                ("监听地址", settings.api.host),
                ("端口", settings.api.port),
                ("数据接口密钥", "%s（%s）" % (
                    settings.api.api_key_env,
                    _mask(os.environ.get(settings.api.api_key_env)))),
                ("管理密钥", "%s（%s）" % (
                    settings.api.admin_key_env,
                    _mask(os.environ.get(settings.api.admin_key_env)))),
                ("允许网段", settings.api.allowed_networks or "不限制"),
            ]})
            sections.append({"title": "日志", "rows": [
                ("目录", settings.logging.directory),
                ("级别", settings.logging.level),
                ("保留天数", settings.logging.keep_days),
            ]})
        try:
            audit_rows = get_store().recent_audit(limit=20)
        except Exception:
            # 老库升级后还没跑 init-db 时 audit_log 可能不存在，页面不能因此 500
            logger.exception("读取审计失败")
            audit_rows = []
        return _render(templates, request, "settings.html", {
            "page": "settings", "sections": sections,
            "config_path": settings.config_path if settings else "未加载配置",
            "audit": audit_rows,
        })

    return router
