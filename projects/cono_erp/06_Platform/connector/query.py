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


def keyset_predicate(keys):
    """键集分页的 WHERE 片段。

    (k1 > ?) OR (k1 = ? AND k2 > ?) OR (k1 = ? AND k2 = ? AND k3 > ?) ...
    参数按行优先顺序排列：k1 | k1,k2 | k1,k2,k3 ...
    """
    if not keys:
        raise QueryError("keyset 分页需要至少一个键列")
    clauses = []
    for index in range(1, len(keys) + 1):
        equal_part = " AND ".join("%s = ?" % quote(k) for k in keys[:index - 1])
        greater_part = "%s > ?" % quote(keys[index - 1])
        clause = "(%s AND %s)" % (equal_part, greater_part) if equal_part \
            else "(%s)" % greater_part
        clauses.append(clause)
    return " OR ".join(clauses)


def keyset_param_count(keys):
    return sum(range(1, len(keys) + 1))


def keyset_params(keys, last_values):
    """把上一页末行的键值展开成 WHERE 需要的参数序列。"""
    if len(last_values) != len(keys):
        raise QueryError("键值个数与键列不一致")
    params = []
    for index in range(1, len(keys) + 1):
        params.extend(last_values[:index])
    return tuple(params)


def build_keyset_query(schema, table, columns, keys, limit=2000, first_page=True,
                       extra_where=None):
    """TOP + 键集分页。

    兼容级别 80（SQL Server 2000 语义）下 ROW_NUMBER() 不可用，
    而 TOP (字面量) 一直可用，所以这是这台账套唯一可行的分页方式。
    TOP 必须用字面量：TOP (@变量) 也要兼容级别 90 以上。
    """
    if not columns:
        raise QueryError("columns 不能为空")
    if not keys:
        raise QueryError("keys 不能为空")
    if not isinstance(limit, int) or limit <= 0 or limit > 1000000:
        raise QueryError("limit 必须是 1..1000000 的整数")

    column_sql = ", ".join(quote(c) for c in columns)
    order_sql = ", ".join(quote(k) for k in keys)
    sql = "SELECT TOP %d %s\nFROM %s.%s WITH (NOLOCK)" % (
        limit, column_sql, quote(schema), quote(table))
    conditions = []
    if extra_where:
        conditions.append("(%s)" % extra_where)
    if not first_page:
        predicate = keyset_predicate(keys)
        # 与 extra_where 同时出现时必须加括号：predicate 内部是 OR 组合
        conditions.append("(%s)" % predicate if extra_where else predicate)
    if conditions:
        sql += "\nWHERE " + " AND ".join(conditions)
    sql += "\nORDER BY " + order_sql
    assert_read_only(sql)
    return sql


def build_in_list_query(schema, table, columns, key_column, count):
    """按键批量取行，count 为占位符个数。分块是为了避开 2100 个参数上限。"""
    if not columns:
        raise QueryError("columns 不能为空")
    if count <= 0:
        raise QueryError("count 必须为正数")
    column_sql = ", ".join(quote(c) for c in columns)
    placeholders = ", ".join("?" for _ in range(count))
    sql = "SELECT %s FROM %s.%s WITH (NOLOCK) WHERE %s IN (%s)" % (
        column_sql, quote(schema), quote(table), quote(key_column), placeholders)
    assert_read_only(sql)
    return sql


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
