"""Local CSV export tests; no database connection."""
import csv
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from csv_reports import write_csv, try_write_csv
from main import save_reports


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class ExportTests(unittest.TestCase):
    def test_target_object_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            result = [{"任务编号": "R01", "目标对象": "dbo.Target"}]
            self.assertEqual(save_reports(folder, {}, {}, result), [])
            self.assertEqual(read(folder / "relationship_results.csv")[0]["目标对象"], "dbo.Target")

    def test_extra_and_missing_fields(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "test.csv"
            write_csv(path, [{"a": 1, "extra": 2}, {"a": 3}], ["a", "optional"])
            rows = read(path)
            self.assertEqual(list(rows[0]), ["a", "optional", "extra"])
            self.assertEqual(rows[1]["extra"], "")
            self.assertEqual(rows[0]["extra"], "2")

    def test_later_reports_after_csv_failure(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            import csv_reports
            original = csv_reports.write_csv
            def fail_first(path, rows, fields=None):
                if path.name == "relationship_results.csv":
                    raise OSError("simulated output failure")
                return original(path, rows, fields)
            with mock.patch.object(csv_reports, "write_csv", side_effect=fail_first):
                failures = save_reports(folder, {}, {}, [])
            self.assertEqual(len(failures), 1)
            self.assertTrue((folder / "collection_summary.csv").exists())
            self.assertTrue((folder / "csv_export_errors.json").exists())

    def test_all_failed_outcomes(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            outcomes = {"dbo.A": {"status": "查询失败", "rows": 0, "missing_fields": [],
                                   "reason": "simulated"}}
            self.assertEqual(save_reports(folder, {}, outcomes, []), [])
            self.assertEqual(read(folder / "collection_exceptions.csv")[0]["状态"], "查询失败")
            self.assertTrue((folder / "collection_outcomes.json").exists())

    def test_invalid_row_reported(self):
        with tempfile.TemporaryDirectory() as d:
            failure = try_write_csv(Path(d) / "bad.csv", [None])
            self.assertEqual(failure["type"], "ValueError")


if __name__ == "__main__":
    unittest.main()
