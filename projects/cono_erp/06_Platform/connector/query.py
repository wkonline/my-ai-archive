# -*- coding: utf-8 -*-
"""查询构造与只读校验。

两条硬约束（源库大概率是 SQL Server 2008）：
  1. 不用 OFFSET/FETCH，分页用 ROW_NUMBER()。
  2. 只允许 SELECT，所有标识符过白名单。
"""
from __future__ import annotations

import re

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
STRING_LITERAL = re.compile(r"'(?:[^']|'')*'")
WRITE_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|CREATE|TRUNCATE|EXEC|EXECUTE|"
    r"GRANT|DENY|REVOKE|BACKUP|RESTORE|DBCC|SHUTDOWN|RECONFIGURE)\b",
    re.IGNORECASE,
)


class QueryError(Exception):
    """SQL 构造参数不合法。"""


class ReadOnlyViolation(QueryError):
    """试图执行非只读语句。"""


def quote(identifier):
    """把标识符包成 [name]，先校验，杜绝注入。"""
    if not isinstance(identifier, str) or not IDENTIFIER.match(identifier):
        raise QueryError("非法标识符：%r" % (identifier,))
    return "[%s]" % identifier


def assert_read_only(sql):
    stripped = (sql or "").strip()
    first = stripped.split(None, 1)[0].upper() if stripped else ""
    if first not in ("SELECT", "WITH"):
        raise ReadOnlyViolation("语句不以 SELECT/WITH 开头：%s" % stripped[:60])
    match = WRITE_KEYWORDS.search(STRING_LITERAL.sub("''", stripped))
    if match:
        raise ReadOnlyViolation("语句含写关键字 %s：%s" % (match.group(1), stripped[:60]))
    return True


def build_page_query(schema, table, columns, order_by, where=None, params=()):
    """构造 ROW_NUMBER 分页查询。

    返回 (sql, params)。page 参数由调用方用 @start/@end 追加在 params 末尾。
    order_by 必须与 columns 有交集且是合法标识符，保证分页稳定。
    """
    if not columns:
        raise QueryError("columns 不能为空")
    if not order_by:
        raise QueryError("order_by 不能为空，分页必须稳定")

    column_sql = ", ".join(quote(c) for c in columns)
    order_sql = ", ".join(quote(c) for c in order_by)
    unknown = [c for c in order_by if c not in columns]
    if unknown:
        raise QueryError("order_by 不在列清单内：%s" % ", ".join(unknown))

    where_sql = ""
    if where:
        where_sql = " WHERE " + where

    sql = (
        "SELECT * FROM (\n"
        "  SELECT %s,\n"
        "         ROW_NUMBER() OVER (ORDER BY %s) AS rn\n"
        "  FROM %s.%s WITH (NOLOCK)%s\n"
        ") t WHERE t.rn BETWEEN ? AND ?"
    ) % (column_sql, order_sql, quote(schema), quote(table), where_sql)

    assert_read_only(sql)
    return sql, tuple(params)


def build_watermark_query(schema, table, columns, watermark_column, order_by,
                          extra_where=None):
    """按 rowversion 水位取增量。水位用 binary(8) 比较，避免字符串转换歧义。"""
    quote(watermark_column)
    column_sql = ", ".join(quote(c) for c in columns)
    order_sql = ", ".join(quote(c) for c in order_by)
    condition = "CONVERT(binary(8), ?) < %s" % quote(watermark_column)
    if extra_where:
        condition = "(%s) AND (%s)" % (condition, extra_where)
    sql = (
        "SELECT %s FROM %s.%s WITH (NOLOCK) WHERE %s ORDER BY %s"
    ) % (column_sql, quote(schema), quote(table), condition, order_sql)
    assert_read_only(sql)
    return sql
