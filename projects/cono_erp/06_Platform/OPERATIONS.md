# 运行手册

从零到跑起来，以及日常怎么用。所有命令都在 `06_Platform` 目录下执行。

---

## 一、第一次部署

### 1. 准备环境

| 项 | 要求 |
|---|---|
| 操作系统 | Windows 7 SP1 及以上（Win7 只能用 Python 3.8） |
| Python | 3.8（Win7 的上限）；Windows 10 / Server 2016+ 用 3.9–3.11 也可以，依赖已验证能装上。装的时候勾上 "Add Python to PATH" |
| 金蝶侧 | 只读账号 `cono_erp_reader` 已按 `05_Platform_Design/06_只读账号创建脚本.sql` 建好 |
| 平台库 | 独立 SQL Server 实例上的空库 `ConoErp`，**不要放在金蝶实例上** |
| 驱动 | 源库用 `SQL Server Native Client 10.0`（金蝶机器上一般已有）；平台库用 `ODBC Driver 17 for SQL Server` |

### 2. 装依赖

```cmd
cd 06_Platform
python -m pip install -r requirements.txt
```

验证装对了：

```cmd
python -c "import pyodbc; print(pyodbc.drivers())"
```

输出里要能看到 `SQL Server Native Client 10.0` 和 `ODBC Driver 17 for SQL Server`。
缺哪个就去装哪个，驱动没装好，后面连库一定失败。

### 2.5 装完先自检

```cmd
python tools\check_conn.py
```

它一次告诉你：Python 位数、装了哪些 ODBC 驱动、配置读到什么、源库通不通、
平台库通不通、库里有几张表。哪一步不对会直接指出来，比等到同步失败再去猜快得多。

输出里"源库不可用"是正常的——第 3 步还没填配置。

### 3. 写配置文件

```cmd
copy config\config.example.ini config\config.ini
```

然后编辑 `config\config.ini`，重点改这几处：

```ini
[source]
server = 192.168.1.201
database = AIS20240315112719
driver = SQL Server Native Client 10.0
user = cono_erp_reader
password_env = CONO_ERP_SOURCE_PASSWORD

[target]
server = 192.168.1.50\CONOERP     ; 平台库所在机器，不是金蝶那台
database = ConoErp
driver = ODBC Driver 17 for SQL Server
user = cono_erp_app
password_env = CONO_ERP_TARGET_PASSWORD

[api]
host = 0.0.0.0
port = 8001
api_key_env = CONO_ERP_API_KEY
admin_key_env = CONO_ERP_ADMIN_KEY
allowed_networks = 192.168.1.0/24
```

**密码不写进配置文件**，只写环境变量名。配置文件可以进版本库、可以发给别人看，
密码不行。

### 4. 设环境变量

四个变量，缺一个都有明确报错：

| 变量 | 用途 | 谁需要 |
|---|---|---|
| `CONO_ERP_SOURCE_PASSWORD` | 金蝶只读账号密码 | 同步服务 |
| `CONO_ERP_TARGET_PASSWORD` | 平台库账号密码 | 同步服务 + API |
| `CONO_ERP_API_KEY` | 网站调用数据接口的密钥 | API |
| `CONO_ERP_ADMIN_KEY` | 管理界面登录密钥 | API |

临时会话（关窗口就没了，适合先试跑）：

```cmd
set CONO_ERP_SOURCE_PASSWORD=只读账号密码
set CONO_ERP_TARGET_PASSWORD=平台库密码
set CONO_ERP_API_KEY=随便一串长随机串
set CONO_ERP_ADMIN_KEY=另一串长随机串
```

做成系统环境变量（服务启动时能读到，正式部署用这个）：

```cmd
setx CONO_ERP_SOURCE_PASSWORD "只读账号密码" /M
setx CONO_ERP_TARGET_PASSWORD "平台库密码" /M
setx CONO_ERP_API_KEY "网站用的密钥" /M
setx CONO_ERP_ADMIN_KEY "管理界面密钥" /M
```

`/M` 表示机器级，需要管理员权限。设完**要重新打开命令行**才生效。

**引号里是占位符，要换成真实的值。** 直接照抄会把"平台库密码"这四个字
当成密码存进去，后面连库会报"登录失败"。

顺手确认一下设进去的是什么（新开的窗口里执行）：

```cmd
echo %CONO_ERP_TARGET_PASSWORD%
```

输出还是中文占位符，就说明没换。

密钥建议用随机 ASCII 串。中文密钥能登录（Cookie 存的是摘要），
但 `X-Admin-Key`、`X-API-Key` 这类 HTTP 头装不下中文，脚本调用会失败。

生成随机密钥：

