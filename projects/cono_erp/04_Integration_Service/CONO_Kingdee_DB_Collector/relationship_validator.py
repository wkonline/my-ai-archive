"""Compare collected sample values; never infer confirmed business relationships."""
import collections


def key(row, fields):
    folded = {k.lower(): v for k, v in row.items()}
    values = [folded.get(f.lower()) for f in fields]
    if any(v is None or v == "" for v in values):
        return None
    return tuple(str(v) for v in values)


def validate(tasks, objects, outcomes):
    results = []
    for task in tasks:
        s, t = task["来源对象"], task["目标对象假设"]
        sf, tf = task["来源字段"].split(","), task["目标字段假设"].split(",")
        result = {"任务编号": task["任务编号"], "业务关系假设": task["业务关系假设"],
                  "来源对象": s, "目标对象": t, "来源样本数": len(objects.get(s, [])),
                  "目标样本数": len(objects.get(t, [])), "命中数": 0, "未命中数": 0,
                  "不可比较数": 0, "多匹配数": 0, "状态": "未验证", "原因": ""}
        if len(sf) != len(tf):
            result["原因"] = "候选键字段数不一致"
        elif s not in objects or t not in objects:
            result["原因"] = "一侧未采集或查询失败"
        elif any(f.lower() in {x.lower() for x in outcomes[n]["missing_fields"]}
                 for n, fs in ((s, sf), (t, tf)) for f in fs):
            result["原因"] = "关联字段缺失"
        elif not objects[s] or not objects[t]:
            result["原因"] = "一侧样本为空"
        else:
            counts = collections.Counter(key(r, tf) for r in objects[t])
            counts.pop(None, None)
            for row in objects[s]:
                k = key(row, sf)
                if k is None:
                    result["不可比较数"] += 1
                elif counts[k]:
                    result["命中数"] += 1
                    if counts[k] > 1:
                        result["多匹配数"] += 1
                else:
                    result["未命中数"] += 1
            if result["命中数"]:
                result["状态"] = "部分验证"
                result["原因"] = "仅样本交集，业务语义与完整性待确认"
            elif result["未命中数"]:
                result["状态"] = "关联失败"
                result["原因"] = "当前独立样本无命中，不能排除全库关联"
            else:
                result["原因"] = "来源键为空"
        results.append(result)
    return results
