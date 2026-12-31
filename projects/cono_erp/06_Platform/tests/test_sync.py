# -*- coding: utf-8 -*-
"""同步核心测试：全量、增量、重比对、幂等、重试。

源库用内存假实现，平台库用临时 SQLite 文件——不依赖任何外部服务。
"""
import datetime
import decimal
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from connector.objects import Entity, SourceTable  # noqa: E402
from core.store import TargetStore  # noqa: E402
from core.sync import (RetryPolicy, SyncEngine, SyncError, make_source_key,  # noqa: E402
                       normalise, row_hash)

PRODUCT = Entity(
    name="product",
    tables=(
        SourceTable("dbo", "t_ICItemCore",
                    ("FItemID", "FNumber", "FName", "FModifyTime")),
        SourceTable("dbo", "t_ICItemBase", ("FItemID", "FUnitID")),
    ),
    keys=("FItemID",),
    watermark=("t_ICItemCore", "FModifyTime"),
)

INVENTORY = Entity(
    name="inventory_current",
    tables=(SourceTable("dbo", "ICInventory",
                        ("FItemID", "FStockID", "FQty")),),
    keys=("FItemID", "FStockID"),
    watermark=None,
)


class FakeSource:
    """模拟 SourceDatabase 的读取接口。"""

    def __init__(self, tables, page_size=2):
        self.tables = {name: list(rows) for name, rows in tables.items()}
        self.page_size = page_size
        self.calls = []
        self.fail_remaining = 0
        self.fail_tables = None

    def _maybe_fail(self, table):
        if self.fail_remaining and (self.fail_tables is None
                                    or table in self.fail_tables):
            self.fail_remaining -= 1
            raise RuntimeError("模拟连接中断")

    @staticmethod
    def _sorted(rows, keys):
        return sorted(rows, key=lambda row: tuple(row[key] for key in keys))

    def paginate(self, schema, table, columns, keys):
        self.calls.append(("paginate", table))
        self._maybe_fail(table)
        rows = self._sorted(self.tables.get(table, []), keys)
        for start in range(0, len(rows), self.page_size):
            yield rows[start:start + self.page_size]

    def paginate_where(self, schema, table, columns, keys, where=None, params=()):
        self.calls.append(("paginate_where", table, params))
        self._maybe_fail(table)
        since = params[0] if params else None
        rows = [row for row in self.tables.get(table, [])
                if normalise(row["FModifyTime"]) > since]
        rows = self._sorted(rows, keys)
        for start in range(0, len(rows), self.page_size):
            yield rows[start:start + self.page_size]

    def read_by_keys(self, schema, table, columns, key_column, values):
        self.calls.append(("read_by_keys", table, len(list(values))))
        self._maybe_fail(table)
        wanted = set(values)
        for row in self.tables.get(table, []):
            if row[key_column] in wanted:
                yield row

    def fetch(self, sql, params=()):
        table = "t_ICItemCore" if "t_ICItemCore" in sql else None
        rows = self.tables.get(table, [])
        values = [row["FModifyTime"] for row in rows]
        return [{"max_value": max(values) if values else None}]


def product_row(item_id, name="螺母", modify="AAAAAAAAB9E="):
    return {"FItemID": item_id, "FNumber": "P%03d" % item_id, "FName": name,
            "FModifyTime": modify}


class SyncTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.store = TargetStore("sqlite:///" + self.tmp.name)
        self.store.create_schema()
        self.source = FakeSource({
            "t_ICItemCore": [product_row(1), product_row(2), product_row(3)],
            "t_ICItemBase": [{"FItemID": 1, "FUnitID": 10},
                             {"FItemID": 2, "FUnitID": 10},
                             {"FItemID": 3, "FUnitID": 11}],
        })
        self.engine = SyncEngine(self.source, self.store, sleep=lambda _: None)

    def tearDown(self):
        self.store.drop_schema()
        self.store.engine.dispose()
        os.unlink(self.tmp.name)


