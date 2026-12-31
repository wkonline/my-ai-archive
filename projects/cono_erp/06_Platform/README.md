# CONO ERP 集成平台（代码）

金蝶 K3 只读集成：Connector 采集 → Core 标准化 → API 对外。
设计文档在 `../05_Platform_Design/`，本目录是可运行代码。
**部署与日常操作看 [`OPERATIONS.md`](OPERATIONS.md)**（装环境、配服务、用界面、排错）。

## 当前进度

| 里程碑 | 内容 | 状态 |
|---|---|---|
| M1 | 骨架：配置、日志、只读连接自检、健康检查、只读探测脚本、字段映射 | **已完成** |
| M2 | 同步核心：全量 / 增量 / 重比对 / 幂等 / 重试 | **已完成** |
| M3 | 调度与命令行入口（`manage.py`） | **已完成** |
| M4 | 数据 API（`/api/v1/*`）+ 鉴权 + 管理界面 | **已完成** |
| M5 | 服务化部署（双 Windows 服务、自启、备份） | 未开始 |

已实现的能力：

- 只读探测脚本（可单文件发给 DBA，不读业务数据）
- 配置加载（密码只从环境变量取，拒绝 `sa`）
- 日志（按天轮转，带 run_id）
- 源库连接 + 三道只读防线
- `ROW_NUMBER` 分页查询构造（兼容 SQL Server 2008）
- 15 个实体的源对象白名单（表、主键、水位列）
- 字段映射 YAML 自动生成（`config/mappings/`）
- 健康检查 `/health`、`/health/deep`
- 同步核心：全量、增量（rowversion 水位）、无水位实体自动全量重比对、
  幂等 upsert、软删除、失败重试（指数退避）、运行与错误记录
- 命令行：`init-db` / `sync` / `status` / `serve` / `api`
- 数据 API：产品、客户、供应商、仓库、库存、销售订单（含明细）
- 标准化层：金蝶列名 → 对外字段名，映射来自 `config/mappings/*.yaml`
- 管理界面：仪表盘、同步任务、数据浏览、运行历史、错误、字段映射、日志、设置 + 审计
- 局域网访问：默认监听 `0.0.0.0`，启动日志给出可访问地址，网段白名单，
  可选 CORS，附 Windows 脚本：`fix_lan.bat`（一键改配置并重启）、
  `open_firewall.bat`（放行端口）、`check_lan.bat`（诊断）、
  `start_api.bat` / `restart_api.bat` / `start_sync.bat`（启停）、
  `check_key.py`（密钥自查）
- 334 个单元测试

## 使用

```bash
# 1. 准备配置（密码只放环境变量）
cp config/config.example.ini config/config.ini
# 注意：下面四个值要换成真实密码，别照抄
export CONO_ERP_SOURCE_PASSWORD=...
export CONO_ERP_TARGET_PASSWORD=...

# 2. 在平台库建表
python manage.py init-db

# 3. 同步
python manage.py sync --entity product --mode full
python manage.py sync --all

# 4. 查看状态
python manage.py status

# 5. 常驻调度（Windows Service 的入口就是这条）
python manage.py serve
```

### 没有 SQL Server 也能跑（macOS / 本地演示）

平台库可以用 sqlite 顶替，只为看界面和接口长什么样：

```bash
cp config/config.local.example.ini config/config.local.ini
export CONO_ERP_ADMIN_KEY=demo CONO_ERP_API_KEY=demo
python manage.py --config config/config.local.ini init-db
python tools/seed_demo.py --config config/config.local.ini --rows 30
python manage.py --config config/config.local.ini api
```

浏览器开 `http://127.0.0.1:8001/admin`，密钥 `demo`。
`seed_demo.py` 的连接串不是 sqlite 就拒绝执行，不会误写生产库。
Mac 上装 ODBC 驱动、连真实库的完整步骤见 `OPERATIONS.md` 第七节。

