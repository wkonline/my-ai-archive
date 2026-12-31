# -*- coding: utf-8 -*-
"""查询构造与只读校验测试。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from connector import query  # noqa: E402


class PageQueryTest(unittest.TestCase):

    def build(self, **kwargs):
        params = dict(schema="dbo", table="ICInvBal",
                      columns=["FYear", "FPeriod", "FStockID"],
                      order_by=["FYear", "FPeriod", "FStockID"])
        params.update(kwargs)
        return query.build_page_query(**params)

    def test_uses_row_number_not_offset_fetch(self):
        sql, _ = self.build()
        self.assertIn("ROW_NUMBER() OVER", sql)
        self.assertNotIn("OFFSET", sql.upper())
        self.assertNotIn("FETCH", sql.upper())

    def test_orders_by_all_key_columns(self):
        sql, _ = self.build()
        self.assertIn("ORDER BY [FYear], [FPeriod], [FStockID]", sql)

    def test_no_lock_hint(self):
        sql, _ = self.build()
        self.assertIn("WITH (NOLOCK)", sql)

    def test_passes_through_params(self):
        sql, params = self.build(where="[FYear] = ?", params=(2026,))
        self.assertEqual(params, (2026,))
        self.assertIn("WHERE [FYear] = ?", sql)

    def test_rejects_injection_in_table(self):
        with self.assertRaises(query.QueryError):
            self.build(table="ICInvBal] ; DROP TABLE x --")

    def test_rejects_injection_in_column(self):
        with self.assertRaises(query.QueryError):
            self.build(columns=["FYear", "FPeriod] FROM x --"])

    def test_rejects_empty_columns(self):
        with self.assertRaises(query.QueryError):
            self.build(columns=[])

    def test_rejects_empty_order_by(self):
        with self.assertRaises(query.QueryError):
            self.build(order_by=[])

    def test_rejects_order_by_outside_columns(self):
        with self.assertRaises(query.QueryError):
            self.build(order_by=["FItemID"])


class WatermarkQueryTest(unittest.TestCase):

    def test_uses_binary_comparison(self):
        sql = query.build_watermark_query(
            "dbo", "SEOrder", ["FInterID", "FBillNo"], "FOperDate", ["FOperDate", "FInterID"])
        self.assertIn("CONVERT(binary(8), ?) < [FOperDate]", sql)
        self.assertIn("ORDER BY [FOperDate], [FInterID]", sql)
        self.assertTrue(query.assert_read_only(sql))

    def test_rejects_bad_watermark_column(self):
        with self.assertRaises(query.QueryError):
            query.build_watermark_query("dbo", "SEOrder", ["FInterID"],
                                        "FOperDate; DROP", ["FInterID"])


class ReadOnlyTest(unittest.TestCase):

    def test_accepts_select(self):
        self.assertTrue(query.assert_read_only("SELECT 1 AS a"))

    def test_accepts_cte(self):
        self.assertTrue(query.assert_read_only("WITH c AS (SELECT 1 AS a) SELECT * FROM c"))

    def test_rejects_write(self):
        for sql in ("UPDATE dbo.t_Stock SET FName='x'",
                    "DELETE FROM dbo.t_Stock",
                    "INSERT INTO dbo.t_Stock VALUES (1)",
                    "MERGE dbo.t_Stock AS t USING x AS s ON 1=1",
                    "SELECT 1; DROP TABLE dbo.t_Stock",
                    "WITH c AS (SELECT 1 AS a) DELETE FROM dbo.t_Stock"):
            with self.assertRaises(query.ReadOnlyViolation, msg=sql):
                query.assert_read_only(sql)

    def test_ignores_keywords_inside_literals(self):
        sql = "SELECT HAS_PERMS_BY_NAME(DB_NAME(), 'DATABASE', 'CREATE TABLE') AS can_create"
        self.assertTrue(query.assert_read_only(sql))


if __name__ == "__main__":
    unittest.main()
