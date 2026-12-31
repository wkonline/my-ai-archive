# -*- coding: utf-8 -*-
"""源对象定义的自洽性与一致性测试。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from connector import objects  # noqa: E402
from tools import probe_kingdee as probe  # noqa: E402


class ObjectsInvariantTest(unittest.TestCase):

    def test_entity_names_unique(self):
        names = [entity.name for entity in objects.ENTITIES]
        self.assertEqual(len(names), len(set(names)))

    def test_table_names_unique(self):
        tables = ["%s.%s" % (t.schema, t.name)
                  for entity in objects.ENTITIES for t in entity.tables]
        self.assertEqual(len(tables), len(set(tables)))

    def test_all_key_columns_are_selected(self):
        # 主键列必须出现在 SELECT 里，否则无法幂等 upsert
        for entity in objects.ENTITIES:
            selected = set(entity.main_table.columns)
            missing = [key for key in entity.keys if key not in selected]
            self.assertEqual(missing, [], "%s 缺少主键列 %s" % (entity.name, missing))

    def test_incremental_entities_have_watermark(self):
        for entity in objects.ENTITIES:
            if entity.mode == "incremental":
                self.assertIsNotNone(entity.watermark,
                                     "%s 声明为增量但没有水位列" % entity.name)

    def test_snapshot_entities_have_no_watermark(self):
        for entity in objects.ENTITIES:
            if entity.mode == "snapshot":
                self.assertIsNone(entity.watermark,
                                  "%s 是快照实体，不应有水位列" % entity.name)

    def test_watermark_table_belongs_to_entity(self):
        for entity in objects.ENTITIES:
            if entity.watermark:
                tables = [t.name for t in entity.tables]
                self.assertIn(entity.watermark_table, tables)

    def test_watermark_column_is_selected(self):
        for entity in objects.ENTITIES:
            if not entity.watermark:
                continue
            table = next(t for t in entity.tables if t.name == entity.watermark_table)
            self.assertIn(entity.watermark_column, table.columns)

    def test_get_entity_raises_for_unknown(self):
        with self.assertRaises(KeyError):
            objects.get_entity("nope")

    def test_whitelist_lookup(self):
        self.assertTrue(objects.is_allowed_table("dbo", "SEOrder"))
        self.assertFalse(objects.is_allowed_table("dbo", "t_User"))
        self.assertFalse(objects.is_allowed_table("sys", "objects"))


class ObjectsMatchProbeTest(unittest.TestCase):
    """平台定义与发给 DBA 的探测脚本必须一致，否则报告会误导。"""

    def setUp(self):
        self.probe_scope = {group["entity"]: group for group in probe.SCOPE}

    def test_same_entity_set(self):
        self.assertEqual(set(self.probe_scope), set(objects.entity_names()))

    def test_same_tables_and_columns(self):
        for entity in objects.ENTITIES:
            group = self.probe_scope[entity.name]
            probe_tables = {name: cols for _schema, name, cols in group["tables"]}
            our_tables = {t.name: list(t.columns) for t in entity.tables}
            self.assertEqual(set(probe_tables), set(our_tables),
                             "%s 表清单不一致" % entity.name)
            for table, columns in our_tables.items():
                self.assertEqual(sorted(columns), sorted(probe_tables[table]),
                                 "%s.%s 字段清单不一致" % (entity.name, table))

    def test_same_watermark(self):
        for entity in objects.ENTITIES:
            self.assertEqual(entity.watermark, self.probe_scope[entity.name]["watermark"],
                             "%s 水位列不一致" % entity.name)

    def test_same_primary_keys(self):
        for entity in objects.ENTITIES:
            expected = probe.PRIMARY_KEY_KEYS[entity.main_table.name]
            self.assertEqual(list(entity.keys), list(expected),
                             "%s 主键不一致" % entity.name)


if __name__ == "__main__":
    unittest.main()
