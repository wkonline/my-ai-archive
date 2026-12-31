# -*- coding: utf-8 -*-
"""标准化：把金蝶原始列名转成对外字段名。

映射表由 tools/gen_mapping.py 从 03_Data_Mapping 生成，
这里只负责加载与套用，不猜字段含义——未确认的字段照原样带出。
"""
from __future__ import annotations

import decimal
import os

import yaml

from core.textio import TextDecodeError, read_text

MAPPING_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "config", "mappings")

# 多个源表同名字段合并时，主表优先
TABLE_PRIORITY = {
    "t_ICItemCore": 0, "t_ICItemBase": 1,
    "SEOrder": 0, "SEOrderEntry": 1,
}


class MappingError(Exception):
    """映射文件缺失或格式不对。"""


def _trim(value):
    return value.strip() if isinstance(value, str) else value


def _int_to_str(value):
    return None if value is None else str(value)


def _to_decimal(value):
    if value is None or value == "":
        return None
    try:
        return str(decimal.Decimal(str(value)))
    except (decimal.InvalidOperation, ValueError):
        return str(value)


TRANSFORMS = {
    "trim": _trim,
    "int_to_str": _int_to_str,
    "to_decimal": _to_decimal,
}


def apply_transform(value, name):
    func = TRANSFORMS.get(name or "trim")
    return func(value) if func else value


class EntityMapping:
    def __init__(self, entity, fields):
        self.entity = entity
        self.fields = fields

    def standardise(self, source_table, payload):
        """把一行源数据转成对外字段。未映射的列不带出。"""
        result = {}
        for field in self.fields:
            if field["source_table"] != source_table:
                continue
            target = field["target_field"]
            # 生成器对未识别列会写 null，这类字段不带出
            if not target or target == "null":
                continue
            value = apply_transform(payload.get(field["source_column"]),
                                    field.get("transform"))
            if target in result and result[target] is not None:
                continue
            result[target] = value
        return result

    def merge(self, rows):
        """把同一实体的多表行合并成一个对象。

        rows: [(source_table, payload)]，主表字段优先，其余补空。
        """
        merged = {}
        for source_table, payload in sorted(
                rows, key=lambda item: TABLE_PRIORITY.get(item[0], 99)):
            for key, value in self.standardise(source_table, payload).items():
                if merged.get(key) is None:
                    merged[key] = value
        return merged

    @property
    def line_table(self):
        return "SEOrderEntry" if self.entity == "sales_order" else None


_CACHE = {}


def load(entity, directory=MAPPING_DIR):
    key = (entity, directory)
    if key in _CACHE:
        return _CACHE[key]
    path = os.path.join(directory, "%s.yaml" % entity)
    if not os.path.isfile(path):
        raise MappingError("缺少映射文件：%s" % path)
    try:
        text, _encoding = read_text(path)
    except TextDecodeError as exc:
        raise MappingError("映射表编码坏了：%s" % exc)
    data = yaml.safe_load(text) or {}
    fields = data.get("fields") or []
    if not fields:
        raise MappingError("映射文件没有字段：%s" % path)
    mapping = EntityMapping(data.get("entity") or entity, fields)
    _CACHE[key] = mapping
    return mapping


def clear_cache():
    _CACHE.clear()
