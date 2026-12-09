# 云端只读站点操作手册（Phase 1）

> 目标：本地/NAS 继续作为主系统；云服务器 `app.coniigbt.com` 只读运行，
> 外网用户能登录、查看数据、下载公告附件，但不能新增/修改/删除。
>
> 数据库：本地 192.168.1.201 主库 → 云 MySQL 只读副本（单向复制）。
> 代码：Git + CI 或 `update.sh`；media：NAS → 云单向 rsync。

## 0. 开始前确认

| 项目 | 需要确认 |
| --- | --- |
| 数据库主机 | 192.168.1.201 是 Windows 还是 Linux？能否改 `my.cnf/my.ini` 并重启 MySQL？ |
| binlog | 现在是否已开启 `log_bin`？ |
| MySQL 版本 | 5.7 还是 8.0？ |
| 网络 | 192.168.1.201 能否装 Tailscale？不能的话用 NAS 做子网路由或 socat 转发 |
| 云服务器 | 宝塔已装，Nginx/MySQL 8.0/Python 3.11 可用，SSH 可登录 |
| 磁盘 | 数据库 + media + 30% 余量 |
| 域名 | `app.coniigbt.com` 已解析到云服务器，SSL 可申请 |

先记下三个 IP/地址：

- 云服务器公网 IP：`<cloud-ip>`
- 数据库主机 Tailscale IP（或 NAS Tailscale IP + 转发端口）：`<db-tailscale-ip>`
- 云服务器 Tailscale IP：`<cloud-tailscale-ip>`

---

## 1. 云服务器准备

### 1.1 宝塔装软件

软件商店安装：

- Nginx 1.24+
- MySQL 8.0
- Python 3.11（或系统 Python 3.11）
- 可选：phpMyAdmin（导入 dump 方便）

### 1.2 建站点

宝塔 → 网站 → 添加站点：

- 域名：`app.coniigbt.com`
- 根目录：`/www/wwwroot/cono/frontend/dist`
- 不选 PHP
- 数据库：先不建（后面手工建）

### 1.3 云 MySQL 配置

编辑 MySQL 配置（宝塔 → 数据库 → 配置修改），加入：

```ini
[mysqld]
server-id=2
relay_log=relay-bin
read_only=ON
super_read_only=ON
```

> `super_read_only=ON` 会阻止应用写业务表；复制线程不受影响。
> 先导入数据，再确认 `read_only` 生效。

重启 MySQL。

---

## 2. 网络：让云能访问 192.168.1.201:3306

三选一，优先方案 A。

### 方案 A：在数据库主机装 Tailscale（推荐）

在 192.168.1.201 安装 Tailscale 并登录，记下它的 Tailscale IP。
MySQL 的 `bind-address` 允许 Tailscale 网段（或 `0.0.0.0` + 防火墙只放行 Tailscale）。
云服务器也装 Tailscale，登录同一个 tailnet。

云上测试：

```bash
tailscale status
nc -vz <db-tailscale-ip> 3306
```

### 方案 B：NAS 做 Tailscale 子网路由

如果 192.168.1.201 不能装 Tailscale，在 NAS（192.168.1.202）上：

```bash
tailscale up --advertise-routes=192.168.1.0/24
```

到 Tailscale 管理后台批准这条路由。云上就能访问 `192.168.1.201:3306`。

### 方案 C：NAS 上用 socat 转发

在 NAS 上跑一个只监听 Tailscale IP 的转发容器：

```bash
docker run -d --name cono-mysql-proxy --restart unless-stopped --network host \
  alpine/socat TCP-LISTEN:3307,bind=<nas-tailscale-ip>,fork,reuseaddr \
  TCP:192.168.1.201:3306
```

云上复制时 `SOURCE_HOST=<nas-tailscale-ip>`、`SOURCE_PORT=3307`。
防火墙只放行 Tailscale 网段到 3307。

---

## 3. 本地 MySQL 开 binlog、建复制账号

