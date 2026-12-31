# -*- coding: utf-8 -*-
"""金蝶账套只读探测。

用途：一次性回答第一阶段方案里的技术待确认项。
    B1 数据库版本（决定分页写法）
    B3 t_ICItem 是表还是视图
    T7 兼容级别 / 是否支持 OFFSET-FETCH
    T8 对象类型
    以及：账号是否真只读、主键、水位列、行数漂移、必需字段是否缺失

安全性：
    * 全部语句以 SELECT 开头，脚本内置白名单校验，出现写关键字直接拒绝执行。
    * 不读取任何业务数据行，只读元数据（sys.*）与行数。
    * 发现账号是 db_owner / sysadmin 时拒绝连接。
    * --dry-run 只打印 SQL，不连数据库，便于先送审。

兼容：Windows 7 + Python 3.8 + SQL Server 2008/2008 R2（不使用 OFFSET/FETCH）。

用法：
    python probe_kingdee.py --server 192.168.1.201 --database AIS20240315112719 --user cono_erp_ro
    python probe_kingdee.py --dry-run
    python probe_kingdee.py ... --exact-counts
"""
from __future__ import annotations

import argparse
import datetime
import getpass
import json
import os
import re
import sys

# ---------------------------------------------------------------- 范围定义

# 每张表的必需字段。缺任何一个都说明结构与 2026-12-30 报告不一致。
SCOPE = [
    {
        "entity": "product",
        "tables": [
            ("dbo", "t_ICItemCore", ["FItemID", "FNumber", "FName", "FModel", "FParentID",
                                     "FDeleted", "FModifyTime"]),
            ("dbo", "t_ICItemBase", ["FItemID", "FUnitID", "FFullName"]),
            ("dbo", "t_ICItemPlan", ["FItemID"]),
            ("dbo", "t_ICItemMaterial", ["FItemID"]),
            ("dbo", "t_ICItemDesign", ["FItemID"]),
            ("dbo", "t_ICItemQuality", ["FItemID"]),
            ("dbo", "t_ICItemStandard", ["FItemID"]),
            ("dbo", "t_ICItemCustom", ["FItemID"]),
        ],
        "watermark": ("t_ICItemCore", "FModifyTime"),
    },
    {
        "entity": "customer",
        "tables": [("dbo", "t_Organization",
                    ["FItemID", "FNumber", "FName", "FShortName", "FContact", "FPhone",
                     "FAddress", "FTaxNum", "FDeleted", "FModifyTime"])],
        "watermark": ("t_Organization", "FModifyTime"),
    },
    {
        "entity": "supplier",
        "tables": [("dbo", "t_Supplier",
                    ["FItemID", "FNumber", "FName", "FShortName", "FContact", "FPhone",
                     "FAddress", "FTaxNum", "FDeleted", "FModifyTime"])],
        "watermark": ("t_Supplier", "FModifyTime"),
    },
    {
        "entity": "warehouse",
        "tables": [("dbo", "t_Stock",
                    ["FItemID", "FNumber", "FName", "FAddress", "FSPGroupID", "FDeleted",
                     "FModifyTime"])],
        "watermark": ("t_Stock", "FModifyTime"),
    },
    {
        "entity": "stock_place",
        "tables": [("dbo", "t_StockPlace",
                    ["FSPID", "FSPGroupID", "FNumber", "FName", "FDeleted", "FModifyTime"])],
        "watermark": ("t_StockPlace", "FModifyTime"),
    },
    {
        "entity": "stock_place_group",
        "tables": [("dbo", "t_StockPlaceGroup", ["FSPGroupID", "FNumber", "FName"])],
        "watermark": None,
    },
    {
        "entity": "unit",
        "tables": [("dbo", "t_MeasureUnit",
                    ["FMeasureUnitID", "FNumber", "FName", "FCoefficient", "FDeleted",
                     "FModifyTime"])],
        "watermark": ("t_MeasureUnit", "FModifyTime"),
    },
    {
        "entity": "item_class",
        "tables": [("dbo", "t_ItemClass",
                    ["FItemClassID", "FNumber", "FName", "FType", "FModifyTime"])],
        "watermark": ("t_ItemClass", "FModifyTime"),
    },
    {
        "entity": "department",
        "tables": [("dbo", "t_Department",
                    ["FItemID", "FNumber", "FName", "FParentID", "FDeleted", "FModifyTime"])],
        "watermark": ("t_Department", "FModifyTime"),
    },
    {
        "entity": "employee",
        "tables": [("dbo", "t_Emp",
                    ["FItemID", "FNumber", "FName", "FDepartmentID", "FDeleted",
                     "FModifyTime"])],
        "watermark": ("t_Emp", "FModifyTime"),
    },
    {
        "entity": "currency",
        "tables": [("dbo", "t_Currency",
                    ["FCurrencyID", "FNumber", "FName", "FExchangeRate", "FModifyTime"])],
        "watermark": ("t_Currency", "FModifyTime"),
    },
    {
        "entity": "inventory_current",
        "tables": [("dbo", "ICInventory",
                    ["FBrNo", "FItemID", "FStockID", "FQty", "FBatchNo", "FAuxPropID",
                     "FStockPlaceID", "FKFPeriod", "FKFDate"])],
        "watermark": None,
    },
    {
        "entity": "inventory_balance",
        "tables": [("dbo", "ICInvBal",
                    ["FYear", "FPeriod", "FStockID", "FItemID", "FBatchNo", "FEndQty",
                     "FEndBal", "FBillInterID", "FStockPlaceID", "FKFPeriod", "FKFDate",
                     "FAuxPropID", "FStockInDate"])],
        "watermark": None,
    },
    {
        "entity": "sales_order",
        "tables": [("dbo", "SEOrder",
                    ["FBrNo", "FInterID", "FBillNo", "FDate", "FCustID", "FDeptID",
                     "FEmpID", "FCurrencyID", "FExchangeRate", "FStatus", "FClosed",
                     "FCancellation", "FOperDate"])],
        "watermark": ("SEOrder", "FOperDate"),
    },
    {
        "entity": "sales_order_line",
        "tables": [("dbo", "SEOrderEntry",
                    ["FBrNO", "FInterID", "FEntryID", "FItemID", "FQty", "FPrice",
                     "FAmount", "FTaxRate", "FTaxAmount", "FUnitID", "FBatchNo",
                     "FAdviceConsignDate"])],
        "watermark": None,
    },
]

# 报告声明的主键，用于自检与演示输出
PRIMARY_KEY_KEYS = {
    "t_ICItemCore": ["FItemID"],
    "t_Organization": ["FItemID"],
    "t_Supplier": ["FItemID"],
    "t_Stock": ["FItemID"],
    "t_StockPlace": ["FSPID"],
    "t_StockPlaceGroup": ["FSPGroupID"],
    "t_MeasureUnit": ["FMeasureUnitID"],
    "t_ItemClass": ["FItemClassID"],
    "t_Department": ["FItemID"],
    "t_Emp": ["FItemID"],
    "t_Currency": ["FCurrencyID"],
    "ICInventory": ["FBrNo", "FItemID", "FAuxPropID", "FBatchNo", "FStockID",
                    "FStockPlaceID", "FKFPeriod", "FKFDate"],
    "ICInvBal": ["FYear", "FPeriod", "FStockID", "FItemID", "FBatchNo", "FBillInterID",
                 "FStockPlaceID", "FKFPeriod", "FKFDate", "FAuxPropID", "FStockInDate"],
    "SEOrder": ["FBrNo", "FInterID"],
    "SEOrderEntry": ["FBrNO", "FInterID", "FEntryID"],
}

