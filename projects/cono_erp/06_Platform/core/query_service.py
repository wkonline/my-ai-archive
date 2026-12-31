# -*- coding: utf-8 -*-
"""对外查询服务：平台库 → 标准化对象。

网站只认这里的字段名，不需要知道金蝶表结构。
"""
from __future__ import annotations

from core import mapping


class NotFound(Exception):
    """对象不存在。"""


def _group(records):
    """把同一实体的多表记录按 source_key 归拢成 [(key, [(table, payload)])]。"""
    grouped = {}
    for record in records:
        grouped.setdefault(record["source_key"], []).append(
            (record["source_table"], record["payload"] or {}))
    return grouped


def _sort_key(item):
    """内码是数字的按数值排，编码是文本的按字典序排，避免 1、10、100 混在一起。"""
    value = str(item.get("source_key") or "")
    try:
        return (0, int(value), "")
    except ValueError:
        return (1, 0, value)


def _paginate(items, page, page_size):
    total = len(items)
    start = max(0, (page - 1) * page_size)
    return {
        "items": items[start:start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def _match(item, filters):
    for field, expected in filters.items():
        value = item.get(field)
        if expected is None:
            continue
        if value is None or str(value).strip().lower() != str(expected).strip().lower():
            return False
    return True


def _ensure_key(item, key):
    """映射出来的 source_key 可能是 None（某些表没有该列），用记录主键兜底。"""
    if not item.get("source_key"):
        item["source_key"] = key
    return item


def list_objects(store, entity, page=1, page_size=50, filters=None, search=None,
                 search_fields=()):
    records = store.fetch_records(entity)
    mapper = mapping.load(entity)
    items = []
    for key, rows in _group(records).items():
        item = _ensure_key(mapper.merge(rows), key)
        if filters and not _match(item, filters):
            continue
        if search:
            needle = search.strip().lower()
            fields = search_fields or list(item.keys())
            if not any(needle in str(item.get(field) or "").lower()
                       for field in fields):
                continue
        items.append(item)
    items.sort(key=_sort_key)
    return _paginate(items, page, page_size)


def get_object(store, entity, source_key):
    records = [record for record in store.fetch_records(entity)
               if record["source_key"] == str(source_key)]
    if not records:
        raise NotFound("%s 不存在：%s" % (entity, source_key))
    mapper = mapping.load(entity)
    item = mapper.merge([(record["source_table"], record["payload"] or {})
                         for record in records])
    _ensure_key(item, str(source_key))
    return item


def list_sales_orders(store, page=1, page_size=50, customer=None, date_from=None,
                      date_to=None):
    """销售订单：主表 + 明细合并输出。"""
    header_mapper = mapping.load("sales_order")
    line_mapper = mapping.load("sales_order_line")

    lines = {}
    for record in store.fetch_records("sales_order_line"):
        line = line_mapper.merge([(record["source_table"], record["payload"] or {})])
        # order_source_key 是订单内码；缺失时退回 source_key 的第二段
        order_id = line.get("order_source_key")
        if order_id is None:
            parts = record["source_key"].split("|")
            order_id = parts[1] if len(parts) > 1 else record["source_key"]
        lines.setdefault(str(order_id), []).append(line)

    items = []
    for key, rows in _group(store.fetch_records("sales_order")).items():
        order = _ensure_key(header_mapper.merge(rows), key)
        order["lines"] = sorted(lines.get(key.split("|")[-1], []),
                                key=lambda line: str(line.get("line_no") or ""))
        if customer and str(order.get("customer_key") or "").strip().lower() \
                != str(customer).strip().lower():
            continue
        bill_date = str(order.get("bill_date") or "")[:10]
        if date_from and bill_date and bill_date < date_from:
            continue
        if date_to and bill_date and bill_date > date_to:
            continue
        items.append(order)

    items.sort(key=lambda item: str(item.get("bill_date") or ""), reverse=True)
    return _paginate(items, page, page_size)


def list_inventory(store, page=1, page_size=50, warehouse=None, item=None):
    """库存：按仓库、产品过滤，直接给数量与所在货位。"""
    mapper = mapping.load("inventory_current")
    items = []
    for key, rows in _group(store.fetch_records("inventory_current")).items():
        record = _ensure_key(mapper.merge(rows), key)
        if warehouse and str(record.get("warehouse_key") or "").strip().lower() \
                != str(warehouse).strip().lower():
            continue
        if item and str(record.get("product_key") or "").strip().lower() \
                != str(item).strip().lower():
            continue
        items.append(record)
    items.sort(key=lambda record: (str(record.get("product_key") or ""),
                                   str(record.get("warehouse_key") or "")))
    return _paginate(items, page, page_size)
