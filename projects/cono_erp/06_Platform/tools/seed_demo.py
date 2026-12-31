# -*- coding: utf-8 -*-
"""往本地 sqlite 平台库塞一批假数据，用来看管理界面和 API 长什么样。

只给开发/演示用：
  * 平台库连接串必须以 sqlite 开头，否则拒绝执行——防止误写生产库。
  * 数据按 config/mappings/*.yaml 的源列名生成，所以经过映射后
    界面和 API 里看到的是正常字段（code、name、qty…）。

用法：
    python tools/seed_demo.py --rows 50
    python tools/seed_demo.py --entity product --rows 10
"""
from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from connector.objects import ENTITIES, get_entity  # noqa: E402
from core import mapping  # noqa: E402
from core.settings import ConfigError, Settings  # noqa: E402
from core.store import TargetStore  # noqa: E402
from core.sync import row_hash  # noqa: E402

TEXT_FIELDS = {"code": "DEMO{:04d}", "name": "示例数据{:04d}",
               "model": "M-{:04d}", "short_name": "示例{:04d}",
               "bill_no": "SEORDEMO{:04d}", "unit_name": "个",
               "warehouse_name": "成品仓", "customer_name": "示例客户"}
NUMBER_FIELDS = {"qty": 10, "price": "12.50", "amount": "125.00",
                 "exchange_rate": "1.000000", "is_deleted": 0}


def demo_value(target_field, index, sql_type):
    if target_field in TEXT_FIELDS:
        return TEXT_FIELDS[target_field].format(index)
    if target_field in NUMBER_FIELDS:
        return NUMBER_FIELDS[target_field]
    if target_field == "source_key":
        return str(index)
    if target_field == "source_rowversion":
        return "00000000000007d%d" % (index % 10)
    if sql_type and sql_type.startswith("int"):
        return index
    if sql_type and sql_type.startswith(("decimal", "numeric", "float")):
        return "0.00"
    if sql_type and sql_type.startswith("timestamp"):
        return "00000000000007d0"
    return "示例%d" % index


def build_rows(entity_name, count):
    mapper = mapping.load(entity_name)
    fields = [field for field in mapper.fields
              if field.get("target_field") not in (None, "null", "source_key")]
    keys = list(get_entity(entity_name).keys) or ["FItemID"]
    rows = []
    for index in range(1, count + 1):
        payload = {}
        for field in fields:
            payload[field["source_column"]] = demo_value(
                field["target_field"], index, field.get("sql_type"))
        # 复合主键：除最后一段（通常是明细行号）外都随行号变，
        # 这样销售订单明细的订单内码能和主表对上
        key_values = [index] * (len(keys) - 1) + [1] if len(keys) > 1 else [index]
        for column, value in zip(keys, key_values):
            payload[column] = value
        source_key = "|".join(str(value) for value in key_values)
        payload["source_key"] = source_key
        rows.append((source_key, payload, row_hash(payload)))
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description="往本地 sqlite 平台库写演示数据")
    parser.add_argument("--config", help="配置文件路径，默认 config/config.ini")
    parser.add_argument("--entity", help="只灌这个实体")
    parser.add_argument("--rows", type=int, default=20, help="每个实体写多少行")
    args = parser.parse_args(argv)

    try:
        settings = Settings.load(args.config)
    except ConfigError as exc:
        sys.stderr.write("配置错误：%s\n" % exc)
        return 2

    url = settings.target.url()
    if not url.startswith("sqlite"):
        sys.stderr.write("拒绝执行：平台库连接串不是 sqlite（%s）\n" % url)
        sys.stderr.write("这个脚本只用于本地演示，别指向生产库。\n")
        return 2

    store = TargetStore(url)
    store.create_schema()

    entities = [get_entity(args.entity)] if args.entity else list(ENTITIES)
    for entity in entities:
        table = entity.tables[0].name
        stats = store.upsert_rows(entity.name, table, build_rows(entity.name, args.rows))
        print("%-20s 写入 %d 行（新增 %d，更新 %d，未变 %d）" % (
            entity.name, args.rows, stats["inserted"], stats["updated"],
            stats["unchanged"]))
    print("\n演示数据就绪。启动：python manage.py api --port 8001")
    return 0


if __name__ == "__main__":
    sys.exit(main())