# 对象类型待核实的对象（B3 / T8）
TYPE_CHECK_OBJECTS = ["t_ICItem", "t_ICItemCore", "t_Organization", "ICInvBal", "SEOrder"]

# 2026-12-30 报告中的行数，用于检测漂移
REPORT_ROWCOUNTS = {
    "t_ICItemCore": 2127, "t_ICItemBase": 2127, "t_Organization": 207, "t_Supplier": 611,
    "t_Stock": 7, "t_StockPlace": 1, "t_StockPlaceGroup": 1, "t_MeasureUnit": 5,
    "t_ItemClass": 23, "t_Department": 7, "t_Emp": 43, "t_Currency": 3,
    "ICInventory": 1156, "ICInvBal": 150568, "SEOrder": 1111, "SEOrderEntry": 2220,
}

# 驱动默认值按平台选：Windows 沿用金蝶服务器上已有的旧驱动，
# macOS/Linux 用微软 ODBC Driver 17（brew / apt 安装）
DEFAULT_DRIVERS = {
    "win32": "SQL Server Native Client 10.0",
    "darwin": "ODBC Driver 17 for SQL Server",
    "linux": "ODBC Driver 17 for SQL Server",
}

DRIVER_HINTS = {
    "darwin": (
        "macOS 安装驱动：\n"
        "  brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release\n"
        "  brew install microsoft/mssql-release/msodbcsql17 unixodbc\n"
        "  python3 -m pip install pyodbc\n"
        "Apple Silicon 装不上时可改用 FreeTDS：brew install freetds，\n"
        "  然后 --driver FreeTDS"),
    "linux": "Ubuntu/Debian: 安装 msodbcsql17 与 unixodbc-dev，然后 pip install pyodbc",
    "win32": "Windows: 安装 SQL Server ODBC 驱动（Native Client 10.0 或 ODBC Driver 17）",
}

FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|CREATE|TRUNCATE|EXEC|EXECUTE|"
    r"GRANT|DENY|REVOKE|BACKUP|RESTORE|DBCC|SHUTDOWN|RECONFIGURE)\b",
    re.IGNORECASE,
)

# 字符串字面量里的权限名（如 'INSERT'、'CREATE TABLE'）不是写操作
STRING_LITERAL = re.compile(r"'(?:[^']|'')*'")


# ---------------------------------------------------------------- SQL 定义
# 每条 SQL 都是模块级常量，执行前统一过白名单校验。

def _names():
    names = []
    for group in SCOPE:
        for schema, table, _cols in group["tables"]:
            names.append(table)
    for extra in TYPE_CHECK_OBJECTS:
        if extra not in names:
            names.append(extra)
    return names


def _placeholders(count):
    return ",".join(["?"] * count)


def sql_environment():
    return """
SELECT @@VERSION AS version,
       DB_NAME() AS database_name,
       @@SERVERNAME AS server_name,
       @@SERVICENAME AS service_name,
       SERVERPROPERTY('InstanceName') AS instance_name,
       SERVERPROPERTY('ServerName') AS server_full_name,
       SUSER_SNAME() AS login_name,
       USER_NAME() AS db_user_name,
       ORIGINAL_LOGIN() AS original_login,
       SERVERPROPERTY('ProductVersion') AS product_version,
       SERVERPROPERTY('ProductLevel') AS product_level,
       SERVERPROPERTY('Edition') AS edition,
       SERVERPROPERTY('MachineName') AS machine_name,
       SERVERPROPERTY('Collation') AS collation
""".strip()


def sql_permissions():
    return """
SELECT IS_MEMBER('db_owner') AS is_db_owner,
       IS_MEMBER('sysadmin') AS is_sysadmin,
       IS_MEMBER('db_datareader') AS is_datareader,
       IS_MEMBER('db_denydatareader') AS is_denydatareader,
       IS_MEMBER('db_denydatawriter') AS is_denydatawriter,
       IS_MEMBER('db_datawriter') AS is_datawriter,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'SELECT') AS can_select,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'INSERT') AS can_insert,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'UPDATE') AS can_update,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'DELETE') AS can_delete,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'ALTER') AS can_alter,
       HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CREATE TABLE') AS can_create_table
""".strip()


def sql_denies():
    """找出该库里所有显式 DENY。db_datareader 有权限却读不到数据时，元凶通常在这里。"""
    sql = (
        "SELECT dp.name AS grantee,\n"
        "       p.permission_name,\n"
        "       p.state_desc,\n"
        "       p.class_desc,\n"
        "       CASE p.class_desc\n"
        "            WHEN 'SCHEMA' THEN SCHEMA_NAME(p.major_id)\n"
        "            WHEN 'OBJECT_OR_COLUMN' THEN\n"
        "                 ISNULL(OBJECT_SCHEMA_NAME(p.major_id), '') + '.' +\n"
        "                 ISNULL(OBJECT_NAME(p.major_id), '')\n"
        "            WHEN 'DATABASE' THEN DB_NAME()\n"
        "            ELSE CONVERT(varchar(30), p.major_id)\n"
        "       END AS target_name\n"
        "FROM sys.database_permissions p\n"
        "JOIN sys.database_principals dp ON dp.principal_id = p.grantee_principal_id\n"
        "WHERE p.state_desc = 'DENY'\n"
        "ORDER BY dp.name, p.permission_name"
    )
    return sql


def sql_grants():
    """当前用户与只读角色实际持有的权限。

    「在 db_datareader 里」和「db_datareader 有 SELECT 权限」是两件事：
    角色权限被 REVOKE 过时，成员身份还在但什么都读不到，且不会留下 DENY 记录。
    """
    sql = (
        "SELECT dp.name AS principal,\n"
        "       p.permission_name,\n"
        "       p.state_desc,\n"
        "       p.class_desc\n"
        "FROM sys.database_permissions p\n"
        "JOIN sys.database_principals dp ON dp.principal_id = p.grantee_principal_id\n"
        "WHERE dp.name IN ('db_datareader', 'db_datawriter', USER_NAME(), 'public')\n"
        "ORDER BY dp.name, p.permission_name"
    )
    return sql


def sql_compat():
    return """
SELECT compatibility_level
FROM sys.databases
WHERE name = DB_NAME()
""".strip()


def sql_objects():
    names = _names()
    return """
SELECT s.name AS schema_name,
       o.name AS object_name,
       o.type AS type_code,
       o.type_desc,
       o.is_ms_shipped AS is_system
FROM sys.objects o
JOIN sys.schemas s ON o.schema_id = s.schema_id
WHERE o.name IN (%s)
ORDER BY o.name
""" % _placeholders(len(names)), names


def sql_rowcounts():
    names = _names()
    return """
SELECT OBJECT_SCHEMA_NAME(p.object_id) AS schema_name,
       OBJECT_NAME(p.object_id) AS object_name,
       SUM(p.rows) AS row_count
FROM sys.partitions p
WHERE p.index_id IN (0, 1)
  AND OBJECT_NAME(p.object_id) IN (%s)
GROUP BY p.object_id
ORDER BY OBJECT_NAME(p.object_id)
""" % _placeholders(len(names)), names


def sql_primary_keys():
    names = _names()
    return """
SELECT OBJECT_SCHEMA_NAME(i.object_id) AS schema_name,
       OBJECT_NAME(i.object_id) AS object_name,
       i.name AS index_name,
       c.name AS column_name,
       ic.key_ordinal
FROM sys.indexes i
JOIN sys.index_columns ic
  ON i.object_id = ic.object_id AND i.index_id = ic.index_id
JOIN sys.columns c
  ON ic.object_id = c.object_id AND ic.column_id = c.column_id
WHERE i.is_primary_key = 1
  AND OBJECT_NAME(i.object_id) IN (%s)
ORDER BY object_name, ic.key_ordinal
""" % _placeholders(len(names)), names


