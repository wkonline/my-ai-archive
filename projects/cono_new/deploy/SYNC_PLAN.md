# 双站点同步方案：本地/NAS + 云服务器

> 场景：本地系统和 NAS（192.168.1.202）继续按现在的方式运行，数据库仍在
> 192.168.1.201；云服务器（app.coniigbt.com）上的程序和数据库独立运行。
> 需要解决两件事：**代码/文件同步**、**两边数据库同步**。

## 0. 先说结论

不建议直接做 MySQL 全库双主复制。这个系统有大量自增主键、唯一键（身份证号等）、
外键和后续 migration，双主很容易因为主键冲突、唯一键冲突、DDL 重复执行而把复制搞停，
而且金融/库存类数据用“后写覆盖”会出问题。

推荐分两阶段：

| 阶段 | 云端的角色 | 数据库方案 | 适用 |
| --- | --- | --- | --- |
| Phase 1 | 只读/查看 + 下载 | 本地 MySQL 主 → 云 MySQL 只读副本（单向） | 云端主要是外网查看、下载 App、看公告 |
| Phase 2 | 可写 | 按表归属做应用层 outbox 同步，或 SymmetricDS | 云端也要录售后单、客户等 |

如果云端必须完全独立、又不想做同步，最省事的替代是：**云端只保留一个数据库，
本地通过 Tailscale/WireGuard 连云端库**。这样没有双向同步，但本地会依赖外网，
需要你权衡。

下面按“两边独立库”来写。

## 1. 代码/程序文件同步

### 1.1 推荐：Git + CI/CD（GitHub Actions）

代码以 Git 为准，不在服务器上直接改文件：

```
本地 Mac ──git push──> GitHub ──Actions──> 云服务器（拉代码/构建/迁移/重启）
   │
   └── ./deploy/sync.sh new ──> NAS（保持现有方式）
```

云服务器上的 `deploy/cloud/update.sh`：

```bash
#!/bin/bash
set -euo pipefail
APP=/www/wwwroot/cono
cd "$APP"

git fetch --tags
git checkout "${1:-main}"

cd api
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py collectstatic --noinput

cd ../frontend
npm ci
npm run build

sudo systemctl restart cono-api
sudo nginx -t && sudo nginx -s reload
```

GitHub Actions 示例（`.github/workflows/deploy-cloud.yml`）：

```yaml
name: Deploy Cono Cloud
on:
  push:
    branches: [main]
    paths:
      - 'projects/cono_new/**'
      - '.github/workflows/deploy-cloud.yml'
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Deploy over SSH
        uses: appleboy/ssh-action@v1
        with:
          host: ${{ secrets.CLOUD_HOST }}
          username: ${{ secrets.CLOUD_USER }}
          key: ${{ secrets.CLOUD_SSH_KEY }}
          script: |
            cd /www/wwwroot/cono
            ./deploy/cloud/update.sh ${{ github.sha }}
```

> 如果云服务器上的 `/www/wwwroot/cono` 不是 Git 仓库，就把仓库 clone 到
> `/www/wwwroot/my-ai-archive`，`APP` 改成
> `/www/wwwroot/my-ai-archive/projects/cono_new`，Nginx 路径同步调整。

### 1.2 手动 rsync（不想配 CI 时）

在 Mac 上：

```bash
rsync -az --delete \
  --exclude '.git' --exclude 'node_modules' --exclude '.venv' \
  --exclude 'media' --exclude 'backups' --exclude 'frontend/dist' \
  projects/cono_new/ user@cloud:/www/wwwroot/cono/

ssh user@cloud 'cd /www/wwwroot/cono && ./deploy/cloud/update.sh'
```

注意 `--delete` 一定要排除 `media`、`backups`、`.env`，否则会误删线上数据。

### 1.3 前端

- 推荐在 CI 里 `npm ci && npm run build`，把 `frontend/dist` 上传到云；
- 或者在云服务器装 Node 20，在 `update.sh` 里构建；
- NAS 继续用现有 `./deploy/sync.sh new`。

### 1.4 版本与迁移

