# 科诺系统上云部署方案（宝塔面板 + app.coniigbt.com）

> 本文按域名 `app.coniigbt.com` 编写；如果实际域名是 `app.conigbt.com`，请全文替换。
> 目标：把新版系统（Vue 前端 + Django DRF API）部署到外网云服务器，通过
> `https://app.coniigbt.com` 访问，NAS 上的老系统保留为回滚备份。

## 1. 目标架构

```
Internet
   │  DNS: app.coniigbt.com -> 云服务器公网 IP
   ▼
云服务器（宝塔）
   ├── Nginx 443
   │     ├── /              -> /www/wwwroot/cono/frontend/dist  (Vue SPA)
   │     ├── /api/          -> 127.0.0.1:8002 (gunicorn cono_api)
   │     ├── /media/        -> /www/wwwroot/cono/media           (头像/公告附件)
   │     └── /static/       -> /www/wwwroot/cono/api/staticfiles (Django admin)
   ├── MySQL 8.0（只监听 127.0.0.1:3306）
   └── gunicorn cono_api（127.0.0.1:8002，systemd 或宝塔 Python 项目）
```

关键点：

- 前端和 API **同域**，前端 `baseURL` 是 `/api`，不需要额外配 CORS。
- Django 的 URL 本身带 `/api/` 前缀，所以 Nginx 必须写
  `proxy_pass http://127.0.0.1:8002;`（**结尾不要加 /**），把 `/api/...` 原样转给后端。
- 云服务器不能访问 NAS 内网（192.168.1.x），所以 **MySQL 和 media 必须迁移到云上**，
  不能继续连 NAS 的数据库。

## 2. 资源与前置条件

| 项目 | 建议 |
| --- | --- |
| 云服务器 | 2 核 4G 起步，系统盘 40G+，数据盘按 media 实际大小预留 |
| 操作系统 | Ubuntu 22.04/24.04 或 Debian 12（宝塔支持即可） |
| 宝塔 | 已安装，装好 Nginx、MySQL 8.0、Python 3.11 |
| 域名 | `app.coniigbt.com` 的 A 记录指向云服务器公网 IP |
| 备案 | 服务器在中国大陆必须完成 ICP 备案，否则 80/443 会被拦截；香港/海外不需要 |
| 本地工具 | MySQL 客户端、ssh/scp、Node 20（构建前端用） |
| 迁移数据 | 生产库 `cono` 的 mysqldump、NAS 的 `/volume1/docker/cono_media`、三个安装包 |

## 3. 服务器目录规划

云服务器上的 `/www/wwwroot/cono` 对应仓库里的 `projects/cono_new`：

```
/www/wwwroot/cono/
├── api/                 # Django 工程（含 manage.py、requirements.txt）
│   ├── .venv/           # 虚拟环境
│   ├── .env             # 环境变量（不要提交到 git）
│   └── staticfiles/     # collectstatic 产物
├── cono/                # 老版模型（API 依赖）
├── cono_new/            # 老版 settings（API 权限/菜单依赖）
├── frontend/dist/       # Vue 构建产物
├── media/               # 上传头像、公告附件等
├── backups/             # 数据库备份
├── windows/build/       # Windows 安装包（发公告用）
├── android/build/       # Android APK
└── ios/build/           # iOS IPA
```

> `api/cono_api/settings.py` 会把 `PROJECT_ROOT`（即 `/www/wwwroot/cono`）加入
> `sys.path`，所以 `cono/`、`cono_new/` 必须一起上传，不能只传 `api/`。

## 4. 数据迁移

### 4.1 先做全量备份

在能访问 NAS 数据库的机器（你的 Mac）上执行：

```bash
# 数据库（InnoDB 用 --single-transaction 保证一致性）
mysqldump -h 192.168.1.201 -u cono -p \
  --single-transaction --routines --triggers \
  --default-character-set=utf8mb4 cono > cono.sql

# media（头像、公告附件、合同扫描件等，按实际大小预留时间）
ssh cono-nas 'tar -czf - -C /volume1/docker/cono_media .' > cono_media.tar.gz
```

> 迁移期间老系统如果还在写入，dump 之后的新数据不会进云库。正式切换时建议：
> 停老系统写入 → 重新 dump → 同步 media → 导入云库 → 切 DNS。详见第 10 节。

### 4.2 云上建库并导入

```bash
mysql -u root -p <<'SQL'
CREATE DATABASE cono CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'cono'@'localhost' IDENTIFIED BY '<强密码>';
GRANT ALL PRIVILEGES ON cono.* TO 'cono'@'localhost';
FLUSH PRIVILEGES;
SQL

mysql -u cono -p cono < cono.sql
```

导入后检查：

```sql
USE cono;
SHOW TABLES;
SELECT COUNT(*) FROM user;
SELECT COUNT(*) FROM announcement;
```

### 4.3 上传 media

把 `cono_media.tar.gz` 上传到服务器后：

```bash
mkdir -p /www/wwwroot/cono/media
tar -xzf cono_media.tar.gz -C /www/wwwroot/cono/media
chown -R www:www /www/wwwroot/cono/media
chmod -R 775 /www/wwwroot/cono/media
```

## 5. 后端部署

### 5.1 上传代码

把 `projects/cono_new` 下的内容上传到 `/www/wwwroot/cono`，排除：

- `frontend/node_modules`
- `api/.venv`
- `media`、`backups`
- `frontend/dist`（单独上传构建产物）

可以用 Git：

```bash
cd /www/wwwroot
git clone https://github.com/wkonline/my-ai-archive.git tmp
cp -a tmp/projects/cono_new/. /www/wwwroot/cono/
rm -rf tmp
```

### 5.2 Python 环境

```bash
cd /www/wwwroot/cono/api
python3.11 -m venv .venv
.venv/bin/pip install -U pip
.venv/bin/pip install -r requirements.txt
```

### 5.3 环境变量

新建 `/www/wwwroot/cono/api/.env`（权限 600）：

```dotenv
DJANGO_SECRET_KEY=<随机长字符串>
LEGACY_SECRET_KEY=<与当前 NAS 部署保持一致，见 deploy/sync.sh>
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=app.coniigbt.com,127.0.0.1,localhost
DJANGO_CSRF_TRUSTED_ORIGINS=https://app.coniigbt.com
DJANGO_BEHIND_HTTPS=1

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

说明：

- `LEGACY_SECRET_KEY` 必须和当前 NAS 部署一致，否则老账号密码校验会全部失败。
- 换 `DJANGO_SECRET_KEY` 会让已签发的 JWT 失效，用户重新登录一次即可。
- `DJANGO_BEHIND_HTTPS=1` 会让 Django 信任 Nginx 的
  `X-Forwarded-Proto: https`，并给 session/CSRF cookie 加 Secure。

### 5.4 迁移、静态文件、试跑

```bash
cd /www/wwwroot/cono/api
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/gunicorn cono_api.wsgi:application --bind 127.0.0.1:8002 --workers 2 --timeout 300
```

另开终端确认：

```bash
curl -i http://127.0.0.1:8002/api/
# 期望 401（服务已响应未认证请求），不是 502
```

### 5.5 systemd 服务

`/etc/systemd/system/cono-api.service`：

```ini
[Unit]
Description=Cono API (gunicorn)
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

> 也可以用宝塔「Python 项目管理器」创建项目，启动命令同上；但 systemd 更稳，
> 宝塔升级/重启后不容易掉。

## 6. 前端部署

推荐在本地构建后上传，服务器不用装 Node：

```bash
cd projects/cono_new/frontend
npm ci
npm run build
# 把 dist/ 上传到 /www/wwwroot/cono/frontend/dist
```

`dist/QQimage` 会随构建一起生成，系统头像不依赖后端。

服务器上：

```bash
mkdir -p /www/wwwroot/cono/frontend/dist
# 解压/上传 dist 内容
chown -R www:www /www/wwwroot/cono/frontend
```

## 7. Nginx + SSL

宝塔里新建站点：

- 域名：`app.coniigbt.com`
- 根目录：`/www/wwwroot/cono/frontend/dist`
- 不要选 PHP
- 申请 Let's Encrypt 证书，开启强制 HTTPS

站点配置里加入/确认以下内容（`proxy_pass` 结尾不要加 `/`）：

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

> 宝塔会自动生成 SSL 相关配置；把上面的 location 段合并进去即可。
> 如果用了 Cloudflare，SSL 模式选 Full (strict)。

## 8. 发布 App 下载公告

安装包上传到：

```
/www/wwwroot/cono/windows/build/ConoAftersales-Setup-1.8.0.exe
/www/wwwroot/cono/android/build/ConoAftersales-1.8.0-build5.apk
/www/wwwroot/cono/ios/build/ConoAftersales-1.8.0-build27.ipa
```

然后：

```bash
cd /www/wwwroot/cono/api
.venv/bin/python manage.py publish_app_release_announcement
```

命令会：

- 校验三个安装包的 SHA256；
- 创建置顶公告；
- 把三个文件写入 `/www/wwwroot/cono/media/announcement/...`；
- 生成 3 个附件下载链接。

公告已存在时跳过；需要重建加 `--force`。

> 公告附件网页上传上限已提升到 100MB，Windows 安装包 57MB 现在也能直接在网页上传；
> 批量发布仍建议用这个命令，直接写 media 并校验 SHA256。

## 9. 原生 App 的服务器地址

上云后，三端默认地址要从 `http://192.168.1.202:8001` 改成
`https://app.coniigbt.com`，否则新装的 App 还会连内网。

| 端 | 位置 |
| --- | --- |
| iOS | `ios/ConoAftersales/Sources/APIClient.swift`、`LoginView.swift`、`SettingsView.swift`、`ProfileView.swift` |
| Android | `android/.../data/SessionStore.kt` 的 `DEFAULT_SERVER` |
| Windows | `windows/ConoAftersales/Services/SettingsStore.cs`、`MainWindow.xaml.cs`、`Views/LoginPage.xaml.cs` |

改完重新出包：

- iOS：Build 28（`ios-native-v8.0-build28`）
- Android：versionCode 6
- Windows：1.8.1

已安装的用户也可以在登录页/设置页手动填 `https://app.coniigbt.com` 临时过渡。

## 10. 上线切换

1. 提前 1 天把 DNS TTL 调到 300 秒。
2. 选维护窗口，停止老系统写入（或直接停 `cono_web`）。
3. 重新 dump 数据库、同步 media（见 4.1）。
4. 云上导入数据库、覆盖 media。
5. 启动 `cono-api`，用 `curl` 和浏览器做一轮冒烟测试。
6. 修改 DNS A 记录指向云服务器，等待生效。
7. 观察 Nginx/API 日志、登录、公告下载、附件上传。
8. NAS 保持原样 1～2 周，作为回滚备份。

回滚：DNS 改回 NAS 的地址；NAS 上的数据库/media 不要提前删。

## 11. 安全与备份

- 宝塔面板：改端口、强密码、开 2FA、限制 IP；面板不要裸奔在公网。
- SSH：密钥登录，禁用 root 密码登录，装 fail2ban。
- 防火墙：只开 80/443/SSH；MySQL 3306 只监听 127.0.0.1；8002 不要对公网开放。
- Django：`DEBUG=false`、`ALLOWED_HOSTS`、`CSRF_TRUSTED_ORIGINS`、HTTPS、Secure Cookie。
- `.env` 权限 600，不提交 Git；数据库用最小权限账号。
- 备份：数据库每天 `backup_database`/mysqldump，media 每天 rsync；保留 60 天，定期做恢复演练。
- Nginx 限制上传 60MB；公告附件下载超时已放宽到 600s。

## 12. 验收清单

- [ ] `https://app.coniigbt.com/` 返回 200，证书有效
- [ ] `https://app.coniigbt.com/api/` 返回 401（不是 502）
- [ ] 登录成功，验证码正常
- [ ] 我的资料：头像、性别、手机、入职时间正常
- [ ] 修改资料：上传头像、系统头像、部门可保存
- [ ] 公告：置顶的 App 1.8.0 公告可见
- [ ] 附件：Windows/Android/iOS 三个文件都能下载，大小正确
- [ ] 管理页面：客户、产品、合同、用户、权限、备份正常
- [ ] 图片/合同附件上传、预览正常
- [ ] iOS/Android/Windows 用新域名能登录
- [ ] 数据库/媒体备份任务已生效

## 13. 宝塔操作顺序（速查）

1. 软件商店安装 Nginx、MySQL 8.0、Python 3.11。
2. 网站 → 添加站点：`app.coniigbt.com`，根目录 `.../frontend/dist`，不建数据库/PHP。
3. 数据库 → 添加数据库 `cono`（utf8mb4）→ 导入 `cono.sql`。
4. 文件 → 上传代码到 `/www/wwwroot/cono`、`dist`、`media`、三个安装包。
5. 终端 → 建 venv、`pip install`、`migrate`、`collectstatic`。
6. 宝塔 Python 项目或 systemd 启动 gunicorn（127.0.0.1:8002）。
7. 网站设置 → 反向代理/配置文件 → 加 `/api/`、`/media/`、`/static/`。
8. 网站设置 → SSL → Let's Encrypt → 强制 HTTPS。
9. 终端执行 `publish_app_release_announcement`。
10. 按第 12 节验收。

## 14. 关于宝塔面板账号

方案阶段不需要面板账号。如果后续要我直接操作：

- 我的运行环境需要能访问面板地址（公网可访问；只在局域网内不行）；
- 建议新建一个**临时**宝塔账号，只给网站/文件/数据库权限，用完删除；
- 不要在聊天里贴长期密码；优先用 SSH 密钥或临时密码；
- 我不会把凭据写进仓库或日志。

## 15. 需要先确认的点

1. 域名到底是 `app.coniigbt.com` 还是 `app.conigbt.com`。
2. 云服务器在中国大陆还是香港/海外（决定是否需要 ICP 备案）。
3. 老系统是否继续使用：如果继续用，云库和 NAS 库会分叉，需要决定停老系统还是做同步。
4. `media` 目录实际大小，决定云盘容量和迁移时间。
5. 生产库 MySQL 版本（5.7/8.0），导入前先在测试库验证。
6. 原生 App 是否要一起换默认域名（建议一起，否则新装用户连不上）。
