"""Resolve catalog objects and columns using SQL Server 2008 catalog views."""
from dataclasses import dataclass


@dataclass
class Resolution:
    state: str
    schema: str = ""
    name: str = ""
    kind: str = ""
    columns: dict = None
    candidates: tuple = ()


def resolve_object(db, schema, name):
    # A catalog miss cannot distinguish absence from metadata not visible here.
    matches = db.fetch(
        "SELECT s.name AS schema_name, o.name AS object_name, "
        "o.object_id AS object_id, o.type AS object_type "
        "FROM sys.objects AS o INNER JOIN sys.schemas AS s ON s.schema_id = o.schema_id "
        "WHERE o.name = ? AND o.type IN ('U', 'V') AND o.is_ms_shipped = 0",
        (name,))
    if not matches:
        return Resolution("未能确认对象")
    exact = [r for r in matches if r["schema_name"] == schema and r["object_name"] == name]
    if not exact:
        folded = [r for r in matches if r["schema_name"].lower() == schema.lower()
                  and r["object_name"].lower() == name.lower()]
        if len(folded) == 1:
            exact = folded
    if len(exact) != 1:
        return Resolution("Schema 不匹配", candidates=tuple(
            r["schema_name"] + "." + r["object_name"] for r in matches))
    obj = exact[0]
    rows = db.fetch(
        "SELECT c.name AS column_name, TYPE_NAME(c.user_type_id) AS data_type "
        "FROM sys.columns AS c WHERE c.object_id = ? ORDER BY c.column_id",
        (obj["object_id"],))
    columns = {r["column_name"].lower(): (r["column_name"], r["data_type"])
               for r in rows}
    if not columns:
        return Resolution("字段元数据未能确认", obj["schema_name"], obj["object_name"],
                          obj["object_type"], {})
    return Resolution("已识别", obj["schema_name"], obj["object_name"],
                      obj["object_type"], columns)
