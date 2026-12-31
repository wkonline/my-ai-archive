"""Collect limited samples for the fields in the local collection plan."""
import base64
import datetime
import decimal
import logging
import re
from metadata_reader import read_columns

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def identifier(name):
    if not IDENTIFIER.fullmatch(name):
        raise ValueError("Unsupported identifier")
    return "[" + name + "]"


def json_value(value):
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return base64.b64encode(bytes(value)).decode("ascii")
    return value


def error_label(exc):
    # Avoid recording connection strings or raw driver messages.
    return type(exc).__name__


def collect(db, fields_by_object, limit):
    if not 1 <= limit <= 1000:
        raise ValueError("Sample limit must be between 1 and 1000")
    objects, outcomes = {}, {}
    total = len(fields_by_object)
    for i, (name, fields) in enumerate(sorted(fields_by_object.items()), 1):
        logging.info("Collecting %s (%s/%s)", name, i, total)
        result = {"status": "", "rows": 0, "missing_fields": [], "reason": ""}
        outcomes[name] = result
        try:
            schema, table = name.split(".", 1)
            if schema.lower() != "dbo":
                raise ValueError("Only dbo objects are in this plan")
            columns = read_columns(db, schema, table)
            if not columns:
                result["status"] = "对象不存在或不可见"
                continue
            missing = [f for f in fields if f.lower() not in columns]
            result["missing_fields"] = missing
            present = [columns[f.lower()][0] for f in fields if f.lower() in columns]
            if not present:
                result["status"] = "字段不存在"
                continue
            # Only catalog-returned column names are used in the select list.
            select_list = ", ".join(identifier(f) for f in present)
            sql = "SELECT TOP (?) " + select_list + " FROM " + identifier(schema) + "." + identifier(table)
            raw = db.fetch(sql, (limit,))
            rows = [{field: json_value(row[col]) for field, col in zip(
                [f for f in fields if f.lower() in columns], present)} for row in raw]
            objects[name] = rows
            result["rows"] = len(rows)
            result["status"] = ("字段不存在" if missing else "成功") if rows else "对象存在但无数据"
        except Exception as exc:
            result["status"] = "查询失败"
            result["reason"] = error_label(exc)
            logging.warning("Collection failed for %s: %s", name, result["reason"])
        finally:
            logging.info("%s status=%s rows=%s missing=%s", name, result["status"],
                         result["rows"], len(result["missing_fields"]))
    return objects, outcomes