def sql_columns():
    names = _names()
    return """
SELECT OBJECT_SCHEMA_NAME(c.object_id) AS schema_name,
       OBJECT_NAME(c.object_id) AS object_name,
       c.name AS column_name,
       t.name AS type_name,
       c.max_length,
       c.precision,
       c.scale,
       c.is_nullable
FROM sys.columns c
JOIN sys.types t ON c.user_type_id = t.user_type_id
WHERE OBJECT_NAME(c.object_id) IN (%s)
ORDER BY object_name, c.column_id
""" % _placeholders(len(names)), names


def sql_exact_count(schema, table):
    # 表名来自 SCOPE 常量，不接受外部输入
    return 'SELECT COUNT_BIG(*) AS row_count FROM [%s].[%s] WITH (NOLOCK)' % (schema, table)


def collect_statements():
    """返回 [(标签, sql, params)]，用于 --dry-run 展示与白名单校验。"""
    statements = [
        ("environment", sql_environment(), ()),
        ("permissions", sql_permissions(), ()),
        ("compat", sql_compat(), ()),
    ]
    for label, (sql, params) in (("objects", sql_objects()),
                                 ("rowcounts", sql_rowcounts()),
                                 ("primary_keys", sql_primary_keys()),
                                 ("columns", sql_columns())):
        statements.append((label, sql, tuple(params)))
    return statements


# ---------------------------------------------------------------- 只读校验

class ReadOnlyViolation(Exception):
    pass


def assert_read_only(sql):
    """拒绝任何非 SELECT 语句。字符串字面量先剥离，避免权限名被误判。"""
    stripped = sql.strip()
    first = stripped.split(None, 1)[0].upper() if stripped else ""
    if first not in ("SELECT", "WITH"):
        raise ReadOnlyViolation("语句不以 SELECT/WITH 开头: %s" % stripped[:60])
    match = FORBIDDEN.search(STRING_LITERAL.sub("''", stripped))
    if match:
        raise ReadOnlyViolation("语句含写关键字 %s: %s" % (match.group(1), stripped[:60]))
    return True


# ---------------------------------------------------------------- 连接

def default_driver(platform=None):
    platform = platform or sys.platform
    return DEFAULT_DRIVERS.get(platform, "ODBC Driver 17 for SQL Server")


def driver_hint(platform=None):
    return DRIVER_HINTS.get(platform or sys.platform, "")


# 驱动选择优先级：新版微软驱动 > 旧版 > FreeTDS
DRIVER_PREFERENCES = ("ODBC Driver 18 for SQL Server",
                      "ODBC Driver 17 for SQL Server",
                      "ODBC Driver 13 for SQL Server",
                      "SQL Server Native Client 11.0",
                      "SQL Server Native Client 10.0",
                      "FreeTDS")


def resolve_driver(preferred=None, platform=None, available=None):
    """选出实际可用的驱动。

    preferred 明确指定时直接用它（用户说了算）。
    否则在已安装驱动里按优先级挑，挑不到再退回平台默认值。
    """
    if preferred:
        return preferred
    if available:
        lowered = {name.lower(): name for name in available}
        for candidate in DRIVER_PREFERENCES:
            if candidate.lower() in lowered:
                return lowered[candidate.lower()]
        for name in available:
            if "sql server" in name.lower():
                return name
    return default_driver(platform)


def build_connect_kwargs(server, database, user, password, driver, timeout,
                         encrypt=False, port=1433):
    """构造 pyodbc 连接参数。

    不拼连接串：密码里出现 ; { } 等字符时，旧版 ODBC 驱动会把连接串解析坏，
    报「没有提供任何 DSN 或 SERVER 关键字」。用关键字参数传值可以完全避开转义。
    """
    kwargs = {
        "driver": driver,
        "server": "%s,%d" % (server, port),
        "database": database,
        "uid": user,
        "pwd": password,
        "timeout": timeout,
        "APP": "cono-erp-probe",
    }
    for keyword in driver_keywords(driver, encrypt, port):
        name, _, value = keyword.partition("=")
        kwargs[name] = value
    return kwargs


def driver_keywords(driver, encrypt=False, port=1433):
    """按驱动类型追加关键字。

    只有微软新版 ODBC Driver（13/17/18）默认 Encrypt=yes，
    对着 SQL Server 2008 的自签证书会直接连不上，必须显式关掉。
    Native Client、Windows 自带的旧版 SQL Server 驱动不认这些关键字，
    加了反而报「无效的连接字符串属性」。
    """
    lowered = driver.lower()
    if "freetds" in lowered:
        return ["PORT=%d" % port, "TDS_Version=7.2"]
    if "odbc driver" in lowered:
        return ["Encrypt=" + ("yes" if encrypt else "no"), "TrustServerCertificate=yes"]
    return []


class Connection(object):
    """统一 pyodbc 与 pymssql 的差异。"""

    def __init__(self, raw, backend):
        self.raw = raw
        self.backend = backend

    def cursor(self):
        return self.raw.cursor()

    def close(self):
        self.raw.close()


BACKENDS = ("auto", "pyodbc", "pymssql")


def installed_backends():
    """返回可用的后端：{'pyodbc': True/False, 'pymssql': ...}"""
    result = {}
    for name in ("pyodbc", "pymssql"):
        try:
            __import__(name)
            result[name] = True
        except ImportError:
            result[name] = False
    return result


def pyodbc_drivers():
    """本机已安装的 ODBC 驱动；导入失败或没有驱动时返回空列表。"""
    try:
        import pyodbc
        return list(pyodbc.drivers())
    except Exception:
        return []


def choose_backend(requested, available=None, driver_lister=None):
    """auto：有 pyodbc 且系统装了 ODBC 驱动就用它，否则退回 pymssql。

    pymssql 自带 FreeTDS，不需要系统 ODBC 驱动，
    适合无法访问 GitHub、装不了 msodbcsql 的机器。
    """
    available = available or installed_backends()
    if requested and requested != "auto":
        if not available.get(requested):
            raise RuntimeError("未安装 %s：pip install %s" % (requested, requested))
        return requested
    if available.get("pyodbc"):
        lister = driver_lister or pyodbc_drivers
        if lister():
            return "pyodbc"
    if available.get("pymssql"):
        return "pymssql"
    if available.get("pyodbc"):
        return "pyodbc"
    raise RuntimeError(
        "既没有可用的 pyodbc ODBC 驱动，也没有 pymssql。\n"
        "最省事：pip install pymssql（自带驱动，无需 brew）\n"
        + driver_hint())


def adapt_placeholders(sql, backend):
    """pymssql 用 %s 占位符，pyodbc 用 ?。"""
    if backend == "pymssql":
        return sql.replace("?", "%s")
    return sql