## 数据 API

```bash
uvicorn api.main:app --host 0.0.0.0 --port 8001
```

除 `/health` 外都要带 `X-API-Key` 头。

| 端点 | 说明 |
|---|---|
| `GET /api/v1/products` | 产品列表，支持 `search`、`code`、`name`、分页 |
| `GET /api/v1/products/{source_key}` | 产品详情 |
| `GET /api/v1/customers` | 客户列表，支持 `search`、`code` |
| `GET /api/v1/customers/{source_key}` | 客户详情 |
| `GET /api/v1/suppliers` | 供应商列表 |
| `GET /api/v1/warehouses` | 仓库列表 |
| `GET /api/v1/inventory?warehouse=&item=` | 库存，按仓库和产品过滤 |
| `GET /api/v1/sales-orders` | 销售订单主表 + 明细，支持 `customer`、`date_from`、`date_to` |
| `GET /api/v1/sales-orders/{source_key}` | 订单详情 |

返回结构统一为 `{items, total, page, page_size}`。
字段名用映射表的 `target_field`（`code`、`name`、`qty`、`bill_no` 等），
不带出金蝶原始列名。

## 管理界面

与 API 同一个进程，地址 `/admin`。

```bash
python manage.py api                 # 用配置里的 host/port
python manage.py api --port 8080     # 临时改端口
```

登录用管理密钥（环境变量 `CONO_ERP_ADMIN_KEY`），登录后写 8 小时 HttpOnly Cookie。

| 页面 | 内容 |
|---|---|
| `/admin` | 仪表盘：五个汇总数字 + 最近 5 次运行 + 最近 5 条错误 |
| `/admin/sync` | 同步任务：15 个实体的状态表，可选模式手动触发 |
| `/admin/data` | 数据浏览：按实体查标准化结果，支持搜索与分页 |
| `/admin/runs` | 运行历史：最近 100 次运行，含各阶段行数与错误 |
| `/admin/errors` | 错误明细（同实体同表同键只留最新一条） |
| `/admin/mappings` | 字段映射：源列 → 对外字段，标出待确认项 |
| `/admin/logs` | 日志尾部，可选 100 / 200 / 500 / 1000 行 |
| `/admin/settings` | 系统设置：生效配置只读展示（密码只显示是否设置）+ 最近审计 |

登录、登出、手动同步都会写 `audit_log`，审计失败只记日志、不阻断操作。

手动同步在后台线程执行，页面立刻返回并提示“已提交同步任务”。

升级后如果新增了表（例如 `audit_log`），先跑一次 `python manage.py init-db`：
建表用的是 `create_all`，已存在的表不会动，只补缺的。
引擎还没建起来就失败（配置错、平台库连不上）时，也会补记一条失败运行，
不会只留一段堆栈在控制台。

同步语义：

- `--mode auto`（默认）：实体有 rowversion 水位列走增量，没有则全量重比对
- 重复执行不产生重复记录，内容未变计为 `unchanged`
- 源端删除的行做软删除，不物理删除，可追溯
- 失败自动重试，耗尽后运行标记 `failed` 并写入 `sync_error`

## 目录

