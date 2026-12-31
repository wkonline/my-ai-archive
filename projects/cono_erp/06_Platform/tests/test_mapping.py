# -*- coding: utf-8 -*-
"""字段映射生成测试。"""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from connector.objects import ENTITIES  # noqa: E402
from tools import gen_mapping  # noqa: E402

STATUSES = {"confirmed", "pending", "raw", "unmapped"}
DUPLICATABLE = {"source_key"}


class MappingGenerationTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.written = gen_mapping.generate(cls.tmp)
        cls.mappings = {}
        source_rows = gen_mapping.load_source_rows()
        for entity in ENTITIES:
            cls.mappings[entity.name] = gen_mapping.build_entity_mapping(entity, source_rows)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_every_entity_written(self):
        names = {name for name, _total, _pending in self.written}
        self.assertEqual(names, {entity.name for entity in ENTITIES})

    def test_each_source_column_appears_once(self):
        for entity in ENTITIES:
            mapping = self.mappings[entity.name]
            seen = [(f["source_table"], f["source_column"]) for f in mapping["fields"]]
            self.assertEqual(len(seen), len(set(seen)), entity.name)
            expected = sum(len(t.columns) for t in entity.tables)
            self.assertEqual(len(seen), expected, entity.name)

    def test_status_values_valid(self):
        for mapping in self.mappings.values():
            for field in mapping["fields"]:
                self.assertIn(field["status"], STATUSES)

    def test_target_field_present_unless_unmapped(self):
        for mapping in self.mappings.values():
            for field in mapping["fields"]:
                if field["status"] == "unmapped":
                    self.assertIsNone(field["target_field"])
                else:
                    self.assertTrue(field["target_field"],
                                    "%s.%s 缺目标字段" % (field["source_table"],
                                                         field["source_column"]))

    def test_no_duplicate_target_fields(self):
        for mapping in self.mappings.values():
            targets = [f["target_field"] for f in mapping["fields"]
                       if f["target_field"] and f["target_field"] not in DUPLICATABLE]
            duplicates = {t for t in targets if targets.count(t) > 1}
            self.assertEqual(duplicates, set(), mapping["entity"])

    def test_decimal_columns_use_decimal_transform(self):
        for mapping in self.mappings.values():
            for field in mapping["fields"]:
                if field["sql_type"] == "decimal" and field["status"] != "unmapped":
                    self.assertEqual(field["transform"], "decimal_str",
                                     "%s.%s 金额数量必须用 decimal_str" % (
                                         field["source_table"], field["source_column"]))

    def test_rowversion_never_parsed_as_date(self):
        for mapping in self.mappings.values():
            for field in mapping["fields"]:
                if field["sql_type"] == "timestamp":
                    self.assertEqual(field["transform"], "rowversion_hex")

    def test_watermark_declared_for_incremental(self):
        for mapping in self.mappings.values():
            if mapping["mode"] == "incremental":
                self.assertIsNotNone(mapping["watermark"], mapping["entity"])

    def test_rendered_yaml_has_header_and_entity(self):
        mapping = self.mappings["sales_order"]
        text = gen_mapping.render_yaml(mapping)
        self.assertIn("请勿手改", text)
        self.assertIn("entity: sales_order", text)
        self.assertIn("watermark: {table: SEOrder, column: FOperDate}", text)

    def test_yaml_parses_if_pyyaml_available(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("未安装 pyyaml")
        text = gen_mapping.render_yaml(self.mappings["inventory_balance"])
        parsed = yaml.safe_load(text)
        self.assertEqual(parsed["entity"], "inventory_balance")
        self.assertIsNone(parsed["watermark"])
        self.assertEqual(len(parsed["fields"]), 13)


if __name__ == "__main__":
    unittest.main()
