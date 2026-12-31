# -*- coding: utf-8 -*-
"""从 03_Data_Mapping/business_field_mapping.csv 生成第一阶段的字段映射。

输出 config/mappings/<entity>.yaml，供 core 层加载。
已确认的映射写死在这里；报告里的「建议映射含义」保留为 note，
未确认的一律标 pending，等业务答复后再改 status。

生成命令：
    python tools/gen_mapping.py
"""
from __future__ import annotations

import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from connector.objects import ENTITIES  # noqa: E402

SOURCE_CSV = os.path.normpath(os.path.join(ROOT, "..", "03_Data_Mapping",
                                           "business_field_mapping.csv"))
OUTPUT_DIR = os.path.join(ROOT, "config", "mappings")

# (表, 字段) -> (目标字段, 转换, 状态)
# 状态：confirmed = 语义已明确；pending = 需业务确认；raw = 原样透传
FIELD_MAP = {
    # ---------------- product
    ("t_ICItemCore", "FItemID"): ("source_key", "int_to_str", "confirmed"),
    ("t_ICItemCore", "FNumber"): ("code", "trim", "confirmed"),
    ("t_ICItemCore", "FName"): ("name", "trim", "confirmed"),
    ("t_ICItemCore", "FModel"): ("model", "trim", "confirmed"),
    ("t_ICItemCore", "FParentID"): ("item_class_code", "zero_to_null", "pending"),
    ("t_ICItemCore", "FDeleted"): ("is_deleted", "flag_to_bool", "confirmed"),
    ("t_ICItemCore", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    ("t_ICItemBase", "FItemID"): ("source_key", "int_to_str", "confirmed"),
    ("t_ICItemBase", "FUnitID"): ("unit_code", "zero_to_null", "pending"),
    ("t_ICItemBase", "FFullName"): ("full_name", "trim", "confirmed"),
    # ---------------- customer / supplier
    ("t_Organization", "FItemID"): ("source_key", "int_to_str", "confirmed"),
    ("t_Organization", "FNumber"): ("code", "trim", "confirmed"),
    ("t_Organization", "FName"): ("name", "trim", "confirmed"),
    ("t_Organization", "FShortName"): ("short_name", "trim", "confirmed"),
    ("t_Organization", "FContact"): ("contact", "trim", "confirmed"),
    ("t_Organization", "FPhone"): ("phone", "trim", "confirmed"),
    ("t_Organization", "FAddress"): ("address", "trim", "confirmed"),
    ("t_Organization", "FTaxNum"): ("tax_number", "trim", "confirmed"),
    ("t_Organization", "FDeleted"): ("is_deleted", "flag_to_bool", "confirmed"),
    ("t_Organization", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    ("t_Supplier", "FItemID"): ("source_key", "int_to_str", "confirmed"),
    ("t_Supplier", "FNumber"): ("code", "trim", "confirmed"),
    ("t_Supplier", "FName"): ("name", "trim", "confirmed"),
    ("t_Supplier", "FShortName"): ("short_name", "trim", "confirmed"),
    ("t_Supplier", "FContact"): ("contact", "trim", "confirmed"),
    ("t_Supplier", "FPhone"): ("phone", "trim", "confirmed"),
    ("t_Supplier", "FAddress"): ("address", "trim", "confirmed"),
    ("t_Supplier", "FTaxNum"): ("tax_number", "trim", "confirmed"),
    ("t_Supplier", "FDeleted"): ("is_deleted", "flag_to_bool", "confirmed"),
    ("t_Supplier", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    # ---------------- warehouse / stock place
    ("t_Stock", "FItemID"): ("source_key", "int_to_str", "confirmed"),
    ("t_Stock", "FNumber"): ("code", "trim", "confirmed"),
    ("t_Stock", "FName"): ("name", "trim", "confirmed"),
    ("t_Stock", "FAddress"): ("address", "trim", "confirmed"),
    ("t_Stock", "FSPGroupID"): ("sp_group_id", "zero_to_null", "pending"),
    ("t_Stock", "FDeleted"): ("is_deleted", "flag_to_bool", "confirmed"),
    ("t_Stock", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    ("t_StockPlace", "FSPID"): ("source_key", "int_to_str", "confirmed"),
    ("t_StockPlace", "FSPGroupID"): ("group_id", "zero_to_null", "confirmed"),
    ("t_StockPlace", "FNumber"): ("code", "trim", "confirmed"),
    ("t_StockPlace", "FName"): ("name", "trim", "confirmed"),
    ("t_StockPlace", "FDeleted"): ("is_deleted", "flag_to_bool", "confirmed"),
    ("t_StockPlace", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    ("t_StockPlaceGroup", "FSPGroupID"): ("group_id", "int_to_str", "confirmed"),
    ("t_StockPlaceGroup", "FNumber"): ("group_code", "trim", "confirmed"),
    ("t_StockPlaceGroup", "FName"): ("group_name", "trim", "confirmed"),
    # ---------------- unit / item class
    ("t_MeasureUnit", "FMeasureUnitID"): ("source_key", "int_to_str", "confirmed"),
    ("t_MeasureUnit", "FNumber"): ("code", "trim", "confirmed"),
    ("t_MeasureUnit", "FName"): ("name", "trim", "confirmed"),
    ("t_MeasureUnit", "FCoefficient"): ("coefficient", "decimal_str", "confirmed"),
    ("t_MeasureUnit", "FDeleted"): ("is_deleted", "flag_to_bool", "confirmed"),
    ("t_MeasureUnit", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    ("t_ItemClass", "FItemClassID"): ("source_key", "int_to_str", "confirmed"),
    ("t_ItemClass", "FNumber"): ("code", "trim", "confirmed"),
    ("t_ItemClass", "FName"): ("name", "trim", "confirmed"),
    ("t_ItemClass", "FType"): ("type_code", "int_to_str", "pending"),
    ("t_ItemClass", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    # ---------------- department / employee / currency
    ("t_Department", "FItemID"): ("source_key", "int_to_str", "confirmed"),
    ("t_Department", "FNumber"): ("code", "trim", "confirmed"),
    ("t_Department", "FName"): ("name", "trim", "confirmed"),
    ("t_Department", "FParentID"): ("parent_code", "zero_to_null", "pending"),
    ("t_Department", "FDeleted"): ("is_deleted", "flag_to_bool", "confirmed"),
    ("t_Department", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    ("t_Emp", "FItemID"): ("source_key", "int_to_str", "confirmed"),
    ("t_Emp", "FNumber"): ("code", "trim", "confirmed"),
    ("t_Emp", "FName"): ("name", "trim", "confirmed"),
    ("t_Emp", "FDepartmentID"): ("department_key", "zero_to_null", "pending"),
    ("t_Emp", "FDeleted"): ("is_deleted", "flag_to_bool", "confirmed"),
    ("t_Emp", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    ("t_Currency", "FCurrencyID"): ("source_key", "int_to_str", "confirmed"),
    ("t_Currency", "FNumber"): ("code", "trim", "confirmed"),
    ("t_Currency", "FName"): ("name", "trim", "confirmed"),
    ("t_Currency", "FExchangeRate"): ("exchange_rate", "decimal_str", "confirmed"),
    ("t_Currency", "FModifyTime"): ("source_rowversion", "rowversion_hex", "confirmed"),
    # ---------------- inventory
    ("ICInventory", "FBrNo"): ("org_code", "trim", "pending"),
    ("ICInventory", "FItemID"): ("product_key", "int_to_str", "confirmed"),
    ("ICInventory", "FStockID"): ("warehouse_key", "int_to_str", "confirmed"),
    ("ICInventory", "FQty"): ("qty", "decimal_str", "confirmed"),
    ("ICInventory", "FBatchNo"): ("batch_no", "blank_to_null", "confirmed"),
    ("ICInventory", "FAuxPropID"): ("aux_prop_id", "zero_to_null", "confirmed"),
    ("ICInventory", "FStockPlaceID"): ("stock_place_key", "zero_to_null", "confirmed"),
    ("ICInventory", "FKFPeriod"): ("kf_period", "int_to_str", "confirmed"),
    ("ICInventory", "FKFDate"): ("kf_date", "keep_raw", "confirmed"),
    ("ICInvBal", "FYear"): ("year", "int_to_str", "confirmed"),
    ("ICInvBal", "FPeriod"): ("period", "int_to_str", "confirmed"),
    ("ICInvBal", "FStockID"): ("warehouse_key", "int_to_str", "confirmed"),
    ("ICInvBal", "FItemID"): ("product_key", "int_to_str", "confirmed"),
    ("ICInvBal", "FBatchNo"): ("batch_no", "blank_to_null", "confirmed"),
    ("ICInvBal", "FEndQty"): ("qty_end", "decimal_str", "confirmed"),
    ("ICInvBal", "FEndBal"): ("amount_end", "decimal_str", "confirmed"),
    ("ICInvBal", "FBillInterID"): ("bill_inter_id", "int_to_str", "confirmed"),
    ("ICInvBal", "FStockPlaceID"): ("stock_place_key", "zero_to_null", "confirmed"),
    ("ICInvBal", "FKFPeriod"): ("kf_period", "int_to_str", "confirmed"),
    ("ICInvBal", "FKFDate"): ("kf_date", "keep_raw", "confirmed"),
    ("ICInvBal", "FAuxPropID"): ("aux_prop_id", "zero_to_null", "confirmed"),
    ("ICInvBal", "FStockInDate"): ("stock_in_date", "keep_raw", "confirmed"),
    # ---------------- sales order
    ("SEOrder", "FBrNo"): ("org_code", "trim", "pending"),
    ("SEOrder", "FInterID"): ("source_key", "int_to_str", "confirmed"),
    ("SEOrder", "FBillNo"): ("bill_no", "trim", "confirmed"),
    ("SEOrder", "FDate"): ("bill_date", "to_date", "confirmed"),
    ("SEOrder", "FCustID"): ("customer_key", "zero_to_null", "pending"),
    ("SEOrder", "FDeptID"): ("department_key", "zero_to_null", "pending"),
    ("SEOrder", "FEmpID"): ("employee_key", "zero_to_null", "pending"),
    ("SEOrder", "FCurrencyID"): ("currency_key", "zero_to_null", "pending"),
    ("SEOrder", "FExchangeRate"): ("exchange_rate", "decimal_str", "confirmed"),
    ("SEOrder", "FStatus"): ("status_raw", "int_to_str", "raw"),
    ("SEOrder", "FClosed"): ("closed", "flag_to_bool", "raw"),
    ("SEOrder", "FCancellation"): ("cancelled", "flag_to_bool", "raw"),
    ("SEOrder", "FOperDate"): ("source_rowversion", "rowversion_hex", "confirmed"),
    ("SEOrderEntry", "FBrNO"): ("org_code", "trim", "pending"),
    ("SEOrderEntry", "FInterID"): ("order_source_key", "int_to_str", "confirmed"),
    ("SEOrderEntry", "FEntryID"): ("line_no", "int_to_str", "confirmed"),
    ("SEOrderEntry", "FItemID"): ("product_key", "int_to_str", "confirmed"),
    ("SEOrderEntry", "FQty"): ("qty", "decimal_str", "confirmed"),
    ("SEOrderEntry", "FPrice"): ("price", "decimal_str", "confirmed"),
    ("SEOrderEntry", "FAmount"): ("amount", "decimal_str", "confirmed"),
    ("SEOrderEntry", "FTaxRate"): ("tax_rate", "decimal_str", "confirmed"),
    ("SEOrderEntry", "FTaxAmount"): ("tax_amount", "decimal_str", "confirmed"),
    ("SEOrderEntry", "FUnitID"): ("unit_key", "zero_to_null", "confirmed"),
    ("SEOrderEntry", "FBatchNo"): ("batch_no", "blank_to_null", "confirmed"),
    ("SEOrderEntry", "FAdviceConsignDate"): ("delivery_date", "to_date", "pending"),
}


def load_source_rows(path=SOURCE_CSV):
    """读取报告生成的字段映射 CSV，键为 (表名, 字段名)。"""
    rows = {}
    with open(path, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            table = row["对象"].split(".")[-1]
            rows[(table, row["字段"])] = row
    return rows


def build_entity_mapping(entity, source_rows):
    fields = []
    for table in entity.tables:
        for column in table.columns:
            target, transform, status = FIELD_MAP.get(
                (table.name, column), (None, "none", "unmapped"))
            report = source_rows.get((table.name, column), {})
            fields.append({
                "source_table": table.name,
                "source_column": column,
                "target_field": target,
                "sql_type": report.get("SQL类型") or "",
                "nullable": (report.get("可空") or "").upper() == "YES",
                "transform": transform,
                "status": status,
                "note": report.get("建议映射含义") or "",
            })
    return {
        "entity": entity.name,
        "source_system": "kingdee_k3",
        "mode": entity.mode,
        "keys": list(entity.keys),
        "watermark": ({"table": entity.watermark_table,
                       "column": entity.watermark_column}
                      if entity.watermark else None),
        "fields": fields,
    }


def _quote(value):
    return '"%s"' % str(value).replace("\\", "\\\\").replace('"', '\\"')


def render_yaml(mapping):
    lines = [
        "# 自动生成，请勿手改。重新生成：python tools/gen_mapping.py",
        "entity: %s" % mapping["entity"],
        "source_system: %s" % mapping["source_system"],
        "mode: %s" % mapping["mode"],
        "keys: [%s]" % ", ".join(mapping["keys"]),
    ]
    if mapping["watermark"]:
        lines.append("watermark: {table: %s, column: %s}" % (
            mapping["watermark"]["table"], mapping["watermark"]["column"]))
    else:
        lines.append("watermark: null")
    lines.append("fields:")
    for field in mapping["fields"]:
        lines.append("  - source_table: %s" % field["source_table"])
        lines.append("    source_column: %s" % field["source_column"])
        lines.append("    target_field: %s" % (field["target_field"] or "null"))
        lines.append("    sql_type: %s" % _quote(field["sql_type"]))
        lines.append("    nullable: %s" % ("true" if field["nullable"] else "false"))
        lines.append("    transform: %s" % field["transform"])
        lines.append("    status: %s" % field["status"])
        lines.append("    note: %s" % _quote(field["note"]))
    return "\n".join(lines) + "\n"


def generate(output_dir=OUTPUT_DIR, source_csv=SOURCE_CSV):
    source_rows = load_source_rows(source_csv)
    if not os.path.isdir(output_dir):
        os.makedirs(output_dir)
    written = []
    for entity in ENTITIES:
        mapping = build_entity_mapping(entity, source_rows)
        path = os.path.join(output_dir, "%s.yaml" % entity.name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(render_yaml(mapping))
        written.append((entity.name, len(mapping["fields"]),
                        sum(1 for f in mapping["fields"] if f["status"] == "pending")))
    return written


def main():
    for name, total, pending in generate():
        print("%-20s 字段 %2d 个，待确认 %d 个" % (name, total, pending))
    print("\n已写入 %s" % OUTPUT_DIR)


if __name__ == "__main__":
    main()