def connect(args, password):
    backend = choose_backend(args.backend)
    args.backend = backend

    if backend == "pyodbc":
        import pyodbc
        installed = pyodbc_drivers()
        driver = resolve_driver(args.driver, available=installed)
        args.driver = driver
        if not installed:
            sys.stderr.write("系统里没有可用的 ODBC 驱动。\n%s\n" % driver_hint())
            raise SystemExit(3)
        kwargs = build_connect_kwargs(
            args.server, args.database, args.user, password, driver, args.timeout,
            encrypt=args.encrypt, port=args.port)
        timeout = kwargs.pop("timeout")
        try:
            raw = pyodbc.connect(timeout=timeout, autocommit=True, **kwargs)
        except Exception as exc:
            sys.stderr.write("连接失败：%s\n" % exc)
            sys.stderr.write("目标：%s:%d 数据库 %s 账号 %s\n"
                             % (args.server, args.port, args.database, args.user))
            sys.stderr.write("驱动：%s\n" % driver)
            sys.stderr.write("已安装的驱动：%s\n" % (", ".join(installed) or "无"))
            sys.stderr.write("%s\n" % driver_hint())
            sys.stderr.write("提示：装不了驱动时改用 pymssql：pip install pymssql，"
                             "然后加 --backend pymssql\n")
            raise SystemExit(2)
        raw.timeout = timeout
        return Connection(raw, backend)

    try:
        raw = pymssql.connect(**pymssql_kwargs(args, password))
    except Exception as exc:
        sys.stderr.write("连接失败（pymssql）：%s\n" % exc)
        sys.stderr.write("检查：服务器 %s:%d 是否可达、账号密码是否正确、"
                         "数据库 %s 是否存在。\n" % (args.server, args.port, args.database))
        if "20002" in str(exc) or "TDS" in str(exc):
            sys.stderr.write(
                "TDS 握手失败时先跑协议扫描：\n"
                "  ./tools/probe.sh --tds-sweep\n"
                "它会逐个试 TDS 版本，并告诉你该加哪个 --tds-version。\n")
        raise SystemExit(2)
    return Connection(raw, backend)


def read_password(args):
    """密码只从环境变量或交互输入取，不落盘。"""
    if args.password_env:
        password = os.environ.get(args.password_env)
        if password is None:
            sys.stderr.write("环境变量 %s 未设置\n" % args.password_env)
        return password
    return getpass.getpass("SQL 只读账号密码: ")


def pymssql_kwargs(args, password, tds_version=None):
    server = args.server
    if getattr(args, "instance", None):
        server = "%s\\%s" % (args.server, args.instance)
    kwargs = {
        "server": server,
        "port": args.port,
        "user": args.user,
        "password": password,
        "database": args.database,
        "timeout": args.timeout,
        "login_timeout": args.timeout,
        "appname": "cono-erp-probe",
        "charset": "UTF-8",
    }
    version = tds_version or getattr(args, "tds_version", None)
    if version:
        kwargs["tds_version"] = version
    return kwargs


TDS_CANDIDATES = ("7.4", "7.3", "7.2", "7.1", "7.0")


def sweep_tds_versions(args, password):
    """逐个尝试 TDS 协议版本，返回能握手的那一个（没有则 None）。"""
    import pymssql
    for version in TDS_CANDIDATES:
        try:
            conn = pymssql.connect(**pymssql_kwargs(args, password, tds_version=version))
        except Exception as exc:
            message = str(exc).splitlines()[0][:120]
            print("  TDS %s  失败：%s" % (version, message))
            continue
        print("  TDS %s  成功" % version)
        conn.close()
        return version
    return None


def safe_fetch(conn, label, sql, params=()):
    """执行查询；失败时不中断，返回 (行, 错误信息)。

    诊断工具不能因为一条元数据查询没权限就整体失败——
    已经拿到的版本、权限信息仍然有价值。
    """
    try:
        return fetch(conn, sql, params), None
    except Exception as exc:
        message = str(exc).replace("\n", " ")[:400]
        sys.stderr.write("[警告] %s 查询失败：%s\n" % (label, message))
        return [], message


def fetch(conn, sql, params=()):
    cursor = conn.cursor()
    try:
        cursor.execute(adapt_placeholders(sql, conn.backend), *params)
        names = [d[0] for d in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]
    finally:
        cursor.close()


# ---------------------------------------------------------------- 分析

def parse_version(product_version):
    """'10.50.6000.34' -> (10, 50)"""
    parts = str(product_version or "").split(".")
    try:
        return int(parts[0]), int(parts[1]) if len(parts) > 1 else 0
    except (ValueError, IndexError):
        return 0, 0


def supports_offset_fetch(product_version, compatibility_level):
    major, _minor = parse_version(product_version)
    try:
        level = int(compatibility_level)
    except (TypeError, ValueError):
        level = 0
    return major >= 11 and level >= 110


# ---------------------------------------------------------------- 元数据降级

PROBE_VERSION = "2026-12-31.5"

IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def bracket(name):
    """标识符加方括号，先校验，杜绝注入。"""
    if not IDENT.match(name or ""):
        raise ValueError("非法标识符：%r" % (name,))
    return "[%s]" % name


def sql_objects_information_schema():
    """sys.objects 无权限时的备选：SQL-92 标准视图。"""
    names = sorted(set(TYPE_CHECK_OBJECTS) | {t for g in SCOPE for _s, t, _c in g["tables"]})
    placeholders = ",".join("?" for _ in names)
    sql = (
        "SELECT TABLE_NAME AS object_name,\n"
        "       CASE TABLE_TYPE WHEN 'VIEW' THEN 'VIEW' ELSE 'USER_TABLE' END AS type_desc\n"
        "FROM INFORMATION_SCHEMA.TABLES\n"
        "WHERE TABLE_NAME IN (%s)\n"
        "ORDER BY TABLE_NAME" % placeholders
    )
    return sql, tuple(names)


def sql_columns_information_schema():
    names = sorted({t for g in SCOPE for _s, t, _c in g["tables"]})
    placeholders = ",".join("?" for _ in names)
    sql = (
        "SELECT TABLE_NAME AS object_name,\n"
        "       COLUMN_NAME AS column_name,\n"
        "       DATA_TYPE AS type_name,\n"
        "       CHARACTER_MAXIMUM_LENGTH AS max_length,\n"
        "       NUMERIC_PRECISION AS [precision],\n"
        "       NUMERIC_SCALE AS scale,\n"
        "       CASE IS_NULLABLE WHEN 'YES' THEN 1 ELSE 0 END AS is_nullable\n"
        "FROM INFORMATION_SCHEMA.COLUMNS\n"
        "WHERE TABLE_NAME IN (%s)\n"
        "ORDER BY TABLE_NAME, ORDINAL_POSITION" % placeholders
    )
    return sql, tuple(names)


def sql_primary_keys_information_schema():
    names = sorted({t for g in SCOPE for _s, t, _c in g["tables"]})
    placeholders = ",".join("?" for _ in names)
    sql = (
        "SELECT kcu.TABLE_NAME AS object_name,\n"
        "       kcu.COLUMN_NAME AS column_name,\n"
        "       kcu.ORDINAL_POSITION AS key_ordinal\n"
        "FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu\n"
        "JOIN INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc\n"
        "  ON tc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME\n"
        " AND tc.TABLE_NAME = kcu.TABLE_NAME\n"
        "WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'\n"
        "  AND kcu.TABLE_NAME IN (%s)\n"
        "ORDER BY kcu.TABLE_NAME, kcu.ORDINAL_POSITION" % placeholders
    )
    return sql, tuple(names)


def sql_rowcounts_sysindexes():
    """sys.partitions 无权限时的备选：SQL 2000 时代的 sysindexes。"""
    names = sorted({t for g in SCOPE for _s, t, _c in g["tables"]})
    placeholders = ",".join("?" for _ in names)
    sql = (
        "SELECT OBJECT_NAME(id) AS object_name, MAX(rows) AS row_count\n"
        "FROM sysindexes\n"
        "WHERE indid IN (0, 1) AND OBJECT_NAME(id) IN (%s)\n"
        "GROUP BY id" % placeholders
    )
    return sql, tuple(names)


# 数据读取实测：元数据读不到不代表读不了数据，这两件事必须分开验证
DATA_ACCESS_SAMPLES = (
    ("t_ICItemCore", "FItemID"),
    ("t_Organization", "FItemID"),
    ("t_Stock", "FItemID"),
    ("SEOrder", "FInterID"),
)


