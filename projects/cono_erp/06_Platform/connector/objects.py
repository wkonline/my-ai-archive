# -*- coding: utf-8 -*-
"""源对象定义（第一阶段白名单）。

这是平台的唯一来源：同步、映射、校验都从这里取表名、主键、水位列。
`tools/probe_kingdee.py` 为了能单文件发给 DBA，保留了一份独立副本，
`tests/test_objects.py` 会断言两者一致，防止漂移。
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceTable:
    schema: str
    name: str
    columns: tuple


@dataclass(frozen=True)
class Entity:
    name: str
    tables: tuple
    keys: tuple
    watermark: object = None          # (table, column) 或 None
    mode: str = "incremental"         # incremental | snapshot

    @property
    def main_table(self):
        return self.tables[0]

    @property
    def watermark_table(self):
        return self.watermark[0] if self.watermark else None

    @property
    def watermark_column(self):
        return self.watermark[1] if self.watermark else None


ENTITIES = (
    Entity(
        name="product",
        tables=(
            SourceTable("dbo", "t_ICItemCore", ("FItemID", "FNumber", "FName", "FModel",
                                                "FParentID", "FDeleted", "FModifyTime")),
            SourceTable("dbo", "t_ICItemBase", ("FItemID", "FUnitID", "FFullName")),
            SourceTable("dbo", "t_ICItemPlan", ("FItemID",)),
            SourceTable("dbo", "t_ICItemMaterial", ("FItemID",)),
            SourceTable("dbo", "t_ICItemDesign", ("FItemID",)),
            SourceTable("dbo", "t_ICItemQuality", ("FItemID",)),
            SourceTable("dbo", "t_ICItemStandard", ("FItemID",)),
            SourceTable("dbo", "t_ICItemCustom", ("FItemID",)),
        ),
        keys=("FItemID",),
        watermark=("t_ICItemCore", "FModifyTime"),
    ),
    Entity(
        name="customer",
        tables=(
            SourceTable("dbo", "t_Organization", ("FItemID", "FNumber", "FName", "FShortName",
                                                  "FContact", "FPhone", "FAddress", "FTaxNum",
                                                  "FDeleted", "FModifyTime")),
        ),
        keys=("FItemID",),
        watermark=("t_Organization", "FModifyTime"),
    ),
    Entity(
        name="supplier",
        tables=(
            SourceTable("dbo", "t_Supplier", ("FItemID", "FNumber", "FName", "FShortName",
                                              "FContact", "FPhone", "FAddress", "FTaxNum",
                                              "FDeleted", "FModifyTime")),
        ),
        keys=("FItemID",),
        watermark=("t_Supplier", "FModifyTime"),
    ),
    Entity(
        name="warehouse",
        tables=(
            SourceTable("dbo", "t_Stock", ("FItemID", "FNumber", "FName", "FAddress",
                                           "FSPGroupID", "FDeleted", "FModifyTime")),
        ),
        keys=("FItemID",),
        watermark=("t_Stock", "FModifyTime"),
    ),
    Entity(
        name="stock_place",
        tables=(
            SourceTable("dbo", "t_StockPlace", ("FSPID", "FSPGroupID", "FNumber", "FName",
                                                "FDeleted", "FModifyTime")),
        ),
        keys=("FSPID",),
        watermark=("t_StockPlace", "FModifyTime"),
    ),
    Entity(
        name="stock_place_group",
        tables=(
            SourceTable("dbo", "t_StockPlaceGroup", ("FSPGroupID", "FNumber", "FName")),
        ),
        keys=("FSPGroupID",),
        watermark=None,
        mode="snapshot",
    ),
    Entity(
        name="unit",
        tables=(
            SourceTable("dbo", "t_MeasureUnit", ("FMeasureUnitID", "FNumber", "FName",
                                                 "FCoefficient", "FDeleted", "FModifyTime")),
        ),
        keys=("FMeasureUnitID",),
        watermark=("t_MeasureUnit", "FModifyTime"),
    ),
    Entity(
        name="item_class",
        tables=(
            SourceTable("dbo", "t_ItemClass", ("FItemClassID", "FNumber", "FName", "FType",
                                               "FModifyTime")),
        ),
        keys=("FItemClassID",),
        watermark=("t_ItemClass", "FModifyTime"),
    ),
    Entity(
        name="department",
        tables=(
            SourceTable("dbo", "t_Department", ("FItemID", "FNumber", "FName", "FParentID",
                                                "FDeleted", "FModifyTime")),
        ),
        keys=("FItemID",),
        watermark=("t_Department", "FModifyTime"),
    ),
    Entity(
        name="employee",
        tables=(
            SourceTable("dbo", "t_Emp", ("FItemID", "FNumber", "FName", "FDepartmentID",
                                         "FDeleted", "FModifyTime")),
        ),
        keys=("FItemID",),
        watermark=("t_Emp", "FModifyTime"),
    ),
    Entity(
        name="currency",
        tables=(
            SourceTable("dbo", "t_Currency", ("FCurrencyID", "FNumber", "FName",
                                              "FExchangeRate", "FModifyTime")),
        ),
        keys=("FCurrencyID",),
        watermark=("t_Currency", "FModifyTime"),
    ),
    Entity(
        name="inventory_current",
        tables=(
            SourceTable("dbo", "ICInventory", ("FBrNo", "FItemID", "FStockID", "FQty",
                                               "FBatchNo", "FAuxPropID", "FStockPlaceID",
                                               "FKFPeriod", "FKFDate")),
        ),
        keys=("FBrNo", "FItemID", "FAuxPropID", "FBatchNo", "FStockID", "FStockPlaceID",
              "FKFPeriod", "FKFDate"),
        mode="snapshot",
    ),
    Entity(
        name="inventory_balance",
        tables=(
            SourceTable("dbo", "ICInvBal", ("FYear", "FPeriod", "FStockID", "FItemID",
                                            "FBatchNo", "FEndQty", "FEndBal", "FBillInterID",
                                            "FStockPlaceID", "FKFPeriod", "FKFDate",
                                            "FAuxPropID", "FStockInDate")),
        ),
        keys=("FYear", "FPeriod", "FStockID", "FItemID", "FBatchNo", "FBillInterID",
              "FStockPlaceID", "FKFPeriod", "FKFDate", "FAuxPropID", "FStockInDate"),
        mode="snapshot",
    ),
    Entity(
        name="sales_order",
        tables=(
            SourceTable("dbo", "SEOrder", ("FBrNo", "FInterID", "FBillNo", "FDate", "FCustID",
                                           "FDeptID", "FEmpID", "FCurrencyID", "FExchangeRate",
                                           "FStatus", "FClosed", "FCancellation", "FOperDate")),
        ),
        keys=("FBrNo", "FInterID"),
        watermark=("SEOrder", "FOperDate"),
    ),
    Entity(
        name="sales_order_line",
        tables=(
            SourceTable("dbo", "SEOrderEntry", ("FBrNO", "FInterID", "FEntryID", "FItemID",
                                                "FQty", "FPrice", "FAmount", "FTaxRate",
                                                "FTaxAmount", "FUnitID", "FBatchNo",
                                                "FAdviceConsignDate")),
        ),
        keys=("FBrNO", "FInterID", "FEntryID"),
        mode="snapshot",
    ),
)

# 源表名 → 实体，用于白名单校验
TABLE_TO_ENTITY = {}
for _entity in ENTITIES:
    for _table in _entity.tables:
        TABLE_TO_ENTITY["%s.%s" % (_table.schema, _table.name)] = _entity.name

# 只做只读连通性验证、不建实体的对象（第一阶段）
VALIDATION_ONLY_TABLES = ("dbo.ICStockBill", "dbo.ICStockBillEntry", "dbo.ICSale",
                          "dbo.ICSaleEntry", "dbo.POOrder", "dbo.POOrderEntry",
                          "dbo.ICMO", "dbo.ICBOM", "dbo.t_ICItem")


def get_entity(name):
    for entity in ENTITIES:
        if entity.name == name:
            return entity
    raise KeyError("未知实体：%s" % name)


def entity_names():
    return [entity.name for entity in ENTITIES]


def is_allowed_table(schema, table):
    return "%s.%s" % (schema, table) in TABLE_TO_ENTITY
