# 新版前后端分离系统 · 本地开发说明

## 目录结构
```
cono_new/
├── cono/            # 老版 Django app
├── cono_new/        # 老版 Django 项目（settings/urls/wsgi）
├── manage.py        # 老版入口
├── local_test_settings.py  # 老版本地设置（去 whitenoise + SQLite）
├── api/             # 新版后端（DRF）
│   ├── .venv/       # 独立虚拟环境（不入库，start.sh 首次运行自动创建）
│   ├── cono_api/    # settings/urls/wsgi
│   ├── core/        # 模型/序列化器/视图
│   └── manage.py
├── frontend/        # 新版前端（Vue3 + Element Plus）
│   ├── src/         # 源码
│   ├── dist/        # 构建产物（不入库）
│   └── package.json
├── start.sh         # 本地一键启停 8000/8001/5173
└── deploy/          # 部署
    ├── sync.sh              # NAS 部署：old | new | vue | all
    ├── nginx-new.conf
    └── docker-compose.new.yml
```

## 本地启动
```bash
./start.sh                   # 一键启动三个服务（已在运行的会跳过）
USE_SQLITE=1 ./start.sh      # 生产库不可达时用本地 SQLite
./start.sh restart           # 全部重启
./start.sh stop              # 全部停止
./start.sh status            # 查看状态
./start.sh log api           # 跟踪某个服务日志
```
首次运行会自动创建 `api/.venv` 并安装 Python 与前端依赖（需要联网，约 3-5 分钟）。
之后重复执行会跳过已运行的端口。

`USE_SQLITE=1` 时会自动迁移本地库并建一个测试账号 **admin / admin123**（已有则跳过）。
不带该变量时连 192.168.1.201 的生产库，账号与生产一致；库连不上会直接报错退出，
不会静默换库——空库没有 `user` 表，登录只会看到“用户名或密码错误”，很难排查。

### 密码盐必须与生产一致
老密码哈希是 `md5(盐 + 明文)`：老系统取 `SECRET_KEY`，新 API 取 `LEGACY_SECRET_KEY`，
生产容器 `cono_web` 用的是 `nas-cono-deploy-key-2026`。脚本在显式设置 `DJANGO_SECRET_KEY` 时会同步导出 `LEGACY_SECRET_KEY`；
手动启动时必须自己设置，否则连生产库登录会一律提示“用户名或密码错误”。

等价的手动方式：
```bash
# 密码盐必须与生产一致，否则连生产库登录会提示“用户名或密码错误”
export DJANGO_SECRET_KEY=nas-cono-deploy-key-2026
export LEGACY_SECRET_KEY=nas-cono-deploy-key-2026

# 1. 后端 API（端口 8001）
cd api
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py runserver 8001

# 2. 前端（端口 5173）
cd frontend
npm install
npm run dev
# 访问 http://localhost:5173
```

## 部署到 NAS
```bash
./deploy/sync.sh old          # 老版系统（8000）
./deploy/sync.sh new          # 新版系统（8001 → API 8002）
./deploy/sync.sh vue [文件]   # 只同步前端产物
./deploy/sync.sh all          # 先 old 再 new
```

同步会删除 NAS 上本地已经不存在的文件，让两端保持一致。
`media/`、`backups/`、`staticfiles/`、`frontend/dist/` 等只存在于远端的目录不参与删除。
先看会删哪些文件用 `DRY_RUN=1`，完全不删用 `PRUNE=0`：
```bash
DRY_RUN=1 ./deploy/sync.sh old    # 只打印将要删除的文件
PRUNE=0   ./deploy/sync.sh old    # 保留远端多余文件
```

### 项目资料目录与 Synology Drive 同步

`/volume1/CompanyFiles/项目跟踪表` 与 Synology Drive 共用。Docker 的 bind mount 写入
不会触发 Drive 的 Advanced Inotify：文件在 File Station/SMB 里能看到，但 Drive 客户端
不会同步。新版改用 NFS 卷 `cono_project_tracking`，让写入经过 NFS，Drive 能正常同步。

一次性配置（DSM）：
1. 控制面板 → 文件服务 → NFS → 启用 NFS（NFSv4.1）。
2. 控制面板 → 共享文件夹 → `CompanyFiles` → 编辑 → NFS 权限 → 新增：
   主机 `192.168.1.202`（或 `192.168.1.0/24`），读写，Squash 选“无映射”。
   新版默认用 `addr=192.168.1.202`；如 NFS 只监听回环，可用 `CONO_NFS_ADDR=127.0.0.1` 覆盖。