```cmd
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 5. 建表

```cmd
python manage.py init-db
```

期望输出：`平台库已就绪：... / ConoErp`

这一步是幂等的，`create_all` 只补缺的表，已有数据不动。**每次升级代码后都跑一次。**

如果报“平台库连接失败”，先查这三样：`[target]` 的 server 写对没有、
SQL Server 有没有开 TCP/IP 和 1433、`CONO_ERP_TARGET_PASSWORD` 设了没有。

### 6. 试跑一次同步

先只跑产品，别一上来就全量：

```cmd
python manage.py sync --entity product --mode full
```

期望输出：

```
完成  product              读取 2326，新增 2326，更新 0，未变 0，删除 0
```

再跑一次，应该全是“未变”，新增 0——这就是幂等：

```cmd
python manage.py sync --entity product --mode full
```

看到“新增 0，未变 2326”就说明重复执行不会产生重复记录。

### 7. 看状态

```cmd
python manage.py status
```

输出 15 个实体的模式、状态、水位、最近成功时间、记录数。

---

## 二、启动服务

正式运行要**两个常驻进程**：一个负责同步，一个负责 API 和管理界面。

### 方式一：先手工跑起来看效果

开两个命令行窗口：

```cmd
:: 窗口 1：调度器，按间隔自动同步
python manage.py serve

:: 窗口 2：API + 管理界面
python manage.py api
```

然后浏览器打开 `http://服务器IP:8001/admin`，输入 `CONO_ERP_ADMIN_KEY` 的值登录。

### 怎么重启

服务就是那个 `python manage.py api` 进程。**重启 = 结束进程 + 再启动一次**。
改完 `config.ini`、换代码、换密钥，都必须重启才生效。

**先建好密码文件**（只在这台机器上，不推送到别的机器，也不进版本库）：

```cmd
cd D:\cono_erp\06_Platform
copy config\env.example.bat config\env.bat
notepad config\env.bat
```

四个值分别是：

| 变量 | 填什么 | 从哪来 |
|---|---|---|
| `CONO_ERP_SOURCE_PASSWORD` | 金蝶只读账号 `cono_erp_reader` 的密码 | DBA 建账号时给的，只有跑同步才用得到 |
| `CONO_ERP_TARGET_PASSWORD` | 平台库账号 `cono_erp_app` 的密码 | 我们自己建库时定的 |
| `CONO_ERP_API_KEY` | 随机串，网站调用接口时放在 `X-API-Key` 头 | 自己生成 |
| `CONO_ERP_ADMIN_KEY` | 随机串，管理界面登录用 | 自己生成 |

两个随机串这样生成（PowerShell）：

```powershell
-join ((48..57) + (65..90) + (97..122) | Get-Random -Count 32 | % {[char]$_})
```

或者用 Python：`python -c "import secrets; print(secrets.token_urlsafe(24))"`。
**只用字母和数字最稳**，别用中文、`%`、`"`——批处理里这些字符有特殊含义。

只想先把管理界面在局域网打开，前两个密码可以先留占位不填，只有跑同步才需要。

**一键修好局域网并重启**（改 `[api] host`、补网段、重启，四步一起做）：

```cmd
tools\fix_lan.bat
```

它做四件事：检查 `config.ini`（没有就从示例复制）→ 把 `[api] host` 改成 `0.0.0.0`
并给空的 `allowed_networks` 补上本机网段（原文件备份成 `config.ini.bak`）→ 检查
`config\env.bat` → 结束占用端口的进程再启动。

只想改配置不重启，用底层脚本，默认只预览：

```cmd
python tools\set_lan.py                              :: 看会改什么
python tools\set_lan.py --apply                      :: 真改
python tools\set_lan.py --apply --port 8100 --networks 192.168.1.0/24
```

**启动**（窗口别关，关了服务就停）：

```cmd
tools\start_api.bat
```

**重启**（自动找到占用端口的进程并结束，然后重新启动）：

```cmd
tools\restart_api.bat
```

**调度器**同样有两个脚本：`tools\start_sync.bat`。

**手工方式**也行，效果一样：

```cmd
:: 1. 找到 PID
netstat -ano | findstr :8001
:: 2. 结束（PID 换成上一步最后一列的数字）
taskkill /PID 12345 /F
:: 3. 重新启动
tools\start_api.bat
```

在服务窗口里按 `CTRL+C` 也是正常停止，比 `taskkill /F` 干净一点。

**已经做成 Windows 服务的话**（NSSM）：

```cmd
nssm restart ConoErpApi
nssm restart ConoErpSync
```

或者 `net stop ConoErpApi && net start ConoErpApi`，也可以在 `services.msc` 里点重启。

重启后确认在看：日志里要有 `Uvicorn running on http://0.0.0.0:8001`。
`tools\check_lan.bat 8001` 能一次确认端口、监听地址、防火墙和 health。

### 方式二：做成 Windows 服务（M5 会用 NSSM 固化，先按这个手动配）

