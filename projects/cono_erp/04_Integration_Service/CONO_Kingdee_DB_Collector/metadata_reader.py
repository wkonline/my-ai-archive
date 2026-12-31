"""Read catalog names for objects in the collection plan."""
def read_columns(db, schema, table):
    rows = db.fetch(
        "SELECT COLUMN_NAME, DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS "
        "WHERE TABLE_SCHEMA = ? AND TABLE_NAME = ? ORDER BY ORDINAL_POSITION",
        (schema, table))
    return {r["COLUMN_NAME"].lower(): (r["COLUMN_NAME"], r["DATA_TYPE"].lower())
            for r in rows}
