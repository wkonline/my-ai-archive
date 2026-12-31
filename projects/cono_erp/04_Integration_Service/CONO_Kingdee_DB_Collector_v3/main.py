# -*- coding: utf-8 -*-
"""Kingdee business sample collector."""
import argparse
import configparser
import csv
import datetime
import json
import logging
from pathlib import Path
import subprocess
import sys

from db_connector import Database
from sample_collector import collect
from error_reporting import exception_details
from relationship_validator import validate
from csv_reports import try_write_csv

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "inputs"


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_plan(priority="P1", table=None):
    # Plan document is retained for review. CSVs supply the collection fields.
    (INPUT / "08_业务关系验证计划.md").read_text(encoding="utf-8-sig")
    fields = read_csv(INPUT / "09_待读取字段清单.csv")
    tasks = read_csv(INPUT / "10_关联关系验证任务.csv")
    tasks = [r for r in tasks if priority == "all" or r["优先级"] == priority]
    all_objects = {r["对象"] for r in fields}
    if table:
        if table not in all_objects:
            raise ValueError("Table is not in the collection plan")
        tasks = [r for r in tasks if table in (r["来源对象"], r["目标对象假设"])]
        selected = {table}
    else:
        selected = {r[k] for r in tasks for k in ("来源对象", "目标对象假设")}
    plan = {}
    for row in fields:
        name = row["对象"]
        if name in selected:
            plan.setdefault(name, []).append(row["字段"])
    if set(plan) != selected:
        raise ValueError("A task object is missing from the field plan")
    return {n: list(dict.fromkeys(fs)) for n, fs in plan.items()}, tasks


def save_reports(folder, objects, outcomes, results):
    failures = []

    def export(name, rows, fields=None):
        failure = try_write_csv(folder / name, rows, fields)
        if failure:
            failures.append(failure)

    (folder / "samples.json").write_text(
        json.dumps({"objects": objects}, ensure_ascii=False, indent=2), encoding="utf-8")
    (folder / "collection_outcomes.json").write_text(
        json.dumps(outcomes, ensure_ascii=False, indent=2), encoding="utf-8")
    export("relationship_results.csv", results, [
        "任务编号", "业务关系假设", "来源对象", "目标对象", "来源样本数", "目标样本数",
        "命中数", "未命中数", "不可比较数", "多匹配数", "状态", "原因"])
    export("collection_summary.csv",
           [{"对象": n, "状态": v["status"], "样本数": v["rows"],
             "缺失字段": ",".join(v["missing_fields"]), "异常原因": v["reason"],
             "元数据状态": v.get("metadata_state", ""), "实际Schema": v.get("actual_schema", ""),
             "实际对象": v.get("actual_object", ""), "其他候选": ",".join(v.get("candidates", []))}
            for n, v in outcomes.items()],
           ["对象", "状态", "样本数", "缺失字段", "异常原因", "元数据状态", "实际Schema", "实际对象", "其他候选"])
    export("collection_exceptions.csv",
           [{"对象": n, "状态": v["status"], "缺失字段": ",".join(v["missing_fields"]),
             "异常原因": v["reason"]}
            for n, v in outcomes.items() if v["status"] != "成功"],
           ["对象", "状态", "缺失字段", "异常原因"])
    for name, rows in objects.items():
        if rows:
            export(name + ".csv", rows)
    if failures:
        (folder / "csv_export_errors.json").write_text(
            json.dumps(failures, ensure_ascii=False, indent=2), encoding="utf-8")
    return failures

def main():
    parser = argparse.ArgumentParser(description="Kingdee business sample collector")
    parser.add_argument("--config", type=Path, default=ROOT / "config.ini")
    parser.add_argument("--test-connection", action="store_true")
    parser.add_argument("--table", help="Exact dbo.table from the field plan")
    parser.add_argument("--priority", choices=("P1", "all"), default="P1")
    parser.add_argument("--no-analyze", action="store_true")
    args = parser.parse_args()
    config = configparser.ConfigParser(interpolation=None)
    if not config.read(str(args.config), encoding="utf-8"):
        print("Missing config.ini. Copy config.example.ini to config.ini.")
        return 2
    section = config["database"]
    driver, username = section["driver"], section["username"].strip()
    if not username:
        print("Set username in config.ini.")
        return 2
    try:
        limit = config.getint("collection", "sample_limit", fallback=20)
        timeout = config.getint("database", "timeout_seconds", fallback=15)
        if not 1 <= limit <= 1000 or timeout < 1:
            raise ValueError("Invalid limit or timeout")
        plan, tasks = load_plan(args.priority, args.table)
    except (ValueError, KeyError, OSError) as exc:
        print("Plan/config error:", exception_details(exc))
        return 2
    output = Path(config.get("collection", "output_directory", fallback="CONO_Kingdee_Sample_Reports"))
    if not output.is_absolute():
        output = ROOT / output
    folder = output / datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True, exist_ok=False)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(str(folder / "execution.log"), encoding="utf-8"),
                                  logging.StreamHandler()])
    db = Database(driver, username, timeout)
    try:
        status = db.connect()
        logging.info("Connected to %s", status["database_name"])
        if args.test_connection:
            return 0
        objects, outcomes = collect(db, plan, limit)
        results = validate(tasks, objects, outcomes)
        failures = save_reports(folder, objects, outcomes, results)
        if failures:
            logging.warning("CSV exports failed: %s", len(failures))
        logging.info("Reports saved to %s", folder)
    except Exception as exc:
        logging.error("Collection failed:\n%s", exception_details(exc, db.redactions))
        return 1
    finally:
        db.close()
        logging.info("Connection closed")
    analyzer = ROOT.parent / "CONO_Kingdee_Offline_Analyzer" / "analyze_samples.py"
    if not args.no_analyze and analyzer.is_file():
        rc = subprocess.call([sys.executable, str(analyzer), "--samples", str(folder / "samples.json"),
                              "--tasks", str(INPUT / "10_关联关系验证任务.csv"),
                              "--output", str(folder / "offline_analysis")])
        logging.info("Offline analyzer exit code %s", rc)
        if rc:
            return 1
    elif not args.no_analyze:
        logging.info("Offline analyzer not found; samples.json is ready for it.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