在 192.168.1.201 上执行：

```sql
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'server_id';
SHOW VARIABLES LIKE 'gtid_mode';
```

### 3.1 如果 log_bin=OFF

编辑 MySQL 配置（Linux 常见 `/etc/my.cnf`；Windows 常见
`C:\ProgramData\MySQL\MySQL Server 8.0\my.ini`）：

```ini
[mysqld]
server-id=1
log_bin=mysql-bin
binlog_format=ROW
binlog_expire_logs_seconds=604800
# 可选，推荐开 GTID；开了就用 SOURCE_AUTO_POSITION=1
gtid_mode=ON
enforce_gtid_consistency=ON
```

重启 MySQL（需要短暂停机）。

### 3.2 建复制账号

```sql
CREATE USER 'repl'@'%' IDENTIFIED BY '<强密码>';
GRANT REPLICATION SLAVE ON *.* TO 'repl'@'%';
FLUSH PRIVILEGES;
```

> 能限定来源 IP 就限定（云服务器 Tailscale IP）；否则用 `%` + Tailscale ACL/防火墙。
> 不要给 `repl` 业务库写权限。

### 3.3 确认

```sql
SHOW MASTER STATUS;   -- 5.7
SHOW BINARY LOG STATUS; -- 8.0.22+
```

能看到 binlog 文件名/位置或 GTID 即可。

---

## 4. 全量导出并导入云库

在能访问 192.168.1.201 的机器（Mac 或 NAS）上：

```bash
# MySQL 8.0
mysqldump -h 192.168.1.201 -u cono -p \
  --single-transaction --source-data=2 \
  --routines --triggers --default-character-set=utf8mb4 \
  cono > cono.sql

# MySQL 5.7 把 --source-data=2 换成 --master-data=2
```

> `--single-transaction` 适合 InnoDB；如果有 MyISAM 表，需要 `--lock-all-tables`（停机）。
> 如果 GTID 导入报错，改用 `--set-gtid-purged=OFF`，后面用 binlog 文件/位置复制。

上传 `cono.sql` 到云服务器，然后：

```bash
mysql -u root -p <<'SQL'
CREATE DATABASE cono CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'cono'@'localhost' IDENTIFIED BY '<强密码>';
GRANT ALL PRIVILEGES ON cono.* TO 'cono'@'localhost';
FLUSH PRIVILEGES;
SQL

mysql -u cono -p cono < cono.sql
```

检查：

```sql
USE cono;
SHOW TABLES;
SELECT COUNT(*) FROM user;
SELECT COUNT(*) FROM announcement;
```

---

## 5. 配置云 MySQL 只读副本

### 5.1 开只读

```sql
SET GLOBAL read_only=ON;
SET GLOBAL super_read_only=ON;
SELECT @@read_only, @@super_read_only;
```

### 5.2 配置复制

有 GTID：

```sql
CHANGE REPLICATION SOURCE TO
  SOURCE_HOST='<db-tailscale-ip>',
  SOURCE_PORT=3306,
  SOURCE_USER='repl',
  SOURCE_PASSWORD='<强密码>',
  SOURCE_AUTO_POSITION=1,
  GET_SOURCE_PUBLIC_KEY=1;
```

没有 GTID（用 dump 里的 binlog 位置）：

```sql
CHANGE REPLICATION SOURCE TO
  SOURCE_HOST='<db-tailscale-ip>',
  SOURCE_PORT=3306,
  SOURCE_USER='repl',
  SOURCE_PASSWORD='<强密码>',
  SOURCE_LOG_FILE='mysql-bin.000123',
  SOURCE_LOG_POS=456,
  GET_SOURCE_PUBLIC_KEY=1;
```

### 5.3 忽略站点本地表

云上不记录操作日志/公告已读，也不需要 Django session：

```sql
CHANGE REPLICATION FILTER
  REPLICATE_IGNORE_TABLE = (
    cono.cono_userlog,
    cono.announcement_read,
    cono.django_session,
    cono.django_admin_log
  );
```