```
06_Platform/
├── manage.py                # CLI：init-db / sync / status / serve / api
├── OPERATIONS.md            # 部署与日常操作手册
├── tools/
│   ├── probe_kingdee.py     # 只读探测：版本、权限、对象、主键、水位、行数漂移
│   ├── probe.bat            # Windows 启动脚本
│   ├── probe.sh             # macOS / Linux 启动脚本
│   ├── gen_mapping.py       # 从 03_Data_Mapping 生成字段映射 YAML
│   ├── seed_demo.py         # 往本地 sqlite 灌演示数据（只肯写 sqlite）
│   ├── check_conn.py        # 连通性自检：驱动、配置、源库、平台库
│   ├── deploy_push.py       # 推送到另一台 Windows（Windows 用 robocopy，Mac 用 SMB + rsync）
│   └── deploy.bat           # 上面那个脚本的 Windows 包装
├── connector/               # ① 采集层
│   ├── objects.py           # 源对象白名单（表 / 主键 / 水位列 / 模式）
│   ├── query.py             # ROW_NUMBER 分页 + 只读校验 + 标识符白名单
│   └── source.py            # 只读连接、自检、分页读取
├── core/                    # ② 标准化与同步层
│   ├── settings.py          # 配置
│   ├── store.py             # 平台库读写：幂等 upsert、运行记录、错误、审计
│   ├── sync.py              # 全量 / 增量同步引擎、重试
│   ├── mapping.py           # 字段映射加载与合并
│   ├── query_service.py     # 对外数据投影
│   ├── scheduler.py         # 按间隔调度
│   └── logging_setup.py     # 日志
├── api/                     # ③ API 与管理界面
│   ├── main.py              # FastAPI 数据接口 + 健康检查
│   ├── admin.py             # 八个管理页面
│   ├── security.py          # 密钥比较、Cookie 摘要
│   └── templates/*.html
├── config/
│   ├── config.example.ini
│   ├── config.local.example.ini  # 本地演示：sqlite 当平台库
│   └── mappings/*.yaml      # 自动生成，勿手改
├── tests/                   # 334 个单元测试，不需要数据库
└── requirements.txt         # 已按 Windows 7 + Python 3.8 锁定
```

## 快速开始

### 1. 只读探测（先做这一步）

前提：这台机器能访问 `192.168.1.201:1433`。先花 5 秒确认：

```bash
nc -z -v 192.168.1.201 1433     # macOS/Linux；能连会显示 succeeded
```

连不上就别往下走，说明机器不在金蝶那个网段，改用有权限的机器。

#### macOS / Linux

```bash
cd tools
./probe.sh --dry-run        # 只打印 SQL，不连库，送审用（不需要任何依赖）
./probe.sh --self-test      # 用合成数据看报告长什么样（不需要任何依赖）
./probe.sh                  # 真跑，提示输入只读账号密码
```

真跑前要先装驱动，两种方式，推荐第一种：

```bash
# 方式一：pymssql —— 自带 FreeTDS，不需要 brew，不需要 ODBC 驱动
python3 -m pip install pymssql

# 方式二：pyodbc + 微软 ODBC 驱动（需要能访问 GitHub 装 brew tap）
python3 -m pip install pyodbc
brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release
ACCEPT_EULA=Y brew install microsoft/mssql-release/msodbcsql17 unixodbc
```

`--backend auto`（默认）会自动选：装了 ODBC 驱动就用 pyodbc，否则退回 pymssql。
也可以显式指定 `--backend pymssql`。国内网络访问不了 github.com 时，
`brew tap` 会失败，直接用方式一即可。

pyodbc 装不上 msodbcsql17 时还有 FreeTDS 兜底：`brew install freetds`，
然后 `./probe.sh --driver FreeTDS`（连接串会自动补 `TDS_Version=7.2`）。

装完先确认驱动被认到：

```bash
./probe.sh --list-drivers     # 列出已安装驱动，并显示将自动选用哪一个
```

驱动名不用手填：脚本会从已安装驱动里按 `18 > 17 > 13 > Native Client > FreeTDS`
的顺序自动挑。对着 SQL Server 2008，连接串会自动带 `Encrypt=no;TrustServerCertificate=yes`，
否则微软新驱动会因为自签证书直接连不上。

如果手上只有 `sa` 或 `db_owner` 账号、暂时申请不到只读账号，可加 `--allow-admin`
先跑一次探测（脚本仍然只执行 SELECT，但报告会把账号标为不合规）。

#### Windows

只需要两个文件，拷到目标机器同一个文件夹即可（U 盘、共享盘、微信都行）：

```
tools\probe_kingdee.py
tools\probe.bat
```