3. 重新部署 `./deploy/sync.sh new`；脚本会自动创建并测试 `cono_project_tracking` 卷。
   如果之前建过同名卷但参数不对，先 `sudo docker volume rm cono_project_tracking` 再部署。

验证：在网站上传/改名/删除文件，几秒内 Synology Drive 客户端应看到变化。

如果部署时报 `connection refused`，先在 NAS 上确认 NFS 是否在监听：

```bash
ssh cono-nas 'sudo -n netstat -tlnp | grep 2049'
```

没有输出说明 NFS 服务没启用或没监听；到 DSM 启用 NFS，并勾选 NFSv4.1 支持。

如果暂时不能用 NFS，可设置 `CONO_PROJECT_TRACKING_MODE=bind` 回退到旧的 bind mount，
但网站上传/改名/删除不会触发 Synology Drive 同步。

### 清理 ~ 开头的缓存文件

Office 打开文档时会在同目录生成 `~$xxx.docx`、`~WRL*.tmp` 等临时文件。
`clean_tilde_cache.sh` 递归删除项目跟踪表下 basename 以 `~` 开头的普通文件，
默认只预演：

```bash
./deploy/clean_tilde_cache.sh              # 只列出
./deploy/clean_tilde_cache.sh --yes        # 实际删除
```

NAS 上执行：

```bash
sudo -n /volume1/docker/cono_app/projects/cono_new/deploy/clean_tilde_cache.sh --yes
```

定时清理：DSM 任务计划 → 用户定义的脚本 → 每天执行上面的 `--yes` 命令。

需要同时清理数据库索引时，用 API 管理命令（默认只列出，`--apply` 才删除）：

```bash
sudo -n docker exec cono_api python manage.py clean_project_temp_files
sudo -n docker exec cono_api python manage.py clean_project_temp_files --apply
```

扫描会自动跳过 `~~` / `~$` 文件，清理后不会又被重新索引。

## 双数据库与故障切换

默认主库是 `192.168.1.201:3306`，NAS 上是只读从库
`192.168.1.202:3307`。连接参数统一放在 `deploy/db.env`，`deploy/sync.sh`
和 `deploy/db-failover.sh` 都会读取。

NAS 从库单独用 `deploy/docker-compose.db-replica.yml` 管理，不要混进应用 compose。

### 首次搭建从库

1. 备份并改名 NAS 上的旧数据目录：

```bash
cd /volume1/docker
sudo mv cono_mysql cono_mysql_backup_20261210
sudo mkdir cono_mysql
sudo chown -R 999:999 cono_mysql
```

2. 启动空库。首次导入和配置复制时必须关闭只读：

```bash
export DB_ROOT_PASSWORD='NAS 的 MySQL root 密码'
cd /volume1/docker/cono_app
sudo env DB_ROOT_PASSWORD="$DB_ROOT_PASSWORD" \
  DB_READ_ONLY=OFF DB_SUPER_READ_ONLY=OFF \
  docker compose --env-file deploy/db.env \
  -f deploy/docker-compose.db-replica.yml up -d
```

3. 在 201 导出并导入 NAS：

```bash
mysqldump --single-transaction --quick --routines --triggers --events \
  --source-data=2 --set-gtid-purged=OFF --default-character-set=utf8mb4 \
  --databases cono -h 127.0.0.1 -u root -p > cono.sql

mysql -h 127.0.0.1 -P 3307 -u root -p < cono.sql
```

`mysqldump --databases cono` 只导出业务库，不会导出 MySQL 账号。NAS 上必须另外创建
应用账号，密码与 `deploy/db.env` 的 `DB_PASSWORD` 一致，否则页面测试会报
`1045 Access denied for user 'cono'@'192.168.1.202'`：

```bash
sudo docker exec -it cono_db_replica mysql -uroot -p
```

```sql
CREATE USER IF NOT EXISTS 'cono'@'%' IDENTIFIED BY '与 db.env 相同的密码';
ALTER USER 'cono'@'%' IDENTIFIED BY '与 db.env 相同的密码';
GRANT ALL PRIVILEGES ON cono.* TO 'cono'@'%';
FLUSH PRIVILEGES;
```

如果容器已经处于 `super_read_only=ON`，先临时执行
`SET GLOBAL super_read_only=OFF;`，建好账号后再改回 `ON`。应用账号只需要 `cono`
库的权限，不要给全局权限。