用 [NSSM](https://nssm.cc/) 注册两个服务：

```cmd
nssm install ConoErpSync "C:\Python38\python.exe" "C:\cono_erp\06_Platform\manage.py serve"
nssm set ConoErpSync AppDirectory "C:\cono_erp\06_Platform"
nssm set ConoErpSync AppEnvironmentExtra CONO_ERP_SOURCE_PASSWORD=... CONO_ERP_TARGET_PASSWORD=...
nssm set ConoErpSync Start SERVICE_AUTO_START

nssm install ConoErpApi "C:\Python38\python.exe" "C:\cono_erp\06_Platform\manage.py api"
nssm set ConoErpApi AppDirectory "C:\cono_erp\06_Platform"
nssm set ConoErpApi AppEnvironmentExtra CONO_ERP_TARGET_PASSWORD=... CONO_ERP_API_KEY=... CONO_ERP_ADMIN_KEY=...
nssm set ConoErpApi Start SERVICE_AUTO_START

nssm start ConoErpSync
nssm start ConoErpApi
```

`SERVICE_AUTO_START` 就是验收标准“Windows 重启后服务能够自动启动”。

两个服务都配 `AppEnvironmentExtra`，因为系统环境变量改动要重启机器才生效，
写在服务配置里更可控。M5 会把这些整理成脚本，现在先手敲。

### 两个容易忽略的点

**反向代理**：如果 API 前面挂了 IIS / nginx，`allowed_networks` 看到的是代理的 IP，
不是真实客户端 IP，白名单会误拦。这种部署下把 `allowed_networks` 留空，
把访问控制交给代理层做。

**配置文件位置**：默认读 `config\config.ini`。想放别处就用
`python manage.py --config D:\cfg\cono.ini api`，或设环境变量 `CONO_ERP_CONFIG`
指向配置文件。服务里配这个变量比改命令行方便。

### 同步频率

`manage.py serve` 内置间隔（秒），改 `manage.py` 里的 `DEFAULT_INTERVALS`：

| 实体 | 间隔 | 说明 |
|---|---|---|
| 即时库存、销售订单、订单明细 | 900（15 分钟） | 变得快 |
| 产品、客户、供应商、仓库、货位 | 3600（1 小时） | 基础资料 |
| 计量单位、存货类别、部门、职员、币别、期间库存 | 86400（1 天） | 很少变 |

---

## 三、日常怎么用管理界面

地址 `http://服务器IP:8001/admin`，八个页面。

### 仪表盘 `/admin`

先看这里。五个数字里 **失败** 和 **未同步** 是最需要关注的：

- 失败 > 0 → 去“错误”页看具体原因
- 未同步 = 15 → 服务没跑起来，或者从来没同步过

下面两块是最近 5 次运行和最近 5 条错误。

### 同步任务 `/admin/sync`

想看某个实体现在什么状态、想手动推一次，都在这。

每行最右边是模式下拉 + 同步按钮：

| 模式 | 什么时候用 |
|---|---|
| 自动 | 日常手动补一次。有水位列走增量，没有就全量重比对 |
| 全量 | 怀疑数据不一致时。整表重读、逐行比对，慢但最稳 |
| 增量 | 只拉水位之后的变化。快，但依赖 rowversion 可靠 |

点完按钮页面立刻返回，顶部绿条提示“已提交同步任务：产品资料”。
任务在后台跑，结果去“运行历史”看。

**不要连着点。** 同一实体重复触发不会产生重复记录，但会白占资源。

### 数据浏览 `/admin/data`

选实体、输关键词、查。看到的是标准化后的字段（`code`、`name`、`qty`、`bill_no`），
不是金蝶的 `FNumber`、`FName`。

这个页面最大的用处是**核对映射对不对**：如果网站拿到的数据不对，先来这里看
平台库里存的到底是什么，一眼就能判断是同步问题还是网站问题。

### 运行历史 `/admin/runs`

最近 100 次运行。每次跑完记一行：读取多少、新增多少、更新多少、未变多少、
删除多少、什么时候开始结束、有没有报错。

看到“读取 2326，新增 0，更新 0，未变 2326”是正常的——说明金蝶那边没变。
看到“读取 0”就不正常，去“错误”页。

### 错误 `/admin/errors`

按实体 + 表 + 主键 + 阶段去重，只留最新一条，不会每分钟刷一条把表撑大。

目前只有一种阶段值 `sync`，代表整次同步失败。常见原因：

| 消息里出现 | 原因 | 处理 |
|---|---|---|
| `源库连接失败` / `08001` | 金蝶库连不上 | 查网络、驱动、账号 |
| `只读校验失败` | 账号权限过大 | 重建只读账号 |
| `重试 3 次后仍失败` | 读取阶段反复出错 | 看日志里的原始 SQL 报错 |
| `Invalid column name` | 源表列名和映射不一致 | “字段映射”页核对，重新生成映射 |
| `String or binary data would be truncated` | 平台库字段长度不够 | 改平台库表结构或缩短源数据 |

**已知限制**：一行数据有问题会让整次同步失败，日志里不会直接指出是哪一行。
遇到这种情况，用“全量”模式重跑一次，对照日志里的批次范围人工定位。
行级隔离（记录坏行、其余照常入库）还没做，在 M5 之后补。

### 字段映射 `/admin/mappings`

看某个实体的每个源列映射到哪个对外字段，标了“已确认 / 待确认”。

待确认的字段照常输出，但名字可能随业务确认调整——网站对接前先来这里确认一遍
字段名，比看文档准。

### 日志 `/admin/logs`

`logs\erp.log` 的尾部。同步失败要堆栈的时候来这里看，比错误页详细。

日志按天轮转，保留 90 天（`config.ini` 的 `keep_days`）。

### 系统设置 `/admin/settings`

四组生效配置 + 最近 20 条审计。

密码只显示“已设置 / 未设置”。如果这里显示“未设置”，说明服务启动时那个环境变量
没读到——这是排查“为什么连不上库”的第一站。

页面只读，改配置要改 `config.ini` 然后重启服务。

---

## 四、网站怎么对接

网站只调 API，不认识金蝶表结构。除 `/health` 外都要带 `X-API-Key` 头。

### 健康检查（不需要密钥）

```bash
curl http://192.168.1.50:8001/health
curl http://192.168.1.50:8001/health/deep
```

`/health/deep` 会实际连金蝶和平台库，返回 `ok` 或 `degraded`。适合做监控探针。

### 取数据

```bash
# 产品，按关键词搜
curl -H "X-API-Key: 你的密钥" \
  "http://192.168.1.50:8001/api/v1/products?search=螺母&page=1&page_size=20"

# 客户
curl -H "X-API-Key: 你的密钥" \
  "http://192.168.1.50:8001/api/v1/customers?code=C001"

# 某仓库某产品的库存
curl -H "X-API-Key: 你的密钥" \
  "http://192.168.1.50:8001/api/v1/inventory?warehouse=01&item=P001"

# 销售订单（含明细）
curl -H "X-API-Key: 你的密钥" \
  "http://192.168.1.50:8001/api/v1/sales-orders?date_from=2026-01-01&date_to=2026-03-31"
```

返回结构统一：

```json
{
  "items": [{"source_key": "1", "code": "P001", "name": "螺母", "...": "..."}],
  "total": 2326,
  "page": 1,
  "page_size": 20
}
```

在线文档：`http://192.168.1.50:8001/docs`

### 网站那边的注意点

1. **加超时和重试**。平台库在维护时接口会慢，网站不能因此卡死。
2. **不要缓存太久**。库存 15 分钟同步一次，网站缓存超过这个时间就可能显示旧数。
3. **金额数量是字符串**。精度不能丢，别直接 `parseFloat` 就四舍五入。
4. **`source_key` 是金蝶内码**，稳定不变，适合做网站侧的关联键。

---

## 五、出问题怎么查

按这个顺序，基本三步定位：

### 第一步：服务活着吗

```cmd
curl http://127.0.0.1:8001/health/deep
```

看 `checks` 里 `source` 和 `target` 的状态。

### 第二步：管理界面说了什么

登录 `/admin`，看“失败”数字和最近错误。点进“错误”页看具体消息。

### 第三步：日志

`/admin/logs` 或直接看 `logs\erp.log`，找带 `ERROR` 的行和 `run_id`。

### 常见问题对照

| 现象 | 原因 | 处理 |
|---|---|---|
| 登录时页面显示 `Internal Server Error` | 密钥含中文，旧版直接比较会抛 TypeError | 已修：Cookie 改存密钥摘要，比较先转字节。仍建议换成随机 ASCII 串 |
| `pip install` 报 `UnicodeDecodeError: 'gbk' codec can't decode byte` | `requirements.txt` 里有中文注释，pip 用系统编码（GBK）解码 | 已在仓库里改成纯 ASCII；自己改这个文件时不要加中文 |
| `平台库配置不完整：环境变量 X 未设置` | 环境变量没设，或设完没重开命令行 | 设变量、重开窗口、重启服务 |
| `平台库连接失败：No module named 'pyodbc'` | 没装依赖 | `pip install -r requirements.txt` |
| `平台库连接失败：... [08001]` | 平台库连不上 | 查 server 写法、SQL Server TCP/IP、防火墙 1433 |
| `源库连接失败` | 金蝶库连不上 | 查 192.168.1.201 通不通、`SQL Server Native Client 10.0` 装没装 |
| `只读校验失败` | 账号权限太大 | 按 `06_只读账号创建脚本.sql` 重建账号，不能是 `sa` 或 `db_owner` |
| 同步成功但“读取 0” | 源表为空，或映射的表名不对 | 去“字段映射”页核对源表名 |
| 网站报 401 | API Key 不匹配 | 比对网站配置和 `CONO_ERP_API_KEY` |
| 网站报 503 | 服务端没配 `CONO_ERP_API_KEY` | 设变量后重启 API 服务 |
| 网站报 403 | 来源 IP 不在 `allowed_networks` | 改配置或去掉限制（仅内网时） |
| 管理界面进不去，报 503 | 服务端没配 `CONO_ERP_ADMIN_KEY` | 设变量后重启 API 服务 |
| 管理界面登录后立刻退回登录页 | Cookie 没带上 | 确认浏览器没禁 Cookie；用 IP 访问别用 localhost 混着访问 |
| 某个实体一直失败，别的正常 | 该实体的映射或源表有问题 | “字段映射”页核对，日志看 SQL 报错 |
| 数据比金蝶少 | 增量水位卡住了 | 用“全量”模式跑一次，再回增量 |

### 需要立刻停下来的信号

- 金蝶那边反馈“系统变慢” → 立刻停同步服务（`nssm stop ConoErpSync`），
  查是不是某个查询没走索引。只读也会占资源。
- 平台库磁盘快满 → 停同步，先清 `sync_run`、`sync_error` 历史（保留最近 30 天够用）。

---

## 六、备份

平台库是**可以重建的**——数据全部来自金蝶，重跑全量就回来了。所以备份策略可以简单：

| 对象 | 要不要备份 | 理由 |
|---|---|---|
| 平台库数据 | 不必每天备份 | 全量重同步即可恢复 |
| `config\config.ini` | 要 | 改过的配置丢了要重配 |
| `config\mappings\*.yaml` | 要 | 业务确认过的字段名，丢了要重新对 |
| 环境变量 | 要，记在密码管理器里 | 丢了连不上库 |
| `logs\` | 保留 90 天即可 | 排查历史问题用 |

配置和映射文件都在版本库里，改之前先提交，就不用单独备份了。

---

## 七、在 Mac 上跑

能跑，但要看你想跑到什么程度。三条路线：

| 路线 | Mac 上跑什么 | 平台库在哪 | 能同步金蝶吗 |
|---|---|---|---|
| A 正式使用 | API + 管理界面 + 调度 | Windows 上的 SQL Server | 能，前提是 Mac 能连 192.168.1.201 |
| B 本地演示 | 全部 | Mac 上的 sqlite 文件 | 不能，没有金蝶数据 |
| C 只跑测试 | 测试套件 | 临时 sqlite | — |

先明确一件容易误会的事：**SQL Server 不能装在 Mac 上**（Docker 里的 mssql 是 Linux 版，
且没有 2008 R2 的镜像）。所以平台库要么留在 Windows 机器上，要么本地用 sqlite 顶替。
金蝶 K3 的客户端也装不了，但它底下就是标准 SQL Server，走 ODBC 读没问题。

### 路线 B：本地演示（最快看到效果）

不需要 SQL Server，也不需要金蝶。适合先看界面和 API 长什么样。

```bash
cd 06_Platform
python3 -m pip install fastapi uvicorn "sqlalchemy>=2" apscheduler pyyaml \
    jinja2 python-multipart

cp config/config.local.example.ini config/config.local.ini
export CONO_ERP_ADMIN_KEY=demo
export CONO_ERP_API_KEY=demo

python3 manage.py --config config/config.local.ini init-db
python3 tools/seed_demo.py --config config/config.local.ini --rows 30
python3 manage.py --config config/config.local.ini api
```

浏览器开 `http://127.0.0.1:8001/admin`，密钥 `demo`。八个页面都有数据，
API 用 `X-API-Key: demo` 调。

`tools/seed_demo.py` 只肯写 sqlite 库，连接串不是 sqlite 开头就拒绝执行，
不会误伤生产库。

### 路线 A：Mac 当客户端，库还在 Windows 上

Mac 上需要 ODBC 驱动。分两步：

```bash
brew install unixodbc
brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release
brew install msodbcsql17
```

装 pyodbc（Apple Silicon 上要指一下 unixODBC 的头文件和库）：

```bash
export LDFLAGS="-L$(brew --prefix unixodbc)/lib"
export CPPFLAGS="-I$(brew --prefix unixodbc)/include"
python3 -m pip install pyodbc
```

验证驱动能被看到：

```bash
python3 -c "import pyodbc; print(pyodbc.drivers())"
```

配置文件里 `[source]` 和 `[target]` 的 driver 都要改成 Mac 上装的名字：

```ini
driver = ODBC Driver 17 for SQL Server
```

Windows 上那个 `SQL Server Native Client 10.0` 是 Windows 专有的，Mac 没有。

**关于驱动版本，这里有个坑**：ODBC Driver 18 默认强制加密，并且要求 TLS 1.2，
而 SQL Server 2008 R2 默认不支持 TLS 1.2，连上去会直接失败。两个选择：

1. 用 Driver 17（默认不加密），最省事；
2. 只能用 Driver 18 的话，在配置里加一行关掉加密：

```ini
[source]
encrypt = no

[target]
encrypt = no
```

`encrypt` 是可选配置，不写就用驱动自己的默认值。

其余步骤和 Windows 一样：设四个环境变量、`init-db`、`sync`。

Mac 上没有 Windows 服务，想开机自启要用 `launchd` 写 plist，
或者干脆让 Mac 当前台工具用、正式服务还是留在 Windows 上。

### 路线 C：跑测试

```bash
python3 -m unittest discover -s tests -t .
```

全部离线，不连任何数据库，几秒钟跑完。

### 版本兼容性

`requirements.txt` 里的版本是按 Windows 7 + Python 3.8 钉死的。Mac 上用不着这么旧，
代码本身是跨版本的：测试是在 Python 3.13 + FastAPI 0.170 + Pydantic 2 + SQLAlchemy 2.1
上跑通的。所以 Mac 上直接装最新版即可，不用照抄 `requirements.txt`。

反过来要注意：**别把 Mac 上装出来的新版本号抄回 `requirements.txt`**，
那会破坏 Windows 7 上的部署。

## 八、推送到另一台 Windows

也可以从 MyAI 同步工具里推：双击 `Sync.command`，选 **8**，再选 1 预览 / 2 真推。
菜单里同样走这个脚本，目标机默认 `192.168.1.158`，可用 `ERP_HOST` / `ERP_USER` /
`ERP_PATH` / `ERP_MOUNTPOINT` 覆盖，或直接用命令行 `./scripts/sync.sh erp --dry-run`。

开发机改完代码，推到目标机的管理共享。目标机不用装 SSH，也不用装额外软件。

传输方式按系统自动选：Windows 用 robocopy，macOS / Linux 用 mount_smbfs + rsync。

### 一次性准备（在目标机上做）

1. 确认管理共享是开的：目标机上执行 `net share`，能看到 `D$`（默认就开着）。
2. 装 Python 3.8 以上，勾上 "Add Python to PATH"。
3. 装依赖：把 `requirements.txt` 拷过去，执行 `python -m pip install -r requirements.txt`。
4. 建自己的配置：`copy config\config.example.ini config\config.ini`，填好平台库地址。
5. 设环境变量（两个密码、两个密钥），然后关掉命令行重开。
6. `python manage.py init-db`。

配置、密码、日志都留在目标机上，推送不会碰它们。

### 每次更新（在开发机上做）

```cmd
:: 1. 先看清单，不写任何文件
python tools\deploy_push.py --host 192.168.1.50 --path "D$\cono_erp\06_Platform" --dry-run

:: 2. 确认无误后真推
python tools\deploy_push.py --host 192.168.1.50 --path "D$\cono_erp\06_Platform"

:: 3. 到目标机重启服务（只有代码变了才需要）
```

目标机账号跟当前登录账号不同时，加 `--user`，密码走环境变量：

```cmd
set CONO_ERP_DEPLOY_USER=192.168.1.50\Administrator
set CONO_ERP_DEPLOY_PASSWORD=目标机密码
python tools\deploy_push.py --host 192.168.1.50 --path "D$\cono_erp\06_Platform" --user %CONO_ERP_DEPLOY_USER%
```

密码只从环境变量读，不接受命令行参数——命令行会留在历史和日志里。

想先看命令长什么样又不执行，加 `--print-only`，它连密码都不用。

### 在 Mac 上推

Mac 上没有 robocopy，脚本会自动改用 SMB 挂载 + rsync。两个前提：目标机开了管理共享
（默认开）、装了 rsync（macOS 自带）。

```bash
# 1. 路径用正斜杠，Python 用 python3（Mac 上没有 python 这个命令）
python3 tools/deploy_push.py --host 192.168.1.158 \
    --path "D$/cono_erp/06_Platform" --dry-run

# 2. 真推，运行时会提示输密码（输入不回显）
python3 tools/deploy_push.py --host 192.168.1.158 \
    --path "D$/cono_erp/06_Platform" --user Administrator
```

密码会提示输入，不用 `set` 也不用 `export`。脚本里无人值守跑时，才用环境变量：

```bash
export CONO_ERP_DEPLOY_PASSWORD=目标机密码   # 会留在 history，只在脚本里这么写
```

注意别把 `read -s` 和后面的命令一次粘进终端：`read` 会把下一行当成密码吃掉，
命令就不会执行。

`--dry-run` 不需要密码，它只把要执行的命令列出来。

如果不想让密码出现在进程列表里，先用访达连一次这个共享（前往 → 连接服务器 →
`smb://192.168.1.158/D$`），它会挂到 `/Volumes/D$`，然后：

```bash
python3 tools/deploy_push.py --host 192.168.1.158 \
    --path "D$/cono_erp/06_Platform" --mountpoint "/Volumes/D$"
```

给了 `--mountpoint` 就不挂载也不卸载，也不读密码。

### 不会推的东西

| 排除 | 原因 |
|---|---|
| `config\config.ini`、`config.local.ini` | 目标机自己的库地址和账号，覆盖了就出事 |
| `*.db` | 本地演示用的 sqlite |
| `logs\` | 目标机的运行日志 |
| `__pycache__`、`.venv`、`.git` | 缓存和虚拟环境，推过去没用还容易出错 |

`--mirror` 会删掉目标机上源端没有的文件，包括上面这些。默认关闭，必须再加 `--yes` 才执行。

### 出问题

| 现象 | 原因与处理 |
|---|---|
| `net use` 报 1326 | 账号或密码错。写成 `目标机IP\账号` 或 `目标机名\账号` |
| `net use` 报 53 或 67 | 主机名解析不了，或者共享名写错——是 `D$` 不是 `D:` |
| `net use` 报 5 | 账号不是管理员。管理共享只给管理员用 |
| 连不上，445 端口超时 | 防火墙拦了 SMB，目标机放行 445 |
| robocopy 退出码 8 | 有文件被占用，先在目标机停服务再推 |
| Mac 上 `zsh: command not found: python` | 用 `python3`，Mac 没有 `python` |
| Mac 上路径被吃掉 | 反斜杠在 zsh 里是转义符，路径用正斜杠 `D$/cono_erp/06_Platform` |
| `mount_smbfs` 报 Permission denied | 账号不是管理员，或共享名写成 `D:` |
| rsync 退出码 11 | 目标目录建不出来，看共享是否给了写权限 |
| rsync 退出码 23 | 有文件没传完，通常是文件被目标机的服务占用 |
| 推完行为没变 | 忘了重启服务。Python 代码不会热加载 |

## 九、局域网访问

默认就监听 `0.0.0.0`，同一局域网的机器能直接打开。装完还差两步：开防火墙、
确认网段白名单。

### 1. 配置

最省事是直接跑 `tools\fix_lan.bat`，它会把下面这段配好再重启服务。手工改也可以：

`config/config.ini`：

```ini
[api]
host = 0.0.0.0
port = 8001
; 允许访问的网段，逗号分隔；留空表示不限制
allowed_networks = 192.168.1.0/24
; 只有前端在浏览器里直接调接口才需要配，见下面第 4 点
; cors_origins = http://192.168.1.50:8080
```

**用 `config.example.ini` 做底，不要用 `config.local.example.ini`。** 后者是本地演示
配置，里面 `host = 127.0.0.1`（只有本机能连）、平台库是 sqlite 文件，照它复制出来的
`config.ini` 局域网一定打不开，而且连的不是真库。

启动时日志会直接给出地址：

```
管理界面：http://127.0.0.1:8001/admin
局域网可访问：http://192.168.1.158:8001/admin
网站调用地址：http://192.168.1.158:8001/api/v1
```

### 2. 开防火墙

Windows 默认拦掉入站端口。用管理员身份运行（右键 → 以管理员身份运行）：

```cmd
cd D:\cono_erp\06_Platform
tools\open_firewall.bat 8001
```

只对「域」和「专用」网络放行，公共网络不放行。关掉：

```cmd
tools\open_firewall.bat 8001 remove
```

### 3. 从另一台机器验证

```bash
curl http://192.168.1.158:8001/health
# {"status":"ok","version":"...","generated_at":"..."}
```

再打开浏览器 `http://192.168.1.158:8001/admin` 用管理密钥登录。

**拒绝连接**（`ERR_CONNECTION_REFUSED`）和超时不是一回事：超时是包被防火墙
丢了，拒绝是包到了但端口上没有进程在听。先看服务是否在跑，再看防火墙。

目标机上跑这个脚本，一次把该看的都打出来：

```cmd
tools\check_lan.bat 8001
```

| 现象 | 原因 |
|---|---|
| 拒绝连接（ERR_CONNECTION_REFUSED） | 服务没启动、启动就退出、或端口不对。`netstat -ano \| findstr :8001` 没有任何 LISTENING 就是这个 |
| 连接超时 / 无响应 | 防火墙没放行，或服务只监听了 127.0.0.1 |
| 403 来源地址不在允许网段 | 对方网段不在 `allowed_networks` 里 |
| 401 API Key 无效 | 请求头少了 `X-API-Key`，或值和环境变量不一致 |
| 能 ping 通但打不开 | ping 走 ICMP，和 TCP 端口是两回事，按上一条查 |

### 3.1 服务得先跑起来

M5（Windows 服务）还没做，所以**重启机器后服务不会自己起来**，这时的报错就是
「拒绝连接」。手动起一次看它是否正常：

```cmd
cd D:\cono_erp\06_Platform
set CONO_ERP_SOURCE_PASSWORD=...
set CONO_ERP_TARGET_PASSWORD=...
set CONO_ERP_API_KEY=...
set CONO_ERP_ADMIN_KEY=...
python manage.py api
```

看到这行才算真的在听：

```
INFO:     Uvicorn running on http://0.0.0.0:8001 (Press CTRL+C to quit)
```

窗口一关服务就停，所以调试期间别关窗口。端口被占用时程序会直接告诉你
占用了哪个端口，用 `netstat -ano | findstr :8001` 找进程。

### 4. 前端在浏览器里直接调接口

网站后端调接口不需要任何额外配置。只有当前端页面在浏览器里直接 `fetch`
这个 API 时才要配 CORS，否则浏览器会拦：

```ini
[api]
cors_origins = http://192.168.1.50:8080, http://192.168.1.50:8000
```

改完重启服务。**后端转发是最省事的方式**，不用碰 CORS。

### 4.0 管理界面提示「密钥不正确」

先看服务端到底在用哪个值：

```cmd
python tools\check_key.py
```

```
CONO_ERP_ADMIN_KEY：长度 39，指纹 3205ad01  <-- 还是示例占位值，登录一定失败
CONO_ERP_API_KEY：长度 31，指纹 1add488e
```

看到「还是示例占位值」，说明 `config\env.bat` 没改就启动了服务。改完要重启，
改之前启动的进程不会重新读。

想确认自己输入的那串对不对：

```cmd
python tools\check_key.py --compare
```

它不显示原文，只比对指纹，并告诉你是匹配 ADMIN_KEY、匹配错了 API_KEY，还是
两个都不匹配。**管理界面要用 ADMIN_KEY，调接口才用 API_KEY。**

三个常见原因：

| 原因 | 表现 | 处理 |
|---|---|---|
| env.bat 没改，还是 `CHANGE_ME_...` | 服务启动日志有占位值告警 | 改成自己编的随机串，重启 |
| 改完没重启 | 新值不生效 | `tools\restart_api.bat` |
| 粘贴带了引号或空格 | 长度比预期多 | 重新粘贴，别带引号 |

### 4.1 配置坏了怎么修

`config.ini` 被编辑器转码转坏（中文变乱码、换行丢掉、没有 `[段名]`）时，程序
会直接说「配置错误」而不是抛堆栈。用一条命令重建：

```cmd
python tools\set_lan.py --apply --rebuild
```

它会：把坏掉的备份成 `config.ini.broken.bak` → 用 `config/config.example.ini`
生成新的 → 把 `[api] host` 改成 `0.0.0.0` 并补上本机网段。

`--rebuild` 只在文件缺失、读不了或结构坏了时才动手，正常的 `config.ini`
不会被覆盖。

平台库还没建、只想先看界面，可以拿本地演示配置重建：

```cmd
python tools\set_lan.py --apply --rebuild --rebuild-from config\config.local.example.ini
```

### 4.2 配置文件编码

记事本在中文 Windows 上默认把文件存成 ANSI（GBK）。程序会先按 UTF-8 读，
读不了再按 GBK 读，所以两种都能用；`set_lan.py` 写回时也按原编码，不会把你
的文件变成另一种编码。

想统一成 UTF-8：记事本「另存为」时把编码选成 UTF-8。UTF-8 更好，因为它
同时兼容英文和中文，也方便以后在别的系统上编辑。

### 5. 安全提醒

- 现在是明文 HTTP，管理密钥和 API Key 以明文经过局域网。只在可信内网用，
  不要把端口映射到公网。
- `allowed_networks` 留空等于局域网内谁都能打开管理界面。生产环境填具体网段。
- 管理密钥用随机 ASCII 串，别用中文（见第五节）。
- 数据库账号只给只读权限，这一条不受网络配置影响。

## 十、现在还没做的（M5 范围）

- NSSM 双服务的一键安装/卸载脚本（现在按第二节手敲）
- 推送脚本的自动回滚（现在推坏了只能重推）
- 开机自启的自动校验
- 备份与监控脚本
- 同步服务与 API 服务的心跳互检
- macOS 的 `launchd` 启动脚本（现在只能前台跑）

在这些补齐之前，第二节的 NSSM 手动配置就是当前的正式做法。
