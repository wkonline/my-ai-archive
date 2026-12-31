# -*- coding: utf-8 -*-
"""探测脚本的单元测试。不连接数据库，不需要 pyodbc。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from tools import probe_kingdee as probe  # noqa: E402

REPORT_COLUMNS_CSV = os.path.join(
    ROOT, "..", "03_Data_Mapping", "all_columns.csv")

PERMS_OK = {
    "is_db_owner": 0, "is_sysadmin": 0, "is_datareader": 1, "is_datawriter": 0,
    "can_select": 1, "can_insert": 0, "can_update": 0, "can_delete": 0,
    "can_alter": 0, "can_create_table": 0,
}


def full_dataset():
    """探测脚本自带的自检数据集，结构与本机报告一致。"""
    return probe.synthetic_dataset()


class ReadOnlyGuardTest(unittest.TestCase):

    def test_all_statements_are_read_only(self):
        for label, sql, _params in probe.collect_statements():
            self.assertTrue(probe.assert_read_only(sql), label)

    def test_rejects_update(self):
        with self.assertRaises(probe.ReadOnlyViolation):
            probe.assert_read_only("UPDATE dbo.t_Stock SET FName = 'x'")

    def test_rejects_delete(self):
        with self.assertRaises(probe.ReadOnlyViolation):
            probe.assert_read_only("DELETE FROM dbo.t_Stock")

    def test_rejects_merge(self):
        with self.assertRaises(probe.ReadOnlyViolation):
            probe.assert_read_only("MERGE dbo.t_Stock AS t USING x AS s ON 1=1")

    def test_rejects_stacked_statement(self):
        with self.assertRaises(probe.ReadOnlyViolation):
            probe.assert_read_only("SELECT 1; DROP TABLE dbo.t_Stock")

    def test_rejects_cte_hiding_delete(self):
        with self.assertRaises(probe.ReadOnlyViolation):
            probe.assert_read_only("WITH x AS (SELECT 1 AS a) DELETE FROM dbo.t_Stock")

    def test_allows_permission_literals(self):
        # 回归：'INSERT' / 'CREATE TABLE' 出现在字面量里不是写操作
        self.assertTrue(probe.assert_read_only(probe.sql_permissions()))

    def test_allows_cte_select(self):
        self.assertTrue(probe.assert_read_only(
            "WITH c AS (SELECT FItemID FROM dbo.t_Stock) SELECT * FROM c"))

    def test_exact_count_is_select(self):
        self.assertTrue(probe.assert_read_only(probe.sql_exact_count("dbo", "t_Stock")))


class VersionTest(unittest.TestCase):

    def test_parse_version(self):
        self.assertEqual(probe.parse_version("10.50.6000.34"), (10, 50))
        self.assertEqual(probe.parse_version("15.0.2000.5"), (15, 0))
        self.assertEqual(probe.parse_version(None), (0, 0))
        self.assertEqual(probe.parse_version("garbage"), (0, 0))

    def test_sql_2008_needs_row_number(self):
        self.assertFalse(probe.supports_offset_fetch("10.50.6000.34", 100))

    def test_sql_2012_supports_offset_fetch(self):
        self.assertTrue(probe.supports_offset_fetch("11.0.2100.60", 110))

    def test_high_version_but_old_compat_level(self):
        # 兼容级别 100 时 OFFSET/FETCH 不可用
        self.assertFalse(probe.supports_offset_fetch("15.0.2000.5", 100))


class DriverDefaultTest(unittest.TestCase):

    def test_windows_keeps_legacy_driver(self):
        self.assertEqual(probe.default_driver("win32"), "SQL Server Native Client 10.0")

    def test_macos_uses_odbc_driver_17(self):
        self.assertEqual(probe.default_driver("darwin"), "ODBC Driver 17 for SQL Server")

    def test_hint_mentions_brew_on_macos(self):
        self.assertIn("brew", probe.driver_hint("darwin"))

    def test_prefers_newest_installed_driver(self):
        installed = ["SQL Server Native Client 10.0", "ODBC Driver 18 for SQL Server"]
        self.assertEqual(probe.resolve_driver(available=installed),
                         "ODBC Driver 18 for SQL Server")

    def test_falls_back_to_any_sql_server_driver(self):
        self.assertEqual(probe.resolve_driver(available=["SQL Server", "MySQL"]),
                         "SQL Server")

    def test_explicit_driver_wins(self):
        self.assertEqual(probe.resolve_driver("FreeTDS", available=["ODBC Driver 17 for SQL Server"]),
                         "FreeTDS")

    def test_legacy_sql_server_driver_is_used_when_only_option(self):
        # 这台 Windows 上只有系统自带的旧驱动，必须能被选中
        self.assertEqual(probe.resolve_driver(available=["SQL Server"]), "SQL Server")

    def test_odbc_driver_wins_over_legacy_sql_server(self):
        installed = ["SQL Server", "ODBC Driver 17 for SQL Server"]
        self.assertEqual(probe.resolve_driver(available=installed),
                         "ODBC Driver 17 for SQL Server")

    def test_unknown_drivers_fall_back_to_platform_default(self):
        self.assertEqual(probe.resolve_driver(available=["MySQL"], platform="darwin"),
                         "ODBC Driver 17 for SQL Server")


class BackendTest(unittest.TestCase):

    def test_explicit_backend_honoured(self):
        available = {"pyodbc": True, "pymssql": True}
        self.assertEqual(probe.choose_backend("pymssql", available), "pymssql")

    def test_missing_backend_raises(self):
        with self.assertRaises(RuntimeError):
            probe.choose_backend("pymssql", {"pyodbc": True, "pymssql": False})

    def test_auto_falls_back_to_pymssql_without_odbc_driver(self):
        # pyodbc 装了但系统没有 ODBC 驱动（macOS 装不上 msodbcsql 的情形）
        available = {"pyodbc": True, "pymssql": True}
        self.assertEqual(
            probe.choose_backend("auto", available, driver_lister=lambda: []),
            "pymssql")

    def test_auto_prefers_pyodbc_when_driver_present(self):
        available = {"pyodbc": True, "pymssql": True}
        self.assertEqual(
            probe.choose_backend("auto", available,
                                 driver_lister=lambda: ["ODBC Driver 17 for SQL Server"]),
            "pyodbc")

    def test_auto_with_nothing_available_raises_with_hint(self):
        with self.assertRaises(RuntimeError) as ctx:
            probe.choose_backend("auto", {"pyodbc": False, "pymssql": False})
        self.assertIn("pymssql", str(ctx.exception))

    def test_pymssql_kwargs_defaults(self):
        args = probe.parse_args(["--user", "ro"])
        kwargs = probe.pymssql_kwargs(args, "pw")
        self.assertEqual(kwargs["server"], "192.168.1.201")
        self.assertEqual(kwargs["port"], 1433)
        self.assertEqual(kwargs["charset"], "UTF-8")
        self.assertNotIn("tds_version", kwargs)

    def test_pymssql_kwargs_with_tds_version(self):
        args = probe.parse_args(["--tds-version", "7.1"])
        kwargs = probe.pymssql_kwargs(args, "pw")
        self.assertEqual(kwargs["tds_version"], "7.1")

    def test_pymssql_kwargs_with_named_instance(self):
        args = probe.parse_args(["--instance", "K3"])
        kwargs = probe.pymssql_kwargs(args, "pw")
        self.assertEqual(kwargs["server"], "192.168.1.201\\K3")

    def test_pymssql_kwargs_custom_port(self):
        args = probe.parse_args(["--port", "14330"])
        self.assertEqual(probe.pymssql_kwargs(args, "pw")["port"], 14330)

    def test_placeholders_adapted_for_pymssql(self):
        sql = "SELECT 1 WHERE a = ? AND b = ?"
        self.assertEqual(probe.adapt_placeholders(sql, "pymssql"),
                         "SELECT 1 WHERE a = %s AND b = %s")
        self.assertEqual(probe.adapt_placeholders(sql, "pyodbc"), sql)


class ConnectionStringTest(unittest.TestCase):

    def test_new_driver_disables_encryption_for_old_servers(self):
        # 微软新驱动默认加密，对着 SQL Server 2008 自签证书会连不上
        conn, _timeout = probe.build_connection_string(
            "192.168.1.201", "AIS1", "ro", "pw", "ODBC Driver 18 for SQL Server", 15)
        self.assertIn("Encrypt=no", conn)
        self.assertIn("TrustServerCertificate=yes", conn)

    def test_legacy_sql_server_driver_gets_no_extra_keywords(self):
        # Windows 自带的旧版 "SQL Server" 驱动不认 TrustServerCertificate
        conn, _timeout = probe.build_connection_string(
            "192.168.1.201", "AIS1", "ro", "pw", "SQL Server", 15)
        self.assertNotIn("Encrypt=", conn)
        self.assertNotIn("TrustServerCertificate", conn)
        self.assertNotIn("TDS_Version", conn)

    def test_legacy_native_client_gets_no_extra_keywords(self):
        conn, _timeout = probe.build_connection_string(
            "192.168.1.201", "AIS1", "ro", "pw", "SQL Server Native Client 10.0", 15)
        self.assertNotIn("Encrypt=", conn)
        self.assertNotIn("TrustServerCertificate", conn)

    def test_connection_string_carries_port(self):
        conn, _timeout = probe.build_connection_string(
            "192.168.1.201", "AIS1", "ro", "pw", "ODBC Driver 18 for SQL Server", 15)
        self.assertIn("SERVER={192.168.1.201,1433}", conn)

    def test_freetds_gets_tds_version_and_port(self):
        conn, _timeout = probe.build_connection_string(
            "192.168.1.201", "AIS1", "ro", "pw", "FreeTDS", 15)
        self.assertIn("TDS_Version=7.2", conn)
        self.assertIn("PORT=1433", conn)
        self.assertNotIn("Encrypt=", conn)

    def test_password_is_braced(self):
        conn, _timeout = probe.build_connection_string(
            "h", "d", "u", "p;w}d", "ODBC Driver 18 for SQL Server", 15)
        self.assertIn("PWD={p;w}}d}", conn)


class AnalyseTest(unittest.TestCase):

    def test_clean_dataset_passes(self):
        env, perms, compat, objects, rowcounts, pks, columns = full_dataset()
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        self.assertTrue(result["read_only_ok"])
        self.assertEqual(result["missing_objects"], [])
        self.assertEqual(result["missing_columns"], [])
        self.assertEqual(result["rowcount_drift"], [])
        self.assertFalse(result["supports_offset_fetch"])

    def test_detects_missing_column(self):
        env, perms, compat, objects, rowcounts, pks, columns = full_dataset()
        columns = [row for row in columns
                   if not (row["object_name"] == "t_ICItemCore"
                           and row["column_name"] == "FModel")]
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        missing = {(row["table"], row["column"]) for row in result["missing_columns"]}
        self.assertIn(("t_ICItemCore", "FModel"), missing)

    def test_detects_missing_object(self):
        env, perms, compat, objects, rowcounts, pks, columns = full_dataset()
        objects = [row for row in objects if row["object_name"] != "SEOrder"]
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        self.assertIn("SEOrder", result["missing_objects"])

    def test_watermark_type_reported(self):
        env, perms, compat, objects, rowcounts, pks, columns = full_dataset()
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        marks = {row["entity"]: row for row in result["watermarks"]}
        self.assertEqual(marks["product"]["type_name"], "timestamp")
        self.assertEqual(marks["sales_order"]["column"], "FOperDate")

    def test_inventory_balance_has_no_watermark(self):
        env, perms, compat, objects, rowcounts, pks, columns = full_dataset()
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        entities = {row["entity"] for row in result["watermarks"]}
        self.assertNotIn("inventory_balance", entities)

    def test_primary_key_of_line_table_has_three_columns(self):
        env, perms, compat, objects, rowcounts, pks, columns = full_dataset()
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        entry = {row["entity"]: row for row in result["primary_keys"]}["sales_order_line"]
        self.assertEqual(entry["primary_key"], ["FBrNO", "FInterID", "FEntryID"])

    def test_detects_rowcount_drift(self):
        env, perms, compat, objects, rowcounts, pks, columns = full_dataset()
        rowcounts = [{"object_name": "t_Organization", "row_count": 210}]
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        drift = {row["table"]: row for row in result["rowcount_drift"]}
        self.assertEqual(drift["t_Organization"]["delta"], 3)

    def test_write_permission_flagged(self):
        env, _perms, compat, objects, rowcounts, pks, columns = full_dataset()
        perms = dict(PERMS_OK, can_update=1)
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        self.assertFalse(result["read_only_ok"])

    def test_db_owner_flagged(self):
        env, _perms, compat, objects, rowcounts, pks, columns = full_dataset()
        perms = dict(PERMS_OK, is_db_owner=1)
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        self.assertFalse(result["read_only_ok"])

    def test_exact_counts_override_partition_estimate(self):
        env, perms, compat, objects, _rowcounts, pks, columns = full_dataset()
        rowcounts = [{"object_name": "t_Stock", "row_count": 6}]
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns,
                               {"t_Stock": 7})
        self.assertEqual(result["rowcount_drift"], [])


class PermissionDegradedTest(unittest.TestCase):
    """账号没有元数据权限时，报告要说明"读不到"，而不是谎报"缺失"。"""

    def setUp(self):
        (self.env, self.perms, self.compat, self.objects, self.rowcounts,
         self.primary_keys, self.columns) = full_dataset()
        self.args = probe.parse_args([])

    def degraded(self, **errors):
        return probe.analyse(self.env, self.perms, self.compat, [], self.rowcounts,
                             [], [], {}, errors=errors)

    def test_unreadable_objects_are_not_reported_as_missing(self):
        result = self.degraded(objects="denied", columns="denied")
        self.assertFalse(result["objects_available"])
        self.assertFalse(result["columns_available"])
        self.assertEqual(result["missing_objects"], [])
        self.assertEqual(result["missing_columns"], [])

    def test_unreadable_primary_keys_produce_no_rows(self):
        result = self.degraded(primary_keys="denied")
        self.assertFalse(result["primary_keys_available"])
        self.assertEqual(result["primary_keys"], [])

    def test_rowcounts_still_used_when_only_objects_failed(self):
        result = self.degraded(objects="denied")
        self.assertTrue(result["rowcounts_available"])
        self.assertEqual(result["rowcount_drift"], [])

    def test_report_states_unknown_and_lists_grants(self):
        result = self.degraded(objects="denied", columns="denied", primary_keys="denied")
        markdown = probe.render_markdown(result, self.env, self.perms,
                                         "2026-12-31 02:00:00", self.args)
        self.assertIn("## 七、权限不足的查询", markdown)
        self.assertIn("GRANT VIEW DEFINITION", markdown)
        self.assertIn("ALTER ROLE db_datareader ADD MEMBER cono_erp_ro", markdown)
        self.assertIn("无法判断", markdown)
        self.assertNotIn("全部存在", markdown)

    def test_clean_run_has_no_permission_section(self):
        result = probe.analyse(self.env, self.perms, self.compat, self.objects,
                               self.rowcounts, self.primary_keys, self.columns, {})
        markdown = probe.render_markdown(result, self.env, self.perms,
                                         "2026-12-31 02:00:00", self.args)
        self.assertNotIn("权限不足的查询", markdown)


class RenderTest(unittest.TestCase):

    class Args(object):
        server = "192.168.1.201"
        database = "AIS20240315112719"

    def test_markdown_sections_and_cell_sanitising(self):
        env, perms, compat, objects, rowcounts, pks, columns = full_dataset()
        env["version"] = "Microsoft SQL Server 2008 R2\r\n(C) Microsoft"
        result = probe.analyse(env, perms, compat, objects, rowcounts, pks, columns, {})
        markdown = probe.render_markdown(result, env, perms, "2026-12-31 02:00:00",
                                        self.Args())
        for heading in ("## 一、结论", "## 二、环境", "## 三、账号权限",
                        "## 四、对象与字段", "## 五、主键与水位列",
                        "## 六、行数漂移", "## 八、下一步"):
            self.assertIn(heading, markdown)
        # 版本号里的换行不能打断表格
        self.assertNotIn("2008 R2\r\n", markdown)
        self.assertIn("B3/T8 `t_ICItem` 类型", markdown)


@unittest.skipUnless(os.path.exists(REPORT_COLUMNS_CSV),
                     "缺少 03_Data_Mapping/all_columns.csv")
class ScopeMatchesReportTest(unittest.TestCase):
    """探测脚本里的必需字段必须真实存在于 2026-12-30 报告，防止字段名写错。"""

    @classmethod
    def setUpClass(cls):
        import csv
        cls.available = {}
        with open(REPORT_COLUMNS_CSV, encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                table = row["对象"].split(".")[-1]
                cls.available.setdefault(table, set()).add(row["字段"])

    def test_required_columns_exist(self):
        problems = []
        for group in probe.SCOPE:
            for _schema, table, required in group["tables"]:
                known = self.available.get(table, set())
                for column in required:
                    if column not in known:
                        problems.append("%s.%s" % (table, column))
        self.assertEqual(problems, [], "以下字段在报告中不存在：%s" % problems)

    def test_rowcount_baseline_matches_report(self):
        import csv
        report = os.path.join(ROOT, "..", "01_Kingdee_Reports",
                              "CONO_Kingdee_Tables_20261230_141004.csv")
        if not os.path.exists(report):
            self.skipTest("缺少表清单报告")
        counts = {}
        with open(report, encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                counts[row["table"]] = int(row["exact_rows"] or 0)
        mismatched = {table: (expected, counts.get(table))
                      for table, expected in probe.REPORT_ROWCOUNTS.items()
                      if counts.get(table) != expected}
        self.assertEqual(mismatched, {})


if __name__ == "__main__":
    unittest.main()