4. 在 201 创建复制账号：

```sql
CREATE USER 'repl'@'192.168.1.202' IDENTIFIED BY '强密码';
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'192.168.1.202';
FLUSH PRIVILEGES;
```

5. 从 dump 文件头部找到 `CHANGE MASTER TO MASTER_LOG_FILE=...` 的
   `MASTER_LOG_FILE` / `MASTER_LOG_POS`，在 NAS 上启动复制：

```sql
CHANGE REPLICATION SOURCE TO
  SOURCE_HOST='192.168.1.201',
  SOURCE_PORT=3306,
  SOURCE_USER='repl',
  SOURCE_PASSWORD='强密码',
  SOURCE_LOG_FILE='mysql-bin.000123',
  SOURCE_LOG_POS=456789;
START REPLICA;
SHOW REPLICA STATUS\G
```

6. 复制正常后恢复只读。把 NAS 上 `deploy/db.env` 的
   `DB_READ_ONLY` / `DB_SUPER_READ_ONLY` 改回 `ON`，再重建容器：

```bash
sudo env DB_ROOT_PASSWORD="$DB_ROOT_PASSWORD" \
  docker compose --env-file deploy/db.env \
  -f deploy/docker-compose.db-replica.yml up -d --force-recreate
```

手动命令用 `sudo`（会提示输入 NAS 登录密码）。部署脚本内部用
`sudo -n docker`，需要 `cono` 对 docker 有免密权限；可先验证：

```bash
sudo -n /var/packages/ContainerManager/target/usr/bin/docker ps
```

`sync.sh` 默认保留 NAS 上的 `deploy/db.env`，不会再拿本地旧值覆盖线上主备切换结果；
确实要强制推送本地配置时用 `DB_ENV_PUSH=1 ./deploy/sync.sh ...`。

### 日常检查

```bash
DB_ROOT_PASSWORD='NAS 的 MySQL root 密码' ./deploy/sync.sh db-status
```

### 201 故障时切换

```bash
DB_ROOT_PASSWORD='NAS 的 MySQL root 密码' ./deploy/sync.sh db-promote
```

201 真正宕机时，NAS 从库的 `Replica_IO_Running` 会变成 `Connecting`，
`Replica_SQL_Running` 通常仍是 `Yes`。脚本允许这种情况继续，但会提示确认
`Seconds_Behind_Source`；只有 SQL 线程也停了才需要 `FORCE=1`。

脚本会：

- 停止并重置 NAS 从库复制；
- 取消 `read_only`；
- 把 `deploy/db.env` 的 `DB_HOST` 改为 NAS；
- 重建 NAS MySQL 容器；
- 重建 `cono_api`、`cono_web` 和 `cono_backup`；
- 校验 8000 / 8001 / API 端口。

切换后 NAS 就是主库。201 修好后不要直接启动成主库，应先作为 NAS 的从库
重新同步，确认追平后再决定是否切回。

> 当前 201 是 `lower_case_table_names=1`、`gtid_mode=OFF`，NAS 必须保持
> `lower-case-table-names=1`，复制使用 binlog 文件名 + 位置，不使用 GTID。

### 新版「数据库管理」页

新版 8001 的「系统管理 → 数据库管理」包含两个页签：

- **备份与恢复**：创建、恢复、删除备份；恢复使用异步任务，页面会轮询进度。
- **数据库设置**：查看当前库、原主库 201、NAS 备用库、最近备份；测试连接；
  一键提升 NAS 从库、切回原主库 201；恢复最近一次备份。

切换流程由 `POST /api/database/switch/` 完成：用页面输入的 NAS root 密码连接
3307，检查复制延迟，执行 `STOP REPLICA / RESET REPLICA ALL / SET GLOBAL
read_only=OFF`，确认应用账号可连接后原子改写 NAS 上的 `deploy/db.env`。如果 NAS
还没有配置复制、但已经恢复过最新备份，可勾选“强制切换”跳过复制检查。新版 API
和老版 `cono_web` 的 `RuntimeDatabaseMiddleware` 会在下一个请求读取该文件并切换
Django 连接，不需要重启容器；`cono_backup` 的备份命令也优先读 `db.env`，后续
定时备份会落到 NAS 主库。

