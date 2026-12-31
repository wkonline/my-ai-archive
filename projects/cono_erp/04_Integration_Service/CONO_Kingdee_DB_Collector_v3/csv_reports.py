"""CSV export with stable headers and optional fields."""
import csv
import logging


def write_csv(path, rows, fields=None):
    rows = list(rows)
    headers = list(dict.fromkeys(fields or []))
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("CSV row must be a dictionary")
        for field in row:
            if field not in headers:
                headers.append(field)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=headers, restval="")
        writer.writeheader()
        writer.writerows(rows)


def try_write_csv(path, rows, fields=None):
    """Return a failure record so other reports can still be written."""
    try:
        write_csv(path, rows, fields)
        return None
    except (OSError, ValueError, TypeError, csv.Error) as exc:
        logging.exception("CSV export failed: %s", path.name)
        return {"file": path.name, "error": str(exc), "type": type(exc).__name__}
