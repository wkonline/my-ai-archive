#!/usr/bin/env python3
import csv, os, re, sys
from collections import defaultdict, Counter

BASE = "/Users/wkonline/MyAI/projects/cono_new"
CSV_PATHS = ["/tmp/contracts_2022.csv", "/tmp/contracts_2023_2026.csv"]
DIRS = {"2022年度":2022,"2023年度":2023,"2024年度":2024,"2025年度":2025,"2026年度":2026}
APPLY = "--apply" in sys.argv

def sanitize(s):
    return re.sub(r'[\\/:*?"<>|\s]', '_', s)

KEY_MAP = {'电源技术协议':'b','技术协议':'a','附件':'a'}

contracts_by_on = {}
for p in CSV_PATHS:
    if not os.path.exists(p): continue
    with open(p) as f:
        for row in csv.reader(f):
            if row[0] == "year" or not row[0].isdigit(): continue
            y,cid,date_s,onum,cn,cust = int(row[0]),int(row[1]),row[2],int(row[3]),row[4],row[5]
            contracts_by_on[(y,int(onum))] = (cid,cn,cust)

rename_pairs, skip_items = [], []

for dname, year in DIRS.items():
    dpath = os.path.join(BASE, "合同电子版", dname)
    if not os.path.isdir(dpath): continue
    items = []
    for fn in sorted(os.listdir(dpath)):
        ext = os.path.splitext(fn)[1].lower()
        bn = os.path.splitext(fn)[0]
        m = re.match(r'^(\d+)', bn)
        seq_num = int(m.group(1)) if m else None
        rest = bn[m.end():].strip('-') if m else bn
        cust_raw = re.split(r'[—]+', rest, maxsplit=1)[0].rstrip('.') if rest else ''
        items.append((fn, ext, seq_num, cust_raw))

    planned = []
    for (fn, ext, seq_num, cust_raw) in items:
        bn = os.path.splitext(fn)[0]
        m = re.match(r'^(\d+)', bn)
        if seq_num is None:
            skip_items.append((dname, fn, '无法提取序号')); continue
        order_number = int(str(year)+str(seq_num).zfill(3))
        ci = contracts_by_on.get((year, order_number))
        if ci is None:
            skip_items.append((dname, fn, f'order={order_number} 未找到')); continue
        cid, cn, cust_db = ci
        final_cust = cust_db or cust_raw
        name_part = sanitize(final_cust) if final_cust else ''
        cnt = sum(1 for (_,_,s,_) in items if s == seq_num)
        suffix = ''
        if cnt > 1:
            rc = re.split(r'[—]+', rest, maxsplit=1)[0].rstrip('.')
            mk = next((v for k,v in KEY_MAP.items() if k in rc), None)
            suffix = f'-{mk}' if mk else '-2'
        planned.append((fn, ext, order_number, cn, suffix, name_part))

    tgt_counts = Counter()
    for p in planned: tgt_counts[f'{p[2]}-{p[3]}{p[4]}-{p[5]}{p[1]}'] += 1
    dup_targets = {k for k,v in tgt_counts.items() if v>1}
    used = set()
    for (fn, ext, onum, cn, suffix, name_part) in planned:
        raw = f'{onum}-{cn}{suffix}-{name_part}{ext}'
        if raw in dup_targets and raw in used:
            base = f'{onum}-{cn}{suffix}-{name_part}'
            i = 2
            while True:
                c = f'{base}-{i}{ext}'
                if c not in used: break
                i += 1
            new_name = c
        else:
            new_name = raw
        used.add(new_name)
        rename_pairs.append((os.path.join(dpath, fn), os.path.join(dpath, new_name)))

print(f"共 {len(rename_pairs)} 条重命名, {len(skip_items)} 条跳过\n")
if not APPLY: print("[预览模式]\n")
else: print("[执行模式]\n")

for dname in ["2022年度","2023年度","2024年度","2025年度","2026年度"]:
    items = [(old,new) for old,new in rename_pairs if os.path.basename(os.path.dirname(old))==dname]
    if not items: continue
    print(f"--- {dname} ({len(items)} 条) ---")
    tag = "[RENAME]" if APPLY else "[DRY-RUN]"
    for old, new in items:
        print(f"  {tag} {os.path.basename(old):<55s} -> {os.path.basename(new)}")
    print()

if skip_items:
    print("--- 跳过 ---")
    for dname, fn, reason in skip_items:
        print(f"  [SKIP] [{dname}] {fn}  ->  {reason}")
    print()

if APPLY:
    ok = fail = 0
    for old, new in rename_pairs:
        try:
            if os.path.exists(new): print(f"  [ERROR] 目标已存在: {new}"); fail+=1; continue
            os.rename(old, new); ok+=1
        except Exception as e:
            print(f"  [ERROR] {os.path.basename(old)}: {e}"); fail+=1
    print(f"\n完成: 成功 {ok}, 失败 {fail}")
else:
    print("运行 python scripts/rename_contracts.py --apply 执行实际重命名")