> 201 完全宕机时，8001 页面通常也无法登录（JWT 校验要查库）。此时仍使用
> `DB_ROOT_PASSWORD=... ./deploy/sync.sh db-promote` 做带外切换；数据库管理页适合
> 计划内切换、演练，以及 201 还可访问时的提前操作。

### 从 NAS 切回 201

201 恢复后，先在 NAS 主库上手动创建一份最新备份，再进入「数据库设置」：

1. 点击「切换回原主库 201」，输入 NAS MySQL root 密码。
2. 系统确认 201 可写后，把 NAS 设回 `read_only=ON`，并把 `DB_HOST` 改回 201。
3. 切换完成后点击「恢复最近备份」，把 NAS 上产生的新数据恢复到 201。
4. 恢复完成后检查业务数据、用户和日志，再确认是否恢复 NAS 从库复制。

`deploy/db.env` 中的 `DB_PRIMARY_HOST` / `DB_PRIMARY_PORT` 固定指向原主库 201，
即使当前已经切到 NAS 也不会丢失，用于页面判断和切回。

`deploy/db.env` 不再参与整仓同步：`sync.sh` 默认读取并保留 NAS 上的版本，
`db-failover.sh` 也优先读取 NAS 版本，避免 Mac 上的旧 201 配置把线上切回去。
需要把本地 `db.env` 强推到 NAS 时使用 `DB_ENV_PUSH=1`。

> 页面切换只执行 MySQL 的 `SET GLOBAL`，不会重建 `cono_db_replica` 容器。切换后
> 不要手动 `docker restart cono_db_replica`；确实需要重启时，用
> `docker compose --env-file deploy/db.env -f deploy/docker-compose.db-replica.yml up -d`
> 让 `DB_READ_ONLY=OFF` 进入容器启动参数。

## 测试账号
`USE_SQLITE=1 ./start.sh` 会建本地测试账号 **admin / admin123**。
连生产库时用生产账号，密码与 192.168.1.201 的 cono 库一致。

## 说明
- 本地默认连 192.168.1.201 的生产库（与线上账号一致）；`USE_SQLITE=1` 时改用
  `local_cono.sqlite3`，不碰线上数据。
- 上线时新版 API 通过 `USE_MYSQL=1` 连同一个 cono 库，与老系统共用 user 表。
- 老版代码（`cono/`、`cono_new/`、`manage.py`）由老系统维护，新系统只读复用其模型与 settings。

## 迁移规则（重要）
表结构只由 `cono/migrations` 管理。`api/core` 没有自己的模型（`core/models.py` 全部
`from cono.models import *`），它的 `core/migrations/0001~0003` 是三个空迁移，只为兼容
记录过这三个版本号的旧库，不产生任何数据库操作。

千万不要在 `api/` 目录下执行 `makemigrations core` 并提交结果：core 检测不到任何模型，
生成的会是 `DeleteModel`，apply 之后会把老版系统正在用的 `contract` / `customer` /
`invoice` 等共享表 DROP 掉。历史上这三个迁移曾重复定义整套表，导致新库 `migrate`
直接报 `table xxx already exists`。模型有改动时，在仓库根目录对 `cono` 生成迁移。

## 路径约定（重要）
新版 `BASE_DIR` 是 `api/`，老版是仓库根，两者容器里都挂在 `/app`。
所以凡是"两边要共享"的目录都必须显式指向仓库根，不能用 `BASE_DIR`：

| 目录 | 老版 | 新版（settings 里显式指定） | NAS 挂载 |
|------|------|------------------------------|----------|
| media | `BASE_DIR/media` = `/app/media` | `PROJECT_ROOT/media` = `/app/media` | `/volume1/docker/cono_media` |
| backups | `BASE_DIR/backups` = `/app/backups` | `BACKUP_DIR` = `/app/backups` | `/volume1/docker/cono_backups` |

两者都可用 `DJANGO_MEDIA_ROOT` / `DJANGO_BACKUP_DIR` 覆盖。曾出现的问题：
新版用 `BASE_DIR/media` 会落到 `/app/api/media`，Nginx 的 `/media/` alias 读不到，
上传的附件 404；新版备份同样会落到 `/app/api/backups`，网页备份管理看不到定时备份。

## 备份容器
`cono_backup` 用 `cono_api` 镜像，必须执行 `python api/manage.py backup_database`。
该镜像只有 PyMySQL，跑根目录 `manage.py`（`cono_new.settings`，依赖 mysqlclient）
会直接 `ImproperlyConfigured: Did you install mysqlclient?` 而静默失败。