1. 装 Python 3.8+，安装时勾选 `Add Python to PATH`，装完重开命令行窗口。
   验证：`python --version` 能打印版本号才算装好
2. 依次执行：

```bat
probe.bat --list-drivers     :: 确认驱动；金蝶服务器一般自带 SQL Server Native Client
probe.bat --dry-run          :: 只打印 SQL，不连库
probe.bat --user cono_erp_ro :: 真跑，提示输入密码
probe.bat --exact-counts     :: 额外做精确计数（会扫表，耗时更长）
```

如果就在金蝶服务器本机跑，加 `--server .`，免去网络和防火墙问题：

```bat
probe.bat --server . --user cono_erp_ro
```

驱动由脚本自动挑选：有 ODBC 驱动用 pyodbc，否则退回 pymssql。
`pyodbc` 装不上（无外网）时，在国内镜像下重试：

```bat
python -m pip install pyodbc -i https://pypi.tuna.tsinghua.edu.cn/simple
```

`probe.bat` 内部是纯 ASCII、不带 `chcp`。批处理里写中文或切换代码页会让
cmd.exe 的解析位置错乱，把注释当成命令执行——这个坑已经踩过，别再往里加中文。

完全离线的机器，先在能上网的机器下载 wheel 再拷过去：

```bash
pip download pyodbc --only-binary=:all: --platform win_amd64 --python-version 38 -d wheels
# 拷到目标机后：
python -m pip install --no-index --find-links=wheels pyodbc
```

驱动默认按平台选：Windows 用 `SQL Server Native Client 10.0`，
macOS/Linux 用 `ODBC Driver 17 for SQL Server`，可用 `--driver` 覆盖。

输出 `tools/probe_reports/probe_<时间>.md`，直接回答方案里的 B1/B3/T7/T8。

### 2. 生成字段映射

```bash
python tools/gen_mapping.py
```

读取 `../03_Data_Mapping/business_field_mapping.csv`，按 15 个实体输出 YAML。
`status` 取值：`confirmed` 语义明确、`pending` 待业务确认、`raw` 原样透传、`unmapped` 未映射。
`pending` 的项与 `05_待确认事项确认单.md` 的 A1–A5 一一对应。

### 3. 跑 API

```bash
cp config/config.example.ini config/config.ini   # 按需修改
python -m uvicorn api.main:app --port 8001
curl localhost:8001/health
curl localhost:8001/health/deep
```

`/health/deep` 在未配置或连不上时会返回 `degraded` 而不是 500，便于监控直接判断。

### 4. 跑测试

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -t .
```

测试全部离线运行：不连金蝶库、不需要 SQL Server。

## 只读保障（三道防线）

| 层 | 措施 | 代码位置 |
|---|---|---|
| 账号 | 拒绝 `sa`；连接后检查 `db_owner`/`sysadmin`/`db_datawriter`/`INSERT`/`UPDATE`/`DELETE`/`ALTER`，命中即断开 | `source.assert_read_only_login` |
| 会话 | `READ UNCOMMITTED` + 查询带 `WITH (NOLOCK)`，不锁金蝶业务表 | `source.connect`、`query.build_page_query` |
| 语句 | 每条 SQL 执行前校验：必须以 `SELECT`/`WITH` 开头，且不含写关键字（字符串字面量已剥离，避免权限名误判） | `query.assert_read_only` |

## 两个容易踩的坑（已在代码里处理）

1. **SQL Server 2008 没有 `OFFSET/FETCH`**，分页统一用 `ROW_NUMBER()`，`tests/test_query.py` 有断言防止被改回去。
2. **`timestamp` 是 rowversion 不是日期**，一律转十六进制字符串保存，`tests/test_mapping.py` 断言 `timestamp` 列的转换器必须是 `rowversion_hex`。

## 待办（按里程碑）

- M5：NSSM 双服务（同步 + API）、开机自启、备份与监控脚本
