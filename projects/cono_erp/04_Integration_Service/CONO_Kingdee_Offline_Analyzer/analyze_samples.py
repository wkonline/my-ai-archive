# -*- coding: utf-8 -*-
"""Analyze locally supplied JSON samples. No database access."""
import argparse
import collections
import csv
import datetime
import json
import logging
from pathlib import Path


def read_tasks(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def sample_key(row, fields):
    if not isinstance(row, dict) or any(f not in row for f in fields):
        return None, "missing_field"
    values = [row[f] for f in fields]
    if any(v is None or v == "" for v in values):
        return None, "null_or_empty"
    if any(isinstance(v, (dict, list, bool)) for v in values):
        return None, "unsupported_value"
    return tuple(str(v) for v in values), None


def analyze(task, objects):
    source = task["来源对象"]
    target = task["目标对象假设"]
    sf = task["来源字段"].split(",")
    tf = task["目标字段假设"].split(",")
    result = {
        "任务编号": task["任务编号"], "业务关系假设": task["业务关系假设"],
        "来源对象": source, "目标对象假设": target,
        "来源样本数": 0, "目标样本数": 0, "命中数": 0, "未命中数": 0,
        "多匹配数": 0, "不可比较数": 0, "零值来源数": 0, "零值目标数": 0, "异常原因": "",
        "状态": "待业务验证"
    }
    if len(sf) != len(tf):
        result["异常原因"] = "key_arity_mismatch"
        return result
    if source not in objects or target not in objects:
        result["异常原因"] = "object_samples_missing"
        return result
    sr, tr = objects[source], objects[target]
    if not isinstance(sr, list) or not isinstance(tr, list):
        result["异常原因"] = "invalid_sample_list"
        return result
    result["来源样本数"], result["目标样本数"] = len(sr), len(tr)
    reasons = collections.Counter()
    target_keys = collections.Counter()
    for row in tr:
        key, reason = sample_key(row, tf)
        if reason:
            reasons["target_" + reason] += 1
        else:
            if "0" in key:
                result["零值目标数"] += 1
            target_keys[key] += 1
    for row in sr:
        key, reason = sample_key(row, sf)
        if reason:
            result["不可比较数"] += 1
            reasons["source_" + reason] += 1
        else:
            if "0" in key:
                result["零值来源数"] += 1
            if target_keys[key]:
                result["命中数"] += 1
                if target_keys[key] > 1:
                    result["多匹配数"] += 1
            else:
                result["未命中数"] += 1
    if not sr or not tr:
        reasons["empty_sample"] += 1
    result["异常原因"] = "; ".join("{}={}".format(k, v) for k, v in sorted(reasons.items()))
    return result


def main():
    parser = argparse.ArgumentParser(description="Analyze supplied local JSON samples")
    parser.add_argument("--samples", required=True, type=Path)
    parser.add_argument("--tasks", type=Path, default=Path(__file__).parent / "10_关联关系验证任务.csv")
    parser.add_argument("--output", type=Path, default=Path("CONO_Kingdee_Sample_Reports"))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    handler = logging.FileHandler(str(args.output / ("analysis_" + stamp + ".log")), encoding="utf-8")
    logging.basicConfig(handlers=[handler], level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")
    try:
        with args.samples.open(encoding="utf-8-sig") as stream:
            objects = json.load(stream)["objects"]
        if not isinstance(objects, dict):
            raise ValueError("objects must be a dictionary")
        tasks = read_tasks(args.tasks)
        results = []
        for task in tasks:
            result = analyze(task, objects)
            results.append(result)
            logging.info("task=%s source_rows=%s target_rows=%s matches=%s misses=%s reasons=%s",
                         result["任务编号"], result["来源样本数"], result["目标样本数"],
                         result["命中数"], result["未命中数"], result["异常原因"])
        with (args.output / ("relations_" + stamp + ".json")).open("w", encoding="utf-8") as stream:
            json.dump({"results": results, "note": "Sample overlap is not proof of a business relationship."},
                      stream, ensure_ascii=False, indent=2)
        if results:
            with (args.output / ("relations_" + stamp + ".csv")).open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(results[0]))
                writer.writeheader()
                writer.writerows(results)
        logging.info("Completed tasks=%s", len(results))
        print("Completed. Output:", args.output)
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logging.error("Analysis failed: %s", type(exc).__name__)
        print("Analysis failed:", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