- 两端部署同一个 Git tag/commit，页面上能看到版本号；
- Phase 1（云端只读副本）：**migration 只在本地主库执行**，DDL 通过 MySQL 复制到云；
- Phase 2（应用层同步）：**两边各自执行 migration**，同步只同步数据，不复制 DDL；
- migration 尽量用 expand/contract（先加列、再切代码、最后删旧列），避免两端代码版本不一致时报表不存在。

## 2. 数据库同步

### 2.1 方案对比

| 方案 | 实时性 | 冲突处理 | DDL | 复杂度 | 适用 |
| --- | --- | --- | --- | --- | --- |
| 本地主 → 云只读副本 | 秒级 | 无（单向） | 主库执行，自动复制 | 低 | 云端只读/查看 |
| MySQL 双主（全库） | 秒级 | 弱，容易冲突 | 容易重复执行 | 中高 | 表少、无唯一键冲突 |
| 按表归属 + 单向复制 | 秒级 | 每表一个写入方，基本无冲突 | DDL 仍是难点 | 中 | 两端各写不同模块 |
| 应用层 outbox 同步 | 秒~分钟 | 可定制（LWW/人工） | 两边各自迁移 | 高 | 业务复杂、要可控 |
| SymmetricDS | 秒级 | 内置 LWW/冲突策略 | 需单独处理 | 中高 | 多站点双向 |
| 定时 dump/restore | 小时级 | 覆盖 | 无 | 低 | 只做备份，不适合在线 |

### 2.2 Phase 1：本地主库 → 云只读副本（推荐先做）

网络：在 NAS 和云服务器之间装 **Tailscale**（或 WireGuard），NAS 主动连云，
云通过 Tailscale 内网 IP 访问 NAS 的 MySQL；**不要把 3306 暴露到公网**。

本地 MySQL（192.168.1.201）配置：

```ini
[mysqld]
server-id=1
log_bin=mysql-bin
binlog_format=ROW
gtid_mode=ON
enforce_gtid_consistency=ON
binlog_expire_logs_seconds=604800
```

创建复制账号（只给复制权限）：

```sql
CREATE USER 'repl'@'%' IDENTIFIED BY '<强密码>';
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'%';
FLUSH PRIVILEGES;
```

云 MySQL 配置：

```ini
[mysqld]
server-id=2
read_only=ON
super_read_only=ON
relay_log=relay-bin
```

首次全量 + 增量：

```bash
# 1) 本地全量备份
mysqldump -h 192.168.1.201 -u cono -p --single-transaction \
  --source-data=2 --routines --triggers --default-character-set=utf8mb4 cono > cono.sql

# 2) 云上导入
mysql -u cono -p cono < cono.sql

# 3) 云上配置复制（SOURCE_HOST 用 NAS 的 Tailscale IP）
CHANGE REPLICATION SOURCE TO
  SOURCE_HOST='<nas-tailscale-ip>',
  SOURCE_USER='repl',
  SOURCE_PASSWORD='<强密码>',
  SOURCE_AUTO_POSITION=1,
  GET_SOURCE_PUBLIC_KEY=1;
START REPLICA;
SHOW REPLICA STATUS\G
```

> `super_read_only=ON` 会阻止云上应用写入业务表。操作日志、公告已读等
> **站点本地表**要单独处理：可以给云应用一个只对 `userlog`、`announcement_read`
> 有写权限的账号，并在复制里忽略这些表；或者在 Phase 1 直接让云端只读，
> 不记录操作日志。

Phase 1 的云端写入限制：

- 前端只保留查看/下载类操作，或在 API 层加 `CONO_READ_ONLY=1` 中间件，
  非 GET 请求返回 403；
- 如果云端需要登录，JWT 登录不写业务表，可以正常工作；
- 公告、附件从本地同步过去后，云端只读展示。

**Phase 1 的 media**：本地 → 云单向 `rsync`，每分钟/每 5 分钟一次：

```bash
rsync -az --delete /volume1/docker/cono_media/ cloud:/www/wwwroot/cono/media/
```

（云只读，不需要反向同步。）

### 2.3 Phase 2：云端也要写时，按表归属 + 应用层同步

核心原则：**每张表只有一个站点负责写**，另一个站点只读/复制。这样就不需要
处理同一行两边同时改的冲突。

#### 2.3.1 先定表归属

示例（需要你确认）：