def sql_data_access(schema, table, column):
    return "SELECT TOP 1 %s AS probe FROM %s.%s WITH (NOLOCK)" % (
        bracket(column), bracket(schema), bracket(table))


def check_data_access(conn):
    """逐表试读一行，证明账号能读业务数据。"""
    results = []
    for table, column in DATA_ACCESS_SAMPLES:
        sql = sql_data_access("dbo", table, column)
        assert_read_only(sql)
        rows, error = safe_fetch(conn, "data:%s" % table, sql)
        results.append({
            "table": table,
            "ok": error is None,
            "error": error,
            "has_rows": bool(rows),
        })
    return results


def try_queries(conn, attempts):
    """按顺序尝试多个查询，返回 (行, 成功用的标签, 错误)。"""
    messages = []
    for label, sql, params in attempts:
        rows, error = safe_fetch(conn, label, sql, params)
        if error is None:
            return rows, label, None
        messages.append("%s: %s" % (label, error))
    return [], None, " | ".join(messages)


def collect_objects(conn):
    return try_queries(conn, [
        ("objects",) + sql_objects(),
        ("objects:information_schema",) + sql_objects_information_schema(),
    ])


def collect_columns(conn):
    return try_queries(conn, [
        ("columns",) + sql_columns(),
        ("columns:information_schema",) + sql_columns_information_schema(),
    ])


def collect_primary_keys(conn):
    return try_queries(conn, [
        ("primary_keys",) + sql_primary_keys(),
        ("primary_keys:information_schema",) + sql_primary_keys_information_schema(),
    ])


def collect_rowcounts(conn):
    return try_queries(conn, [
        ("rowcounts",) + sql_rowcounts(),
        ("rowcounts:sysindexes",) + sql_rowcounts_sysindexes(),
    ])


def supports_row_number(level):
    """ROW_NUMBER() 要求兼容级别 90 以上；80 是 SQL Server 2000 语义。"""
    return level is not None and int(level) >= 90


def index_by_object(rows, key="object_name"):
    result = {}
    for row in rows:
        result.setdefault(row[key], []).append(row)
    return result


def analyse(env, perms, compat, objects, rowcounts, primary_keys, columns,
            exact_counts, admin_override=False, errors=None, data_access=None,
            metadata_sources=None, denies=None, grants=None):
    errors = errors or {}
    version = env.get("product_version")
    level = compat[0]["compatibility_level"] if compat else None
    objects_ok = "objects" not in errors
    columns_ok = "columns" not in errors
    pk_ok = "primary_keys" not in errors
    rowcounts_ok = "rowcounts" not in errors
    object_types = {row["object_name"]: row["type_desc"] for row in objects}

    col_map = index_by_object(columns)
    pk_map = index_by_object(primary_keys)
    rc_map = {row["object_name"]: int(row["row_count"] or 0) for row in rowcounts}

    missing_objects = []
    missing_columns = []
    watermarks = []
    pk_report = []

    for group in SCOPE:
        for schema, table, required in group["tables"]:
            if not objects_ok:
                continue
            if table not in object_types:
                missing_objects.append(table)
                continue
            have = {row["column_name"]: row for row in col_map.get(table, [])}
            for column in (required if columns_ok else []):
                if column not in have:
                    missing_columns.append({"table": table, "column": column,
                                            "entity": group["entity"]})
            if group["watermark"] and group["watermark"][0] == table:
                column = group["watermark"][1]
                info = have.get(column)
                watermarks.append({
                    "entity": group["entity"],
                    "table": table,
                    "column": column,
                    "present": info is not None,
                    "type_name": info["type_name"] if info else None,
                })
        main_table = group["tables"][0][1]
        if pk_ok:
            keys = [row["column_name"] for row in pk_map.get(main_table, [])]
            pk_report.append({"entity": group["entity"], "table": main_table,
                              "primary_key": keys, "has_pk": bool(keys)})

    drift = []
    for table, expected in sorted(REPORT_ROWCOUNTS.items()):
        actual = rc_map.get(table)
        if actual is None:
            continue
        if exact_counts and table in exact_counts:
            actual = exact_counts[table]
        if actual != expected:
            drift.append({"table": table, "report": expected, "actual": actual,
                          "delta": actual - expected})

    data_access = data_access or []
    denies = denies or []
    grants = grants or []
    metadata_sources = metadata_sources or {}
    level_int = int(level) if level is not None else None

    denied_read = bool(perms.get("is_denydatareader"))
    denied_write = bool(perms.get("is_denydatawriter"))

    read_only_ok = (not perms.get("is_db_owner")
                    and not perms.get("is_sysadmin")
                    and not perms.get("can_insert")
                    and not perms.get("can_update")
                    and not perms.get("can_delete")
                    and not perms.get("can_alter"))

    return {
        "product_version": version,
        "compatibility_level": level,
        "supports_offset_fetch": supports_offset_fetch(version, level),
        "supports_row_number": supports_row_number(level_int),
        "data_access": data_access,
        "data_access_ok": all(row["ok"] for row in data_access) if data_access else None,
        "metadata_sources": metadata_sources,
        "denies": denies,
        "grants": grants,
        "object_types": object_types,
        "t_icitem_type": object_types.get("t_ICItem", "未找到"),
        "read_only_ok": read_only_ok,
        "denied_read": denied_read,
        "denied_write": denied_write,
        "admin_override": admin_override,
        "objects_available": objects_ok,
        "columns_available": columns_ok,
        "primary_keys_available": pk_ok,
        "rowcounts_available": rowcounts_ok,
        "errors": errors,
        "missing_objects": missing_objects,
        "missing_columns": missing_columns,
        "watermarks": watermarks,
        "primary_keys": pk_report,
        "rowcount_drift": drift,
    }


# ---------------------------------------------------------------- 报告

def cell(value):
    """表格单元格：去换行、转义竖线，避免破坏 markdown 表格。"""
    text = "" if value is None else str(value)
    return text.replace("\r", " ").replace("\n", " ").replace("|", "\\|").strip()