### 5.4 启动并检查

```sql
START REPLICA;
SHOW REPLICA STATUS\G
```

确认：

- `Replica_IO_Running: Yes`
- `Replica_SQL_Running: Yes`
- `Seconds_Behind_Source: 0`
- `Last_Error` 为空

MySQL 5.7 把命令换成：

```sql
CHANGE MASTER TO ...;
START SLAVE;
SHOW SLAVE STATUS\G
```

常见错误：

| 错误 | 原因 | 处理 |
| --- | --- | --- |
| 1236 | binlog 已被清理 | 重新 dump/import，或加大 `binlog_expire_logs_seconds` |
| 1062 | 初始数据不一致/唯一键冲突 | 重新全量导入，不要盲目 skip |
| 1045 | 账号/密码/host 不对 | 检查 `repl`@host、`GET_SOURCE_PUBLIC_KEY=1` |
| 2003 | 网络不通 | Tailscale/防火墙/MySQL bind-address |
| 2059 | 认证插件 | `GET_SOURCE_PUBLIC_KEY=1` 或改用 `mysql_native_password` |

---

## 6. 部署云端代码

### 6.1 上传代码

把 `projects/cono_new` 上传到 `/www/wwwroot/cono`（`api/`、`cono/`、`cono_new/`、
`frontend/`、`deploy/` 都要）。

### 6.2 Python 环境

```bash
cd /www/wwwroot/cono/api
python3.11 -m venv .venv
.venv/bin/pip install -U pip
.venv/bin/pip install -r requirements.txt
```

### 6.3 云端 `.env`

`/www/wwwroot/cono/api/.env`（权限 600）：

```dotenv
DJANGO_SECRET_KEY=<随机长字符串>
LEGACY_SECRET_KEY=<与 NAS 当前部署一致，见 deploy/sync.sh>
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=app.coniigbt.com,127.0.0.1,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=https://app.coniigbt.com
DJANGO_BEHIND_HTTPS=1

# 关键：云端只读
CONO_READ_ONLY=1

USE_MYSQL=1
DJANGO_DB_NAME=cono
DJANGO_DB_USER=cono
DJANGO_DB_PASSWORD=<强密码>
DJANGO_DB_HOST=127.0.0.1
DJANGO_DB_PORT=3306

DJANGO_MEDIA_ROOT=/www/wwwroot/cono/media
DJANGO_BACKUP_DIR=/www/wwwroot/cono/backups
DJANGO_CACHE_DIR=/tmp/cono_django_cache
```

> `super_read_only=ON` 下应用写不了业务表；`CONO_READ_ONLY=1` 让中间件提前
> 返回 403，并跳过操作日志、公告已读、附件下载计数。
> `LEGACY_SECRET_KEY` 必须和 NAS 一致，否则老账号密码校验失败。

### 6.4 检查迁移（不要在云上执行 migrate）

```bash
cd /www/wwwroot/cono/api
.venv/bin/python manage.py migrate --check
```

- 通过：说明云库结构和代码一致，继续；
- 不通过：先在 NAS 执行 `./deploy/sync.sh new` 让主库迁移，等复制追平后再回来；
  **云端不要执行 `migrate`**，否则会破坏复制。

### 6.5 静态文件和试跑

```bash
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/gunicorn cono_api.wsgi:application --bind 127.0.0.1:8002 --workers 2 --timeout 300
```

另开终端：

```bash
curl -i http://127.0.0.1:8002/api/
# 期望 401，不是 502
```

### 6.6 systemd

`/etc/systemd/system/cono-api.service`：