class FullSyncTest(SyncTestCase):
    def test_inserts_all_rows(self):
        stats = self.engine.sync(PRODUCT, mode="full")
        self.assertEqual(stats["read"], 6)
        self.assertEqual(stats["inserted"], 6)
        self.assertEqual(self.store.count_records("product", "t_ICItemCore"), 3)
        self.assertEqual(self.store.count_records("product", "t_ICItemBase"), 3)

    def test_records_source_key_and_table(self):
        self.engine.sync(PRODUCT, mode="full")
        rows = self.store.fetch_records("product")
        core = [row for row in rows if row["source_table"] == "t_ICItemCore"]
        self.assertEqual({row["source_key"] for row in core}, {"1", "2", "3"})
        self.assertEqual(core[0]["payload"]["FNumber"], "P001")

    def test_second_run_changes_nothing(self):
        self.engine.sync(PRODUCT, mode="full")
        stats = self.engine.sync(PRODUCT, mode="full")
        self.assertEqual(stats["inserted"], 0)
        self.assertEqual(stats["updated"], 0)
        self.assertEqual(stats["unchanged"], 6)
        self.assertEqual(self.store.count_records("product", "t_ICItemCore"), 3)

    def test_changed_row_is_updated_not_duplicated(self):
        self.engine.sync(PRODUCT, mode="full")
        self.source.tables["t_ICItemCore"][0] = product_row(1, name="螺栓")
        stats = self.engine.sync(PRODUCT, mode="full")
        self.assertEqual(stats["updated"], 1)
        self.assertEqual(self.store.count_records("product", "t_ICItemCore"), 3)
        rows = {row["source_key"]: row for row in self.store.fetch_records("product")
                if row["source_table"] == "t_ICItemCore"}
        self.assertEqual(rows["1"]["payload"]["FName"], "螺栓")

    def test_missing_row_is_soft_deleted(self):
        self.engine.sync(PRODUCT, mode="full")
        self.source.tables["t_ICItemCore"] = [product_row(1), product_row(2)]
        stats = self.engine.sync(PRODUCT, mode="full")
        self.assertEqual(stats["deleted"], 1)
        self.assertEqual(self.store.count_records("product", "t_ICItemCore"), 2)
        all_rows = self.store.fetch_records("product", include_deleted=True)
        deleted = [row for row in all_rows if row["is_deleted"]]
        self.assertEqual([row["source_key"] for row in deleted], ["3"])

    def test_reappearing_row_is_restored(self):
        self.engine.sync(PRODUCT, mode="full")
        original = list(self.source.tables["t_ICItemCore"])
        self.source.tables["t_ICItemCore"] = original[:2]
        self.engine.sync(PRODUCT, mode="full")
        self.source.tables["t_ICItemCore"] = original
        self.engine.sync(PRODUCT, mode="full")
        self.assertEqual(self.store.count_records("product", "t_ICItemCore"), 3)

    def test_paginates_across_pages(self):
        self.source.page_size = 1
        stats = self.engine.sync(PRODUCT, mode="full")
        self.assertEqual(stats["inserted"], 6)

    def test_run_is_recorded(self):
        self.engine.sync(PRODUCT, mode="full")
        runs = self.store.recent_runs()
        self.assertEqual(runs[0]["status"], "success")
        self.assertEqual(runs[0]["entity"], "product")
        self.assertEqual(runs[0]["mode"], "full")
        self.assertEqual(runs[0]["rows_inserted"], 6)


