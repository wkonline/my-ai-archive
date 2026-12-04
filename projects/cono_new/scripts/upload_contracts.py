#!/usr/bin/env python3
"""将合同电子版上传到NAS media目录并更新DB attachment字段。

用法：
    python scripts/upload_contracts.py          # 预览（不执行）
    python scripts/upload_contracts.py --apply  # 实际执行
"""
import csv, os, re, sys, subprocess, base64
from collections import defaultdict

BASE = "/Users/wkonline/MyAI/projects/cono_new"
CSV_PATHS = ["/tmp/contracts_2022.csv", "/tmp/contracts_2023_2026.csv"]
NAS_HOST = "cono-nas"
NAS_MEDIA_ROOT = "/volume1/docker/cono_media/contract"
DIRS = {"2022年度":2022,"2023年度":2023,"2024年度":2024,"2025年度":2025,"2026年度":2026}
APPLY = "--apply" in sys.argv

def ssh(cmd_str):
    return subprocess.run(["ssh", NAS_HOST, cmd_str], capture_output=True, text=True)

# ── 加载 DB ───────────────────────────────────────────────────
contracts_by_on = {}
for p in CSV_PATHS:
    if not os.path.exists(p): continue
    with open(p) as f:
        for row in csv.reader(f):
            if row[0] == "year" or not row[0].isdigit(): continue
            y,cid,date_s,onum,cn,cust = int(row[0]),int(row[1]),row[2],int(row[3]),row[4],row[5]
            contracts_by_on[(y,int(onum))] = (cid, cn, cust)

plan = []
for dname, year in DIRS.items():
    dpath = os.path.join(BASE, "合同电子版", dname)
    if not os.path.isdir(dpath): continue
    for fn in sorted(os.listdir(dpath)):
        m = re.match(r'^(\d{7})-', fn)
        if not m: continue
        onum = int(m.group(1))
        ci = contracts_by_on.get((year, onum))
        if not ci: continue
        cid, cn, cust_db = ci
        rel = f"contract/{year}/{fn}"
        plan.append({
            'local': os.path.join(dpath, fn),
            'year': year, 'onum': onum, 'cid': cid,
            'cn': cn, 'cust': cust_db, 'rel': rel,
            'nas_dest': f"{NAS_MEDIA_ROOT}/{rel}",
        })

print(f"待上传: {len(plan)} 条\n")

by_year = defaultdict(list)
for p in plan: by_year[p['year']].append(p)

tag = "[UPLOAD]" if APPLY else "[DRY-RUN]"
for y in [2022,2023,2024,2025,2026]:
    items = by_year[y]
    if not items: continue
    print(f"--- {y}年 ({len(items)} 条) ---")
    for p in items[:20]:
        print(f"  {tag} id={p['cid']:>6}  {os.path.basename(p['local']):<65s}")
    if len(items) > 20:
        print(f"  ... 另有 {len(items)-20} 条")
    print()

if not APPLY:
    print("[提示] 运行 python scripts/upload_contracts.py --apply 执行上传 + 写库")
    sys.exit(0)

# ── 创建目录 ───────────────────────────────────────────────────
years_list = [str(y) for y in [2022,2023,2024,2025,2026]]
cmd = "mkdir -p " + " ".join(f"{NAS_MEDIA_ROOT}/{y}" for y in years_list)
r = ssh(cmd)
if r.returncode != 0:
    print(f"警告 mkdir: {r.stderr[-200:]}")

# ── 逐条上传 ───────────────────────────────────────────────────
ok = fail = skip_existing = 0
for i, p in enumerate(plan):
    fn = os.path.basename(p['local'])
    dest = p['nas_dest']

    # 1. 检查目标是否已存在
    check = ssh(f"[ -f '{dest}' ] && echo EXISTS || echo MISSING")
    if check.stdout.strip() == 'EXISTS':
        print(f"  [SKIP] {fn}"); skip_existing += 1; continue

    # 2. base64 编码本地文件 → SSH pipe → Python解码写入
    with open(p['local'], 'rb') as f:
        b64 = base64.b64encode(f.read()).decode('ascii')
    encoded_len = len(b64)
    payload_size_mb = encoded_len * 1.37 / 1024 / 1024  # 粗略估算

    # Python一行命令：读 stdin base64 解码写到目标路径
    py_write_cmd = (
        f"python3 -c \"import base64,sys;"
        f"data=base64.b64decode(sys.stdin.buffer.read());"
        f"open('{dest}','wb').write(data);"
        f"print('wrote',len(data),'bytes'))\""
    )
    proc = subprocess.run(
        ['ssh', NAS_HOST, py_write_cmd],
        input=b64,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=False  # raw bytes to stdin
    )
    if proc.returncode != 0:
        err = (proc.stderr or b'').decode('utf-8', errors='replace')[-300:]
        print(f"  [FAIL #{i+1}] {fn}: {err}")
        fail += 1
        continue

    # 3. 更新 DB
    db_cmd = (
        f"sudo -n /var/packages/ContainerManager/target/usr/bin/docker exec cono_api "
        f"python manage.py shell --settings=cono_api.settings "
        f"-c \"from api.core import models;models.Contract.objects.filter(id={p['cid']}).update(attachment='{p['rel']}');print('ok')\" 2>&1 | grep -v objects"
    )
    db_r = ssh(db_cmd)
    if 'ok' not in (db_r.stdout + db_r.stderr):
        err_msg = (db_r.stderr or db_r.stdout)[-200:]
        print(f"  [FAIL db #{i+1}] {fn}: {err_msg}")
        fail += 1
        continue

    ok += 1
    if ok % 30 == 0:
        print(f"  进度: {ok}/{len(plan)} ...")

print(f"\n完成: 成功 {ok}, 跳过(已存在) {skip_existing}, 失败 {fail}")