```ini
[Unit]
Description=Cono API (read-only cloud)
After=network.target

[Service]
User=www
Group=www
WorkingDirectory=/www/wwwroot/cono/api
EnvironmentFile=/www/wwwroot/cono/api/.env
ExecStart=/www/wwwroot/cono/api/.venv/bin/gunicorn cono_api.wsgi:application \
  --bind 127.0.0.1:8002 --workers 2 --timeout 300 \
  --access-logfile /www/wwwlogs/cono_api_access.log \
  --error-logfile /www/wwwlogs/cono_api_error.log
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

```bash
systemctl daemon-reload
systemctl enable --now cono-api
systemctl status cono-api
```

---

## 7. 前端和 Nginx

### 7.1 前端

本地：

```bash
cd projects/cono_new/frontend
npm ci
npm run build
```

上传 `dist/` 到 `/www/wwwroot/cono/frontend/dist`。

### 7.2 Nginx

宝塔站点配置：

```nginx
server {
    listen 80;
    server_name app.coniigbt.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name app.coniigbt.com;

    root /www/wwwroot/cono/frontend/dist;
    index index.html;

    ssl_certificate     /www/server/panel/vhost/cert/app.coniigbt.com/fullchain.pem;
    ssl_certificate_key /www/server/panel/vhost/cert/app.coniigbt.com/privkey.pem;

    client_max_body_size 110m;

    # 云端不需要 Django admin
    location /admin/ { return 404; }

    location /api/ {
        proxy_pass http://127.0.0.1:8002;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 600s;
        proxy_connect_timeout 30s;
        proxy_send_timeout 600s;
    }

    location /media/ {
        alias /www/wwwroot/cono/media/;
        expires 30d;
    }

    location /static/ {
        alias /www/wwwroot/cono/api/staticfiles/;
        expires 30d;
    }

    location /assets/ {
        expires 30d;
        add_header Cache-Control "public, immutable";
    }

    location = /index.html {
        add_header Cache-Control "no-cache";
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

> `/api/` 的 `proxy_pass` 结尾不要加 `/`，Django 的 URL 本身带 `/api/`。
> SSL 用宝塔 Let's Encrypt，开强制 HTTPS。

---

## 8. media 单向同步（NAS → 云）

### 8.1 首次全量

在 NAS 上（或 Mac）：

```bash
rsync -az --delete /volume1/docker/cono_media/ \
  root@<cloud-ip>:/www/wwwroot/cono/media/
```

云上修权限：

```bash
chown -R www:www /www/wwwroot/cono/media
chmod -R 775 /www/wwwroot/cono/media
```

### 8.2 定时同步

NAS 上配 SSH key 到云，然后 cron：

```cron
*/5 * * * * rsync -az --delete /volume1/docker/cono_media/ root@<cloud-ip>:/www/wwwroot/cono/media/ >> /var/log/cono-media-sync.log 2>&1
```

> `--delete` 会镜像删除；想保险可以加
> `--backup --backup-dir=/www/wwwroot/cono/media-trash/$(date +\%F)`。
> 如果 NAS 不能 SSH 到云，改在 Mac 上跑，或用 Syncthing。

### 8.3 验证

- 打开公告，附件能下载；
- 头像/图片能显示；
- 云 `media/announcement/...` 有文件。

---

## 9. 只读功能验证

用外网账号登录 `https://app.coniigbt.com`：

| 操作 | 期望 |
| --- | --- |
| 登录 | 正常 |
| 列表/详情/统计 | 正常 |
| 公告列表 | 正常 |
| 下载 Windows/Android/iOS 附件 | 正常，文件大小对 |
| 修改资料/保存 | 403「云端为只读模式」 |
| 新增/编辑/删除客户等 | 403 |
| 上传附件/头像 | 403 |
| 修改密码 | 403 |
| 公告标记已读 | 返回成功，但不写库（未读数不变） |
| 页面浏览日志 | 不写库 |

数据库侧确认：

```sql
SELECT COUNT(*) FROM cono_userlog;
SELECT COUNT(*) FROM announcement_read;
SELECT download_count FROM announcement_attachment LIMIT 5;
```

这些值不应该因为云端浏览/下载而增长。

---

## 10. 监控和备份

### 10.1 复制监控

每天/每小时：

```sql
SHOW REPLICA STATUS\G
```

重点：

- `Replica_SQL_Running` 必须是 Yes；
- `Seconds_Behind_Source` 建议 < 60；
- `Last_Error` 为空。

复制断了要立刻告警；云端页面会停在旧数据，但不会写坏主库。

### 10.2 备份

- 本地主库：保持现有备份；
- 云副本：每天 `mysqldump` 一份（可选，但建议）；
- media：NAS 备份 + 云备份；
- 备份保留 60 天，定期恢复演练。

### 10.3 磁盘/日志

- 云磁盘剩余空间；
- `/www/wwwlogs/cono_api_error.log`；
- Nginx 5xx；
- media 同步日志。

---

## 11. 日常更新流程

1. 本地改代码，提交并 push；
2. NAS：`./deploy/sync.sh new`（主库迁移 + 代码 + 重启）；
3. 等复制追平：`SHOW REPLICA STATUS` 的 `Seconds_Behind_Source=0`；
4. 云：`./deploy/cloud/update.sh <commit>`；
   - 脚本里只执行 `migrate --check`，**不要执行 `migrate`**；
5. 云上前端重新构建/上传；
6. 验证登录、列表、公告下载。

云 `update.sh` 示例：

```bash
#!/bin/bash
set -euo pipefail
APP=/www/wwwroot/cono
cd "$APP"

git fetch --tags
git checkout "${1:-main}"

cd api
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate --check
.venv/bin/python manage.py collectstatic --noinput

cd ../frontend
npm ci
npm run build

sudo systemctl restart cono-api
sudo nginx -t && sudo nginx -s reload
```

> 如果云服务器不是 Git 仓库，用 rsync 上传代码后执行同样的 `migrate --check`。

---

## 12. 常见问题

| 现象 | 排查 |
| --- | --- |
| 云 API 502 | `systemctl status cono-api`；`curl 127.0.0.1:8002/api/`；看 error log |
| 登录 403 | 只读白名单路径是否带尾斜杠；`/api/auth/login/` |
| 下载 500 | 附件文件不在云 media；检查 rsync、权限、Nginx alias |
| 下载后计数报错 | 确认云端代码已包含只读跳过逻辑；`CONO_READ_ONLY=1` |
| 标记已读报错 | 同上；只读模式应返回 200 不写库 |
| 页面正常但数据不更新 | 复制断了；`SHOW REPLICA STATUS` 看 `Last_Error` |
| 复制 1236 | binlog 被清理；重新 dump 或加大保留时间 |
| 复制 1062 | 初始数据不一致；重新全量导入 |
| 云上写入仍成功 | 检查 `super_read_only`、`CONO_READ_ONLY`、中间件是否加载 |
| media 404 | `alias` 路径、`www:www` 权限、rsync 是否跑到 |
| SSL 报错 | 宝塔证书、Cloudflare Full (strict) |

---

## 13. 验收清单

- [ ] Tailscale/WireGuard 连通，云能访问数据库主机 3306
- [ ] 本地 MySQL `log_bin=ON`、`binlog_format=ROW`
- [ ] `repl` 账号可复制
- [ ] 全量 dump/import 成功，关键表行数一致
- [ ] 云 `SHOW REPLICA STATUS` 两个 Yes、延迟 0、无错误
- [ ] 云 MySQL `read_only=ON`、`super_read_only=ON`
- [ ] 云 `.env` 有 `CONO_READ_ONLY=1`
- [ ] 云 gunicorn/systemd 正常
- [ ] Nginx + HTTPS 正常
- [ ] 前端 dist 已上传
- [ ] media 首次同步 + 定时同步
- [ ] 登录/列表/详情/公告正常
- [ ] 三个安装包附件都能下载
- [ ] 修改/新增/删除/上传都返回 403
- [ ] 云端浏览不增加 `cono_userlog`/`announcement_read`/下载计数
- [ ] 复制监控和备份已配置