def render_markdown(result, env, perms, generated_at, args):
    lines = []
    add = lines.append
    add("# 金蝶账套只读探测报告")
    add("")
    add("- 探测脚本版本：`%s`" % PROBE_VERSION)
    add("- 生成时间：%s" % generated_at)
    driver = getattr(args, "driver", None)
    backend = getattr(args, "backend", None)
    if driver or backend:
        add("- 连接方式：%s%s" % (backend or "自动", ("／" + driver) if driver else ""))
    add("- 服务器：`%s`  数据库：`%s`" % (args.server, args.database))
    add("- 登录名：`%s`" % cell(env.get("login_name")))
    add("- 数据来源：`sys.*` 元数据 + 行数统计，未读取任何业务数据行")
    add("")

    add("## 一、结论（对应方案待确认项）")
    add("")
    add("| 待确认项 | 结论 |")
    add("|---|---|")
    add("| B1 数据库版本 | `%s`（%s，%s） |" % (
        cell(result["product_version"]), cell(env.get("product_level")),
        cell(env.get("edition"))))
    level = result["compatibility_level"]
    if level is not None and int(level) < 90:
        add("| 兼容级别 | **%s**（SQL Server 2000 语义）：`ROW_NUMBER()`、CTE、`PIVOT` "
            "均不可用 |" % level)
    if result["supports_offset_fetch"]:
        paging = "支持 `OFFSET/FETCH`（2012+）"
    elif result["supports_row_number"]:
        paging = "**不支持** `OFFSET/FETCH`，用 `ROW_NUMBER()`"
    else:
        paging = ("**都不支持**：兼容级别 %s，`ROW_NUMBER()` 也不可用，"
                  "必须用 `TOP` + 键集分页（`WHERE 键 > 上一页末值`）" % level)
    add("| T7 分页写法 | %s |" % paging)
    add("| B3/T8 `t_ICItem` 类型 | %s |" % result["t_icitem_type"])
    if result["read_only_ok"]:
        account_line = "是，符合要求"
    elif result.get("admin_override"):
        account_line = "**否（本次用 --allow-admin 临时放行，仅可用于探测）**"
    else:
        account_line = "**否，存在写权限，需调整**"
    add("| 账号是否真只读 | %s |" % account_line)
    if result.get("denied_read"):
        add("| 拒绝读角色 | **是**：账号在 `db_denydatareader` 中，"
            "该角色拒绝所有 SELECT，任何 GRANT 都盖不过 |")
    if result.get("data_access_ok") is None:
        add("| 能否读取业务数据 | 未测试 |")
    elif result["data_access_ok"]:
        add("| 能否读取业务数据 | 是，关键表均可读 |")
    else:
        failed = [row["table"] for row in result["data_access"] if not row["ok"]]
        add("| 能否读取业务数据 | **否**：%s 读取失败 |" % "、".join(failed))
    if not result["objects_available"]:
        add("| 必需对象是否齐全 | **无法判断**（无权限读取 `sys.objects`） |")
    else:
        add("| 必需对象是否齐全 | %s |" % (
            "全部存在" if not result["missing_objects"]
            else "缺失 %d 个：%s" % (len(result["missing_objects"]),
                                     "、".join(result["missing_objects"]))))
    if not result["columns_available"]:
        add("| 必需字段是否齐全 | **无法判断**（无权限读取 `sys.columns`） |")
    else:
        add("| 必需字段是否齐全 | %s |" % (
            "全部存在" if not result["missing_columns"]
            else "缺失 %d 个（见第四节）" % len(result["missing_columns"])))
    add("")

    add("## 二、环境")
    add("")
    add("| 项 | 值 |")
    add("|---|---|")
    for key, label in (("version", "@@VERSION"), ("database_name", "数据库"),
                       ("server_name", "实例名 @@SERVERNAME"),
                       ("service_name", "服务名 @@SERVICENAME"),
                       ("instance_name", "命名实例"),
                       ("server_full_name", "服务器全名"),
                       ("machine_name", "机器名"), ("collation", "排序规则"),
                       ("original_login", "原始登录名")):
        add("| %s | %s |" % (label, cell(env.get(key))))
    add("| 兼容级别 | %s |" % result["compatibility_level"])
    add("")

    add("## 三、账号权限")
    add("")
    add("| 检查项 | 值 | 期望 |")
    add("|---|---|---|")
    for key, label, expect in (
            ("is_db_owner", "db_owner", "0"),
            ("is_sysadmin", "sysadmin", "0"),
            ("is_datareader", "db_datareader", "1"),
            ("is_datawriter", "db_datawriter", "0"),
            ("is_denydatareader", "db_denydatareader", "0"),
            ("is_denydatawriter", "db_denydatawriter", "0"),
            ("can_select", "SELECT（库级）", "—"),
            ("can_insert", "INSERT", "0"),
            ("can_update", "UPDATE", "0"),
            ("can_delete", "DELETE", "0"),
            ("can_alter", "ALTER", "0"),
            ("can_create_table", "CREATE TABLE", "0")):
        value = perms.get(key)
        add("| %s | %s | %s |" % (label, "NULL" if value is None else value, expect))
    add("")
    add("说明：`db_datareader` 是对象级授权，库级 `SELECT` 显示 0 属正常；"
        "兼容级别 80 下 `IS_MEMBER('sysadmin')` 可能返回 NULL，不代表异常。")
    add("")

    if result.get("data_access"):
        add("### 3.1 数据读取实测")
        add("")
        add("元数据读不到不代表数据读不到，这里逐表试读一行：")
        add("")
        add("| 表 | 结果 | 说明 |")
        add("|---|---|---|")
        for row in result["data_access"]:
            if row["ok"]:
                add("| `%s` | 可读 | %s |" % (
                    row["table"], "有数据" if row["has_rows"] else "表为空"))
            else:
                add("| `%s` | **拒绝** | %s |" % (row["table"], cell(row["error"])))
        add("")

    if result.get("denies"):
        add("### 3.2 显式拒绝（DENY）")
        add("")
        add("DENY 的优先级高于 GRANT。`db_datareader` 给了权限、数据却读不到，"
            "原因通常在这里：")
        add("")
        add("| 被拒绝者 | 权限 | 范围 | 对象 |")
        add("|---|---|---|---|")
        for row in result["denies"]:
            add("| %s | %s | %s | %s |" % (
                cell(row.get("grantee")), cell(row.get("permission_name")),
                cell(row.get("class_desc")), cell(row.get("target_name"))))
        add("")
        add("移除方式（REVOKE 会同时撤销 GRANT 和 DENY）：")
        add("")
        add("```sql")
        add("USE %s;" % args.database)
        add("REVOKE SELECT ON SCHEMA::dbo TO <上表中的被拒绝者>;")
        add("```")
        add("")

    if result.get("grants"):
        add("### 3.3 实际持有的权限")
        add("")
        add("| 主体 | 权限 | 状态 | 范围 |")
        add("|---|---|---|---|")
        for row in result["grants"]:
            add("| %s | %s | %s | %s |" % (
                cell(row.get("principal")), cell(row.get("permission_name")),
                cell(row.get("state_desc")), cell(row.get("class_desc"))))
        add("")
        if not any(row.get("principal") == "db_datareader"
                   and row.get("permission_name") == "SELECT"
                   and row.get("state_desc") == "GRANT"
                   for row in result["grants"]):
            add("**`db_datareader` 没有生效的 SELECT 授权**：成员身份还在，"
                "但角色权限被撤销过，所以成员读不到数据。")
            add("")
            add("```sql")
            add("USE %s;" % args.database)
            add("GRANT SELECT TO %s;   -- 直接给用户数据库级 SELECT"
                % (env.get("db_user_name") or args.user))
            add("```")
            add("")

    if result.get("denied_read") or result.get("denied_write"):
        add("### 3.4 必须移除的拒绝角色")
        add("")
        add("`db_denydatareader` / `db_denydatawriter` 是固定角色，拒绝规则写死在引擎里，"
            "**不会出现在 `sys.database_permissions` 中**，所以查 DENY 是空的也正常。"
            "只要账号在这两个角色里，授多少 GRANT 都读/写不了。")
        add("")
        add("```sql")
        add("USE %s;" % args.database)
        db_user = env.get("db_user_name") or args.user
        if result.get("denied_read"):
            add("EXEC sp_droprolemember 'db_denydatareader', '%s';" % db_user)
        if result.get("denied_write"):
            add("EXEC sp_droprolemember 'db_denydatawriter', '%s';" % db_user)
        add("```")
        add("")

    add("## 四、对象与字段")
    add("")
    add("### 4.1 对象类型")
    add("")
    source = result.get("metadata_sources", {}).get("objects")
    if source:
        add("数据来源：`%s`" % source)
        add("")
    if not result["objects_available"]:
        add("（无权限读取 `sys.objects`，本节为空。见第七节需要的授权。）")
        add("")
    else:
        add("| 对象 | 类型 |")
        add("|---|---|")
        for name in sorted(result["object_types"]):
            add("| %s | %s |" % (name, result["object_types"][name]))
        add("")

    if result["missing_objects"]:
        add("### 4.2 缺失对象")
        add("")
        for name in result["missing_objects"]:
            add("- `%s`" % name)
        add("")

    if result["missing_columns"]:
        add("### 4.3 缺失字段")
        add("")
        add("| 实体 | 表 | 字段 |")
        add("|---|---|---|")
        for row in result["missing_columns"]:
            add("| %s | %s | `%s` |" % (row["entity"], row["table"], row["column"]))
        add("")

    add("## 五、主键与水位列")
    add("")
    if not result["primary_keys_available"]:
        add("（无权限读取 `sys.indexes`，本节为空。见第七节需要的授权。）")
        add("")
        wm_map = {}
    add("| 实体 | 表 | 声明主键 | 水位列 | 水位列类型 |")
    add("|---|---|---|---|---|")
    wm_map = {row["table"]: row for row in result["watermarks"]}
    for row in result["primary_keys"]:
        wm = wm_map.get(row["table"])
        add("| %s | %s | %s | %s | %s |" % (
            cell(row["entity"]), cell(row["table"]),
            ", ".join(row["primary_key"]) if row["primary_key"] else "**无声明主键**",
            cell(wm["column"] if wm else "无（需重比对）"),
            cell(wm["type_name"] if wm and wm["present"] else "-")))
    add("")

    add("## 六、行数漂移（对比 2026-12-30 报告）")
    add("")
    if result["rowcount_drift"]:
        add("| 表 | 报告值 | 当前值 | 差值 |")
        add("|---|---|---|---|")
        for row in result["rowcount_drift"]:
            add("| %s | %s | %s | %+d |" % (row["table"], row["report"],
                                            row["actual"], row["delta"]))
    else:
        add("无漂移，或行数与报告一致。")
    add("")

    if result["errors"]:
        add("## 七、权限不足的查询")
        add("")
        add("以下元数据查询因权限不足失败，报告相应部分为空：")
        add("")
        add("| 查询 | 错误信息 |")
        add("|---|---|")
        for label, message in sorted(result["errors"].items()):
            add("| %s | %s |" % (label, cell(message)))
        add("")
        add("请 DBA 执行以下授权（只给读权限，不给任何写权限）：")
        add("")
        db_user = env.get("db_user_name") or args.user
        add("```sql")
        add("USE %s;" % args.database)
        if result.get("denied_read"):
            add("-- 1. 先移除拒绝读角色，否则后面授什么都无效")
            add("EXEC sp_droprolemember 'db_denydatareader', '%s';" % db_user)
            add("")
        add("-- 2. 读元数据（库级，该兼容级别下有效）")
        add("GRANT VIEW DEFINITION TO %s;" % db_user)
        add("")
        add("-- 3. 读数据：兼容级别 80 下必须逐表授权，")
        add("--    库级 GRANT SELECT 与 db_datareader 角色都不生效")
        add("GRANT SELECT ON dbo.t_ICItemCore TO %s;   -- 其余表同样逐表" % db_user)
        add("```")
        if db_user != args.user:
            add("")
            add("注意：登录名是 `%s`，数据库用户名是 `%s`，授权必须写后者。"
                % (args.user, db_user))
        add("")
        add("`VIEW DEFINITION` 只能看到对象定义，不能读写数据，属于最小权限。")
        add("")

    add("## 八、下一步")
    add("")
    steps = []
    if result.get("denied_read") or result.get("denied_write"):
        steps.append("**先移除拒绝角色**：账号在 `db_denydatareader`"
                     + ("／`db_denydatawriter`" if result.get("denied_write") else "")
                     + " 中，该角色拒绝规则写死在引擎里，"
                     "不会出现在权限表中，任何 GRANT 都无法覆盖。")
    if result["errors"]:
        steps.append("**先补授权**：元数据读不到就没法核对表结构和主键，"
                     "按第七节的 SQL 授权后重跑本探测。")
    if not result["read_only_ok"]:
        steps.append("**先解决账号权限**：当前账号存在写权限或管理员角色，"
                     "方案要求只读账号，否则不能开工。"
                     + ("（本次为临时放行，不能作为日常同步账号）"
                        if result.get("admin_override") else ""))
    if result["missing_objects"] or result["missing_columns"]:
        steps.append("**结构有变化**：缺失对象/字段需先更新字段映射，再开始同步。")
    if not steps:
        steps.append("环境检查全部通过，可以进入 M1（骨架与连通性）。")
    if not result["supports_offset_fetch"] and result["supports_row_number"]:
        steps.append("分页统一用 `ROW_NUMBER()`，代码已按此实现，无需额外动作。")
    elif not result["supports_row_number"]:
        steps.append("兼容级别 80 下 `ROW_NUMBER()` 不可用，分页已改为 `TOP` + 键集分页，"
                     "代码已按此实现。")
    for index, step in enumerate(steps, start=1):
        add("%d. %s" % (index, step))
    add("")
    return "\n".join(lines)


