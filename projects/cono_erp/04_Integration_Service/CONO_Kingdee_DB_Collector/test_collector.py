"""Offline tests. No SQL Server connection is made."""
import unittest
from unittest import mock
import db_connector
from main import load_plan
from sample_collector import collect, json_value
from relationship_validator import validate


class FakeDatabase:
    def __init__(self, columns=None, rows=None, fail=False):
        self.columns = columns or []
        self.rows = rows or []
        self.fail = fail
        self.calls = []

    def fetch(self, sql, parameters=()):
        self.calls.append((sql, parameters))
        if "INFORMATION_SCHEMA.COLUMNS" in sql:
            return [{"COLUMN_NAME": c, "DATA_TYPE": "int"} for c in self.columns]
        if self.fail:
            raise RuntimeError("simulated query failure")
        return self.rows


class Tests(unittest.TestCase):
    def test_plan(self):
        plan, tasks = load_plan()
        self.assertEqual(len(tasks), 10)
        self.assertIn("dbo.POOrder", plan)
        with self.assertRaises(ValueError):
            load_plan(table="dbo.NotInPlan")

    def test_collect(self):
        db = FakeDatabase(["FItemID"], [{"FItemID": 7}])
        objects, status = collect(db, {"dbo.Test": ["FItemID", "Missing"]}, 20)
        self.assertEqual(objects["dbo.Test"][0]["FItemID"], 7)
        self.assertEqual(status["dbo.Test"]["missing_fields"], ["Missing"])
        self.assertEqual(status["dbo.Test"]["status"], "字段不存在")
        self.assertEqual(db.calls[-1][1], (20,))

    def test_empty_missing_failure(self):
        _, r = collect(FakeDatabase(), {"dbo.Test": ["FItemID"]}, 20)
        self.assertEqual(r["dbo.Test"]["status"], "对象不存在或不可见")
        _, r = collect(FakeDatabase(["FItemID"]), {"dbo.Test": ["FItemID"]}, 20)
        self.assertEqual(r["dbo.Test"]["status"], "对象存在但无数据")
        _, r = collect(FakeDatabase(["FItemID"], fail=True), {"dbo.Test": ["FItemID"]}, 20)
        self.assertEqual(r["dbo.Test"]["status"], "查询失败")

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
