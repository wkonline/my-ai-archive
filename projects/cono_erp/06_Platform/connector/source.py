# -*- coding: utf-8 -*-
"""金蝶源库只读连接。

三道防线：
  1. 账号层面：拒绝 sa；连接后检查 db_owner / sysadmin，命中即断开。
  2. 会话层面：READ UNCOMMITTED + NOLOCK，避免锁住金蝶业务表。
  3. 语句层面：connector.query.assert_read_only 拦截非 SELECT。
"""
from __future__ import annotations

import logging

from connector import query
from connector.objects import is_allowed_table

logger = logging.getLogger(__name__)


class SourceUnavailable(Exception):
    """源库连不上或查询失败。"""


class ReadOnlyLoginError(Exception):
    """账号不满足只读要求。"""


def build_connect_kwargs(settings, app_name="cono-erp"):
    """用关键字参数连接，不拼连接串。

    密码含 ; { } 时拼接的连接串会被 ODBC 驱动解析坏，
    报「没有提供任何 DSN 或 SERVER 关键字」——这类问题在探测脚本里已经踩过。
    """
    kwargs = {
        "driver": settings.driver,
        "server": settings.server,
        "database": settings.database,
        "uid": settings.user,
        "pwd": settings.password,
        "APP": app_name,
    }
    if getattr(settings, "encrypt", ""):
        # ODBC Driver 18 默认强制加密，连 SQL Server 2008 R2 时要显式关掉
        kwargs["Encrypt"] = settings.encrypt
    return kwargs


PERMISSION_SQL = """
SELECT IS_MEMBER('db_owner') AS is_db_owner,
       IS_MEMBER('sysadmin') AS is_sysadmin,
       IS_MEMBER('db_datawriter') AS is_datawriter,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'INSERT') AS can_insert,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'UPDATE') AS can_update,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'DELETE') AS can_delete,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'ALTER') AS can_alter
""".strip()

ENVIRONMENT_SQL = """
SELECT @@VERSION AS version,
       DB_NAME() AS database_name,
       SUSER_SNAME() AS login_name,
       SERVERPROPERTY('ProductVersion') AS product_version,
       SERVERPROPERTY('Edition') AS edition
""".strip()


class SourceDatabase:
    def __init__(self, settings):
        self.settings = settings
        self._connection = None

    # ------------------------------------------------------------ 连接

    def connect(self):
        if self._connection is not None:
            return self._connection
        try:
            import pyodbc
        except ImportError:
            raise SourceUnavailable("缺少 pyodbc，请先 pip install pyodbc")

        try:
            connection = pyodbc.connect(
                timeout=self.settings.timeout_seconds, autocommit=True,
                **build_connect_kwargs(self.settings))
        except Exception as exc:
            raise SourceUnavailable("连接源库失败：%s" % exc)

        connection.timeout = self.settings.timeout_seconds
        try:
            cursor = connection.cursor()
            try:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED")
            finally:
                cursor.close()
        except Exception:
            connection.close()
            raise

        self._connection = connection
        return connection

    def close(self):
        if self._connection is not None:
            try:
                self._connection.close()
            finally:
                self._connection = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    # ------------------------------------------------------------ 查询

    def fetch(self, sql, params=()):
        query.assert_read_only(sql)
        connection = self.connect()
        cursor = connection.cursor()
        try:
            cursor.execute(sql, *params)
            names = [d[0] for d in cursor.description]
            return [dict(zip(names, row)) for row in cursor.fetchall()]
        except Exception as exc:
            raise SourceUnavailable("查询失败：%s" % exc)
        finally:
            cursor.close()

    def fetch_one(self, sql, params=()):
        rows = self.fetch(sql, params)
        return rows[0] if rows else None

    # ------------------------------------------------------------ 自检

    def environment(self):
        return self.fetch_one(ENVIRONMENT_SQL) or {}

    def permission_snapshot(self):
        return self.fetch_one(PERMISSION_SQL) or {}

    def assert_read_only_login(self):
        """启动自检：账号必须不是管理员且无写权限。"""
        perms = self.permission_snapshot()
        problems = []
        for key, label in (("is_db_owner", "db_owner"), ("is_sysadmin", "sysadmin"),
                           ("is_datawriter", "db_datawriter"), ("can_insert", "INSERT"),
                           ("can_update", "UPDATE"), ("can_delete", "DELETE"),
                           ("can_alter", "ALTER")):
            if perms.get(key):
                problems.append(label)
        if problems:
            raise ReadOnlyLoginError(
                "源库账号具备写权限（%s），不符合只读要求，拒绝启动" % "、".join(problems))
        return perms

    # ------------------------------------------------------------ 分页

    def paginate(self, schema, table, columns, keys):
        """键集分页：TOP + WHERE 键 > 上一页末值。

        金蝶账套兼容级别为 80（SQL Server 2000 语义），ROW_NUMBER() 不可用，
        所以这里不用 ROW_NUMBER，也不需要 OFFSET/FETCH。
        键集分页还有个好处：深分页不会越翻越慢。
        """
        if not is_allowed_table(schema, table):
            raise query.QueryError("表不在白名单内：%s.%s" % (schema, table))

        page_size = self.settings.page_size
        last_values = None
        while True:
            sql = query.build_keyset_query(
                schema, table, columns, keys, limit=page_size,
                first_page=last_values is None)
            page_params = ()
            if last_values is not None:
                page_params = query.keyset_params(keys, last_values)

            rows = self.fetch(sql, page_params)
            if not rows:
                return
            yield rows
            if len(rows) < page_size:
                return
            last_values = [rows[-1][key] for key in keys]

    def paginate_where(self, schema, table, columns, keys, where=None, params=()):
        """带附加条件的键集分页，增量同步用（水位条件走 where）。"""
        if not is_allowed_table(schema, table):
            raise query.QueryError("表不在白名单内：%s.%s" % (schema, table))

        page_size = self.settings.page_size
        last_values = None
        while True:
            sql = query.build_keyset_query(
                schema, table, columns, keys, limit=page_size,
                first_page=last_values is None, extra_where=where)
            page_params = tuple(params)
            if last_values is not None:
                page_params += query.keyset_params(keys, last_values)

            rows = self.fetch(sql, page_params)
            if not rows:
                return
            yield rows
            if len(rows) < page_size:
                return
            last_values = [rows[-1][key] for key in keys]

    def read_by_keys(self, schema, table, columns, key_column, values, chunk=500):
        """按主键批量取行，分块避免超过 2100 个参数上限。"""
        if not is_allowed_table(schema, table):
            raise query.QueryError("表不在白名单内：%s.%s" % (schema, table))
        values = list(values)
        for start in range(0, len(values), chunk):
            part = values[start:start + chunk]
            sql = query.build_in_list_query(schema, table, columns, key_column,
                                            len(part))
            for row in self.fetch(sql, tuple(part)):
                yield row

    def read_entity(self, entity):
        """按实体全量读取，产出 (表名, 行)。全量/reconcile 用，同步编排在 core 层。"""
        for table in entity.tables:
            columns = list(table.columns)
            keys = [key for key in entity.keys if key in columns] or columns
            for page in self.paginate(table.schema, table.name, columns, keys):
                for row in page:
                    yield table.name, row
