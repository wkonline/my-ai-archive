"""Simulation tests only. No database connection is made."""
import unittest
from unittest import mock

import db_connector
from main import load_plan
from metadata_reader import resolve_object
from sample_collector import collect
from relationship_validator import validate
from error_reporting import exception_details


class FakeDatabase:
    def __init__(self):
        self.catalog = {}
        self.rows = {}
        self.fail_metadata = set()
        self.fail_samples = set()
        self.redactions = []

    def add(self, schema, name, columns, rows, kind="U"):
        oid = len(self.catalog) + 1
        self.catalog[(schema, name)] = (oid, columns, kind)
        self.rows[oid] = rows

    def fetch(self, sql, parameters=()):
        if "FROM sys.objects" in sql:
            name = parameters[0]
            if name in self.fail_metadata:
                raise ValueError("simulated metadata error")
            return [{"schema_name": schema, "object_name": n, "object_id": v[0],
                     "object_type": v[2]} for (schema, n), v in self.catalog.items()
                    if n == name]
        if "FROM sys.columns" in sql:
            oid = parameters[0]
            columns = next(v[1] for v in self.catalog.values() if v[0] == oid)
            return [{"column_name": c, "data_type": "int"} for c in columns]
        for (schema, name), v in self.catalog.items():
            if "FROM [" + schema + "].[" + name + "]" in sql:
                if name in self.fail_samples:
                    raise ValueError("simulated sample error")
                return self.rows[v[0]]
        raise RuntimeError("Unexpected simulated query")


class Tests(unittest.TestCase):
    def test_plan_preserved(self):
        plan, tasks = load_plan()
        self.assertEqual(len(tasks), 10)
        _, all_tasks = load_plan("all")
        self.assertEqual(len(all_tasks), 51)
        self.assertIn("dbo.POOrder", plan)
        with self.assertRaises(ValueError):
            load_plan(table="dbo.NotInPlan")

    def test_table_and_view(self):
        db = FakeDatabase()
        db.add("dbo", "T", ["ID"], [{"ID": 1}])
        db.add("dbo", "V", ["ID"], [{"ID": 2}], kind="V")
        self.assertEqual(resolve_object(db, "dbo", "T").state, "已识别")
        self.assertEqual(resolve_object(db, "dbo", "V").kind, "V")

    def test_non_dbo_schema(self):
        db = FakeDatabase()
        db.add("erp", "T", ["ID"], [{"ID": 1}])
        self.assertEqual(resolve_object(db, "erp", "T").schema, "erp")
        r = resolve_object(db, "dbo", "T")
        self.assertEqual(r.state, "Schema 不匹配")
        self.assertEqual(r.candidates, ("erp.T",))
        objects, _ = collect(db, {"erp.T": ["ID"]}, 20)
        self.assertEqual(objects["erp.T"], [{"ID": 1}])

    def test_absent_is_unconfirmed(self):
        self.assertEqual(resolve_object(FakeDatabase(), "dbo", "Missing").state, "未能确认对象")

    def test_metadata_failure_and_continue(self):
        db = FakeDatabase()
        db.fail_metadata.add("A")
        db.add("dbo", "B", ["ID"], [{"ID": 2}])
        objects, outcomes = collect(db, {"dbo.A": ["ID"], "dbo.B": ["ID"]}, 20)
        self.assertEqual(outcomes["dbo.A"]["status"], "元数据查询失败")
        self.assertIn("ValueError: simulated metadata error", outcomes["dbo.A"]["reason"])
        self.assertEqual(objects["dbo.B"], [{"ID": 2}])

    def test_sample_valueerror_and_continue(self):
        db = FakeDatabase()
        db.add("dbo", "A", ["ID"], [])
        db.add("dbo", "B", ["ID"], [{"ID": 2}])
        db.fail_samples.add("A")
        objects, outcomes = collect(db, {"dbo.A": ["ID"], "dbo.B": ["ID"]}, 20)
        self.assertEqual(outcomes["dbo.A"]["status"], "查询失败")
        self.assertIn("ValueError: simulated sample error", outcomes["dbo.A"]["reason"])
        self.assertIn("sample_collector.py", outcomes["dbo.A"]["reason"])
        self.assertIn("dbo.B", objects)

    def test_missing_fields_and_empty(self):
        db = FakeDatabase()
        db.add("dbo", "A", ["ID"], [{"ID": 1}])
        db.add("dbo", "B", ["ID"], [])
        objects, outcomes = collect(db, {"dbo.A": ["ID", "Missing"], "dbo.B": ["ID"]}, 20)
        self.assertEqual(outcomes["dbo.A"]["missing_fields"], ["Missing"])
        self.assertEqual(outcomes["dbo.B"]["status"], "对象存在但无数据")
        self.assertEqual(objects["dbo.A"], [{"ID": 1}])

    def test_bad_object_name_is_isolated(self):
        db = FakeDatabase()
        db.add("dbo", "B", ["ID"], [{"ID": 2}])
        objects, outcomes = collect(db, {"bad": ["ID"], "dbo.B": ["ID"]}, 20)
        self.assertEqual(outcomes["bad"]["status"], "查询失败")
        self.assertIn("ValueError", outcomes["bad"]["reason"])
        self.assertIn("dbo.B", objects)

    def test_exception_redaction(self):
        try:
            raise ValueError("sample secret-value")
        except ValueError as exc:
            details = exception_details(exc, ["secret-value"])
        self.assertNotIn("secret-value", details)
        self.assertIn("[REDACTED]", details)
        self.assertIn("Traceback", details)

    def test_matching(self):
        task = {"任务编号": "R", "业务关系假设": "test", "来源对象": "dbo.A",
                "目标对象假设": "dbo.B", "来源字段": "id", "目标字段假设": "id"}
        objs = {"dbo.A": [{"id": 1}, {"id": 2}, {"id": None}],
                "dbo.B": [{"id": 1}, {"id": 1}]}
        outcomes = {n: {"missing_fields": []} for n in objs}
        r = validate([task], objs, outcomes)[0]
        self.assertEqual((r["命中数"], r["未命中数"], r["不可比较数"], r["多匹配数"]), (1, 1, 1, 1))

    def test_disconnect_on_status_failure(self):
        conn = mock.Mock()
        fake_odbc = mock.Mock()
        fake_odbc.connect.return_value = conn
        db = db_connector.Database("fake", "reader")
        with mock.patch.dict("sys.modules", {"pyodbc": fake_odbc}), \
             mock.patch("db_connector.getpass.getpass", return_value="synthetic"), \
             mock.patch.object(db, "fetch", side_effect=RuntimeError("simulated")):
            with self.assertRaises(RuntimeError):
                db.connect()
        conn.close.assert_called_once()
        self.assertIsNone(db.connection)


if __name__ == "__main__":
    unittest.main()