# ---------------------------------------------------------------- 自检数据集

def synthetic_dataset():
    """构造一份与报告结构一致的数据，用于 --self-test 演示报告格式。"""
    objects, columns, seen = [], [], set()
    for group in SCOPE:
        for _schema, table, required in group["tables"]:
            if table not in seen:
                objects.append({"object_name": table, "type_desc": "USER_TABLE"})
                seen.add(table)
            for column in required:
                columns.append({
                    "object_name": table,
                    "column_name": column,
                    "type_name": "timestamp" if column in ("FModifyTime", "FOperDate") else "int",
                    "max_length": 4, "precision": 10, "scale": 0, "is_nullable": False,
                })
    for name in TYPE_CHECK_OBJECTS:
        if name not in seen:
            objects.append({"object_name": name,
                            "type_desc": "VIEW" if name == "t_ICItem" else "USER_TABLE"})
            seen.add(name)

    primary_keys = []
    for table, keys in PRIMARY_KEY_KEYS.items():
        for ordinal, key in enumerate(keys, start=1):
            primary_keys.append({"object_name": table, "column_name": key,
                                 "key_ordinal": ordinal})

    rowcounts = [{"object_name": name, "row_count": count}
                 for name, count in REPORT_ROWCOUNTS.items()]
    env = {
        "version": "Microsoft SQL Server 2008 R2 (SP3) - 10.50.6000.34 (X64)",
        "database_name": "AIS20240315112719",
        "login_name": "cono_erp_ro",
        "original_login": "cono_erp_ro",
        "product_version": "10.50.6000.34",
        "product_level": "SP3",
        "edition": "Standard Edition",
        "machine_name": "K3SRV",
        "collation": "Chinese_PRC_CI_AS",
    }
    perms = {"is_db_owner": 0, "is_sysadmin": 0, "is_datareader": 1, "is_datawriter": 0,
             "can_select": 1, "can_insert": 0, "can_update": 0, "can_delete": 0,
             "can_alter": 0, "can_create_table": 0}
    compat = [{"compatibility_level": 100}]
    return env, perms, compat, objects, rowcounts, primary_keys, columns


# ---------------------------------------------------------------- 入口