class IncrementalSyncTest(SyncTestCase):
    def test_first_run_reads_everything(self):
        stats = self.engine.sync(PRODUCT, mode="incremental")
        self.assertEqual(stats["inserted"], 6)
        state = self.store.get_state("product")
        self.assertEqual(state["last_watermark"], "AAAAAAAAB9E=")

    def test_only_changed_rows_are_read(self):
        self.engine.sync(PRODUCT, mode="full")
        self.source.calls.clear()
        self.source.tables["t_ICItemCore"][0] = product_row(
            1, name="螺栓", modify="AAAAAAAACAA=")
        stats = self.engine.sync(PRODUCT, mode="incremental")
        # 主表 1 行 + 该实体在关联表的 1 行，共 2 行；其余 4 行不读
        self.assertEqual(stats["read"], 2)
        self.assertEqual(stats["updated"], 1)

    def test_related_table_refreshed_for_changed_entity(self):
        self.engine.sync(PRODUCT, mode="full")
        self.source.tables["t_ICItemCore"][0] = product_row(
            1, name="螺栓", modify="AAAAAAAACAA=")
        self.source.tables["t_ICItemBase"][0] = {"FItemID": 1, "FUnitID": 99}
        self.engine.sync(PRODUCT, mode="incremental")
        rows = {row["source_key"]: row for row in self.store.fetch_records("product")
                if row["source_table"] == "t_ICItemBase"}
        self.assertEqual(rows["1"]["payload"]["FUnitID"], 99)

    def test_watermark_advances(self):
        self.engine.sync(PRODUCT, mode="full")
        self.source.tables["t_ICItemCore"][0] = product_row(
            1, name="螺栓", modify="AAAAAAAACAA=")
        self.engine.sync(PRODUCT, mode="incremental")
        self.assertEqual(self.store.get_state("product")["last_watermark"],
                         "AAAAAAAACAA=")

    def test_entity_without_watermark_falls_back_to_full(self):
        self.source.tables = {"ICInventory": [
            {"FItemID": 1, "FStockID": 10, "FQty": 5},
            {"FItemID": 1, "FStockID": 11, "FQty": 7},
        ]}
        stats = self.engine.sync(INVENTORY, mode="auto")
        self.assertEqual(stats["mode"], "full")
        self.assertEqual(stats["inserted"], 2)

    def test_composite_key_entity_is_idempotent(self):
        self.source.tables = {"ICInventory": [
            {"FItemID": 1, "FStockID": 10, "FQty": 5},
            {"FItemID": 1, "FStockID": 11, "FQty": 7},
        ]}
        self.engine.sync(INVENTORY, mode="full")
        stats = self.engine.sync(INVENTORY, mode="full")
        self.assertEqual(stats["unchanged"], 2)
        self.assertEqual(self.store.count_records("inventory_current"), 2)


class RetryTest(SyncTestCase):
    def test_transient_failure_is_retried(self):
        engine = SyncEngine(self.source, self.store,
                            retry=RetryPolicy(attempts=3, base_delay=0.01),
                            sleep=lambda _: None)
        self.source.fail_remaining = 2
        stats = engine.sync(PRODUCT, mode="full")
        self.assertEqual(stats["inserted"], 6)

    def test_exhausted_retries_mark_run_failed(self):
        engine = SyncEngine(self.source, self.store,
                            retry=RetryPolicy(attempts=2, base_delay=0.01),
                            sleep=lambda _: None)
        self.source.fail_remaining = 99
        with self.assertRaises(SyncError):
            engine.sync(PRODUCT, mode="full")
        runs = self.store.recent_runs()
        self.assertEqual(runs[0]["status"], "failed")
        self.assertIn("重试", runs[0]["error_message"])
        self.assertEqual(self.store.count_records("product"), 0)

    def test_failure_is_recorded_for_diagnosis(self):
        engine = SyncEngine(self.source, self.store,
                            retry=RetryPolicy(attempts=1), sleep=lambda _: None)
        self.source.fail_remaining = 99
        with self.assertRaises(SyncError):
            engine.sync(PRODUCT, mode="full")
        errors = self.store.recent_errors()
        self.assertEqual(errors[0]["entity"], "product")
        self.assertIn("模拟连接中断", errors[0]["message"])


class NormaliseTest(unittest.TestCase):
    def test_datetime_becomes_iso_string(self):
        value = datetime.datetime(2026, 12, 31, 13, 45, 12)
        self.assertEqual(normalise(value), "2026-12-31T13:45:12")

    def test_decimal_keeps_precision(self):
        self.assertEqual(normalise(decimal.Decimal("1.10")), "1.10")

    def test_rowversion_becomes_hex(self):
        self.assertEqual(normalise(b"\x00\x00\x00\x00\x00\x00\x01\x02"),
                         "0000000000000102")

    def test_none_stays_none(self):
        self.assertIsNone(normalise(None))

    def test_row_hash_ignores_key_order(self):
        self.assertEqual(row_hash({"a": 1, "b": 2}), row_hash({"b": 2, "a": 1}))

    def test_source_key_joins_composite_keys(self):
        self.assertEqual(make_source_key({"FBrNo": "0", "FInterID": 7},
                                         ("FBrNo", "FInterID")), "0|7")


if __name__ == "__main__":
    unittest.main()