| 表/模块 | 写入方 | 说明 |
| --- | --- | --- |
| user / department / auth_role / 权限 | 本地 | 账号统一在本地建 |
| customer / product / warehouse / 合同 / 回款 / 发票 | 本地 | 内网业务为主 |
| production / shipment / 库存 | 本地 | 生产发货在内网 |
| after-sales（售后单/服务单） | 云 | 外网售后录入 |
| announcement / attachment | 本地 | 公告在本地发，云复制 |
| userlog / announcement_read / sessions | 各自本地 | 不参与同步 |
| 公司信息 / 系统设置 | 本地 | 配置统一 |

如果某张表两边都要写，先尽量改成“一方写、一方申请/审批”，或者用 LWW
并接受覆盖风险；财务/库存不要用 LWW。

#### 2.3.2 outbox 表

两边都建：

```sql
CREATE TABLE sync_outbox (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  site VARCHAR(16) NOT NULL,          -- lan / cloud
  table_name VARCHAR(64) NOT NULL,
  row_id BIGINT NOT NULL,
  op CHAR(1) NOT NULL,                -- I/U/D
  payload JSON NOT NULL,
  created_at DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  processed_at DATETIME(6) NULL,
  UNIQUE KEY uk_site_id (site, id)
);
```

写入方式二选一：

- Django `post_save` / `post_delete` 信号：实现快，但批量 `update()`、原生 SQL 会漏；
- MySQL 触发器：更可靠，但要为每张同步表写 INSERT/UPDATE/DELETE 触发器。

#### 2.3.3 同步 worker

每个站点跑一个 `sync_worker` 管理命令：

1. 读本地 `sync_outbox` 未处理的行；
2. 通过 HTTPS 调用对方 `/api/sync/push/`（带 HMAC/token），对方按主键
   `update_or_create` 应用；
3. 对方记录 `(origin_site, change_id)` 防重复/防回环；
4. 处理成功后标记 `processed_at`；
5. 失败重试 + 告警，超过阈值暂停，避免脏数据扩散。

同步顺序：按外键依赖排序（user → customer → contract → ...），或者在一个事务里
临时 `SET FOREIGN_KEY_CHECKS=0`（不推荐，容易留下坏数据）。

冲突策略：

- 默认 LWW：比较 `update_time`，新的覆盖旧的；
- 关键表：拒绝自动覆盖，进人工冲突表；
- 删除：优先软删除 `is_delete=1`；硬删除要写 tombstone。

#### 2.3.4 为什么不用 MySQL 双主

- 自增主键冲突：需要 `auto_increment_increment=2`、offset 1/2，且历史数据要核对；
- 唯一键冲突（身份证号、用户名、客户名等）会让复制直接停；
- DDL：两边跑 migration 会重复执行；只在一端跑又会被复制到另一端，表已存在报错；
- 冲突没有业务语义，金融/库存数据不能简单后写覆盖。

如果一定要用现成双向工具，**SymmetricDS** 比 MySQL 双主更合适：它用自己的
触发器/同步表，支持冲突策略和初始加载；但 schema 变更仍要单独管理。

### 2.4 ID 策略

- 按表归属时：每张表只有一个写入方，自增 ID 不会冲突，**不需要改 auto_increment**；
- 如果某张表确实两边都写：给两边设置不同 offset（如本地奇数、云偶数），
  或者新增 UUID 列作为业务主键；
- 同步时保留原主键，外键才能对上。

### 2.5 站点本地表（不要同步）

- `userlog`（操作日志）
- `announcement_read`（公告已读）
- `django_session`、`django_admin_log`
- 缓存、备份记录
- 任何只对本站有意义的统计/临时表

## 3. media 文件同步

头像、公告附件、合同扫描件都在 `media/`。

| 方案 | 方向 | 优点 | 缺点 |
| --- | --- | --- | --- |
| rsync + cron | 单向/双向 | 简单 | 双向要两边都能 SSH；删除需小心 |
| Syncthing | 双向 | NAT 友好、自动重试、有版本 | 多一个服务，需监控 |
| 共享对象存储（OSS/COS/MinIO） | 共享 | 真正的多端一致 | 要改 Django 存储配置，迁移历史文件 |
| NFS/SMB over Tailscale | 共享 | 不改代码 | 延迟/单点故障 |

推荐：

