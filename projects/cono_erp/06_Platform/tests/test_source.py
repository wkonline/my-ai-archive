# -*- coding: utf-8 -*-
"""连接器分页测试：不连数据库，用假连接验证分页机制。"""
import os
import sys
import unittest
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from connector import query, source  # noqa: E402


class FakeSource(source.SourceDatabase):
    """只实现 fetch，按单键键集规则返回分页结果。"""

    def __init__(self, rows, page_size):
        self.rows = rows
        self.settings = SimpleNamespace(page_size=page_size)
        self.calls = []

    def fetch(self, sql, params=()):
        self.calls.append((sql, tuple(params)))
        if params:
            remaining = [r for r in self.rows if r["FItemID"] > params[0]]
        else:
            remaining = list(self.rows)
        return remaining[:self.settings.page_size]


class PaginateTest(unittest.TestCase):

    def rows(self, count):
        return [{"FItemID": i, "FNumber": "P%03d" % i} for i in range(1, count + 1)]

    def test_pages_through_all_rows(self):
        fake = FakeSource(self.rows(5), page_size=2)
        pages = list(fake.paginate("dbo", "t_ICItemCore", ["FItemID", "FNumber"],
                                   ["FItemID"]))
        self.assertEqual([len(p) for p in pages], [2, 2, 1])
        collected = [r["FItemID"] for page in pages for r in page]
        self.assertEqual(collected, [1, 2, 3, 4, 5])

    def test_first_page_has_no_where(self):
        fake = FakeSource(self.rows(1), page_size=10)
        list(fake.paginate("dbo", "t_ICItemCore", ["FItemID"], ["FItemID"]))
        self.assertNotIn("WHERE", fake.calls[0][0])
        self.assertEqual(fake.calls[0][1], ())

    def test_second_page_passes_last_key(self):
        fake = FakeSource(self.rows(4), page_size=2)
        list(fake.paginate("dbo", "t_ICItemCore", ["FItemID"], ["FItemID"]))
        self.assertIn("WHERE ([FItemID] > ?)", fake.calls[1][0])
        self.assertEqual(fake.calls[1][1], (2,))

    def test_never_uses_row_number(self):
        fake = FakeSource(self.rows(4), page_size=2)
        list(fake.paginate("dbo", "t_ICItemCore", ["FItemID"], ["FItemID"]))
        for sql, _params in fake.calls:
            self.assertNotIn("ROW_NUMBER", sql)
            self.assertNotIn("OFFSET", sql.upper())

    def test_exact_multiple_of_page_size_terminates(self):
        fake = FakeSource(self.rows(4), page_size=2)
        pages = list(fake.paginate("dbo", "t_ICItemCore", ["FItemID"], ["FItemID"]))
        # 满页后必须再查一次确认没有下一页，空页不产出
        self.assertEqual([len(p) for p in pages], [2, 2])
        self.assertEqual(len(fake.calls), 3)
        self.assertEqual(fake.calls[-1][1], (4,))

    def test_empty_table_yields_nothing(self):
        fake = FakeSource([], page_size=10)
        self.assertEqual(list(fake.paginate("dbo", "t_ICItemCore", ["FItemID"],
                                            ["FItemID"])), [])

    def test_rejects_table_outside_whitelist(self):
        fake = FakeSource(self.rows(1), page_size=10)
        with self.assertRaises(query.QueryError):
            list(fake.paginate("dbo", "t_User", ["FItemID"], ["FItemID"]))

    def test_composite_key_passes_all_last_values(self):
        rows = [{"FBrNO": "00", "FInterID": 1, "FEntryID": 1},
                {"FBrNO": "00", "FInterID": 1, "FEntryID": 2},
                {"FBrNO": "00", "FInterID": 2, "FEntryID": 1}]
        fake = FakeSource(rows, page_size=2)
        fake.rows = rows
        calls = []

        def fetch(sql, params=()):
            calls.append((sql, tuple(params)))
            return rows[:2] if not params else rows[2:]

        fake.fetch = fetch
        pages = list(fake.paginate("dbo", "SEOrderEntry",
                                   ["FBrNO", "FInterID", "FEntryID"],
                                   ["FBrNO", "FInterID", "FEntryID"]))
        self.assertEqual(len(pages), 2)
        self.assertEqual(calls[1][1], ("00", "00", 1, "00", 1, 2))


if __name__ == "__main__":
    unittest.main()