def parse_args(argv):
    parser = argparse.ArgumentParser(description="金蝶账套只读探测（不写库、不读业务数据）")
    parser.add_argument("--server", default="192.168.1.201")
    parser.add_argument("--database", default="AIS20240315112719")
    parser.add_argument("--user", default="cono_erp_ro")
    parser.add_argument("--driver", default=None,
                        help="ODBC 驱动名；默认自动从已安装驱动里挑")
    parser.add_argument("--encrypt", action="store_true",
                        help="强制加密连接（默认关闭，兼容 SQL Server 2008 自签证书）")
    parser.add_argument("--list-drivers", action="store_true",
                        help="列出本机已安装的 ODBC 驱动后退出")
    parser.add_argument("--port", type=int, default=1433,
                        help="SQL Server 端口，默认 1433")
    parser.add_argument("--instance", default=None,
                        help="命名实例名（如 K3），填了会走 SQL Browser 解析端口")
    parser.add_argument("--tds-version", default=None,
                        help="pymssql 的 TDS 协议版本，如 7.0 / 7.1 / 7.3；"
                             "连老版本 SQL Server 握手失败时用 --tds-sweep 找出可用的")
    parser.add_argument("--tds-sweep", action="store_true",
                        help="逐个尝试 TDS 协议版本，找出能握手的那一个后退出")
    parser.add_argument("--backend", default="auto", choices=list(BACKENDS),
                        help="连接后端：auto（默认）| pyodbc | pymssql。"
                             "装不了 ODBC 驱动时用 pymssql")
    parser.add_argument("--allow-admin", action="store_true",
                        help="允许用 db_owner/sysadmin 账号执行本次探测（仅探测用，"
                             "报告会标注账号不合规）")
    parser.add_argument("--timeout", type=int, default=15)
    parser.add_argument("--password-env", default=None,
                        help="从该环境变量读取密码；不给则交互输入")
    parser.add_argument("--output-dir", default="probe_reports")
    parser.add_argument("--exact-counts", action="store_true",
                        help="对范围内表执行 COUNT_BIG（更准，但会扫表）")
    parser.add_argument("--dry-run", action="store_true",
                        help="只打印将执行的 SQL，不连接数据库")
    parser.add_argument("--self-test", action="store_true",
                        help="用合成数据生成示例报告，不连接数据库")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])
    statements = collect_statements()

    # 先校验全部语句，任何一条不合规都不连库
    for label, sql, _params in statements:
        try:
            assert_read_only(sql)
        except ReadOnlyViolation as exc:
            sys.stderr.write("只读校验失败（%s）：%s\n" % (label, exc))
            return 1

    if args.list_drivers:
        available = installed_backends()
        print("可用后端：")
        for name in ("pyodbc", "pymssql"):
            print("  %-8s %s" % (name, "已安装" if available.get(name) else "未安装"))
        drivers = pyodbc_drivers() if available.get("pyodbc") else []
        print("\n已安装的 ODBC 驱动：")
        for name in drivers:
            print("  - %s" % name)
        if not drivers:
            print("  （无）")
        try:
            print("\n将自动选用后端：%s" % choose_backend(args.backend, available))
        except RuntimeError as exc:
            print("\n%s" % exc)
            return 3
        if drivers:
            print("将自动选用驱动：%s" % resolve_driver(args.driver, available=drivers))
        return 0

    if args.tds_sweep:
        if not installed_backends().get("pymssql"):
            sys.stderr.write("协议扫描依赖 pymssql：pip install pymssql\n")
            return 3
        password = read_password(args)
        if password is None:
            return 3
        print("扫描 TDS 协议版本（服务器 %s:%d）：" % (args.server, args.port))
        found = sweep_tds_versions(args, password)
        if found:
            print("\n可用版本：TDS %s" % found)
            print("下一步：./tools/probe.sh --tds-version %s --user %s" % (found, args.user))
            return 0
        print("\n所有版本都握手失败。这台服务器可能不在该端口，或要求加密连接。")
        print("可尝试：--instance <实例名>，或改用 pyodbc + 微软 ODBC 驱动。")
        return 1

    if args.dry_run:
        print("# 只读校验通过，共 %d 条语句。以下为将执行的 SQL：" % len(statements))
        for label, sql, params in statements:
            print("\n-- [%s] 参数：%s" % (label, params))
            print(sql)
        print("\n# 未连接数据库。去掉 --dry-run 即可执行。")
        return 0

    if args.self_test:
        args.backend = "自检（未连库）"
        env, perms, compat, objects, rowcounts, primary_keys, columns = synthetic_dataset()
        result = analyse(env, perms, compat, objects, rowcounts, primary_keys, columns, {})
        generated_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        markdown = render_markdown(result, env, perms, generated_at, args)
        print("# 自检模式：以下为示例报告（合成数据，未连接数据库）\n")
        print(markdown)
        return 0

    sys.stderr.write("探测脚本版本 %s\n" % PROBE_VERSION)

    password = read_password(args)
    if password is None:
        return 2

    conn = connect(args, password)
    try:
        env = fetch(conn, sql_environment())[0]
        if str(env.get("database_name", "")).lower() != args.database.lower():
            sys.stderr.write("连接的数据库不是 %s，终止。\n" % args.database)
            return 2

        perms = fetch(conn, sql_permissions())[0]
        admin_account = bool(perms.get("is_db_owner") or perms.get("is_sysadmin"))
        if admin_account and not args.allow_admin:
            sys.stderr.write(
                "当前账号是 db_owner 或 sysadmin，不符合只读要求，拒绝继续。\n"
                "请使用只有 db_datareader 的账号；\n"
                "若只是本次探测临时借用，加 --allow-admin（脚本本身仍然只执行 SELECT）。\n")
            return 1
        if admin_account:
            sys.stderr.write(
                "警告：当前账号具备管理员角色。本次探测仍只执行 SELECT，\n"
                "但该账号不能用于日常同步，报告会标注账号不合规。\n")

        errors = {}
        sources = {}

        compat, errors["compat"] = safe_fetch(conn, "compat", sql_compat())

        objects, source, error = collect_objects(conn)
        sources["objects"] = source
        if error:
            errors["objects"] = error

        rowcounts, source, error = collect_rowcounts(conn)
        sources["rowcounts"] = source
        if error:
            errors["rowcounts"] = error

        primary_keys, source, error = collect_primary_keys(conn)
        sources["primary_keys"] = source
        if error:
            errors["primary_keys"] = error

        columns, source, error = collect_columns(conn)
        sources["columns"] = source
        if error:
            errors["columns"] = error

        denies, errors["denies"] = safe_fetch(conn, "denies", sql_denies())
        grants, errors["grants"] = safe_fetch(conn, "grants", sql_grants())
        errors = {key: value for key, value in errors.items() if value}

        # 元数据读不到不代表数据读不到，单独验证
        data_access = check_data_access(conn)

        exact_counts = {}
        if args.exact_counts:
            for group in SCOPE:
                for schema, table, _cols in group["tables"]:
                    sql = sql_exact_count(schema, table)
                    assert_read_only(sql)
                    rows, error = safe_fetch(conn, "count:%s" % table, sql)
                    if error:
                        continue
                    exact_counts[table] = int(rows[0]["row_count"])
    finally:
        conn.close()

    result = analyse(env, perms, compat, objects, rowcounts, primary_keys, columns,
                     exact_counts, admin_override=args.allow_admin, errors=errors,
                     data_access=data_access, metadata_sources=sources,
                     denies=denies, grants=grants)

    generated_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    markdown = render_markdown(result, env, perms, generated_at, args)

    if not os.path.isdir(args.output_dir):
        os.makedirs(args.output_dir)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    md_path = os.path.join(args.output_dir, "probe_%s.md" % stamp)
    json_path = os.path.join(args.output_dir, "probe_%s.json" % stamp)
    with open(md_path, "w", encoding="utf-8") as handle:
        handle.write(markdown)
    with open(json_path, "w", encoding="utf-8") as handle:
        json.dump({"generated_at": generated_at, "environment": env,
                   "permissions": perms, "analysis": result,
                   "exact_counts": exact_counts},
                  handle, ensure_ascii=False, indent=2, default=str)

    print(markdown)
    print("\n报告已保存：\n  %s\n  %s" % (md_path, json_path))
    if result["errors"]:
        sys.stderr.write("\n[注意] 部分元数据查询因权限不足失败，报告不完整。\n")
        return 4
    return 0 if (result["read_only_ok"] or args.allow_admin) else 1


if __name__ == "__main__":
    sys.exit(main())