- Phase 1：本地 → 云 `rsync` 单向；
- Phase 2：**Syncthing** 双向（头像/附件文件名带 UUID，基本是新增，冲突少）；
- 如果以后要彻底解决，迁到阿里云 OSS/腾讯 COS，两边都写同一个 bucket。

注意：

- 公告的 Windows 安装包 57MB，同步时注意带宽和磁盘；
- 删除文件要谨慎，建议保留 30 天回收站/版本；
- 忽略 `.DS_Store`、临时文件。

## 4. 网络方案

推荐 **Tailscale**（最省事）或 WireGuard：

- 云服务器装 Tailscale，NAS 装 Tailscale；
- NAS 主动出站，云通过 Tailscale 内网 IP 访问 NAS 的 MySQL；
- 不用在路由器上做端口映射，不暴露 3306；
- Tailscale ACL 只允许云 ↔ NAS 的 3306/同步端口；
- 同步 API 再加一层 token/HMAC。

如果不用 Tailscale，可以用 WireGuard 在云上建服务端，NAS 作为客户端主动连；
或者用 frp 做反向隧道。核心是：**由局域网主动连云，云不直接进局域网**。

## 5. 初次同步与切换步骤（Phase 1）

1. NAS 和云装 Tailscale，确认互相能 ping 通。
2. 本地 MySQL 开 binlog，建复制账号。
3. 全量 dump → 云导入。
4. 云配置复制，`SHOW REPLICA STATUS` 看到 `Replica_IO_Running=Yes`、
   `Replica_SQL_Running=Yes`、`Seconds_Behind_Source=0`。
5. 云 API 切只读（或只读账号），前端只保留查看/下载。
6. media 单向 rsync。
7. 代码用 CI/`update.sh` 部署。
8. 验证：登录、列表、公告、附件下载、数据条数对比。
9. 观察 1～2 天，再决定是否上 Phase 2。

## 6. 监控、备份、安全

监控：

- `SHOW REPLICA STATUS` 的 `Seconds_Behind_Source`、`Last_Error`；
- outbox 积压数量、同步失败次数；
- media 同步延迟；
- Nginx 5xx、gunicorn 重启、磁盘空间。

备份：

- 两边都每天备份数据库；
- media 每天增量备份；
- 保留 60 天，定期做恢复演练；
- 云上备份不要只放云服务器本机，传到对象存储/另一台机器。

安全：

- 不暴露 3306、8002；
- 复制账号只给 `REPLICATION SLAVE`；
- 同步 API 用 HTTPS + token/HMAC + IP 限制；
- Tailscale ACL 最小权限；
- `.env` 600，不进 Git；
- 云上 `DEBUG=false`、HTTPS、Secure Cookie。

## 7. 工作量估算

| 工作 | 预计 |
| --- | --- |
| Tailscale/WireGuard + 云 MySQL 复制 | 0.5～1 天 |
| 代码 CI/CD + 云部署脚本 | 0.5～1 天 |
| media 单向同步 | 0.5 天 |
| Phase 1 联调/验收 | 0.5～1 天 |
| Phase 2 outbox 同步（含冲突/回环/初始加载） | 1～2 周 |
| 或 SymmetricDS 部署 + 调优 | 3～5 天 + 测试 |

## 8. 需要你确认

1. 云端用户**只查看/下载**，还是也要**录入数据**？要录哪些模块？
2. 如果云端要写：售后单、客户、用户分别由哪边负责创建？
3. 能接受多长的同步延迟（秒级/分钟级）？
4. `media` 目录大概多大？合同扫描件是否也要上云？
5. 生产库 MySQL 版本（5.7/8.0）？
6. NAS 和云服务器是否允许装 Tailscale/WireGuard？
7. 是否接受“云端只读副本”作为第一阶段？

## 9. 我的建议

- **先做 Phase 1**：代码 CI + 云只读副本 + media 单向同步。投入小、风险低，
  能满足外网查看、下载 App、看公告。
- 如果云端必须录售后单，再做 **Phase 2 的表归属 + outbox 同步**，先从
  `after-sales` 这一类表开始，不要一上来全库双向。
- 如果两边都要实时写同一批表，优先考虑**单一数据库 + Tailscale**，而不是双主；
  双主全库复制在这个系统上风险太高。
