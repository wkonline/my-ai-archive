# cono_new 项目说明

Django DRF（`api/`）+ Vue3/Element Plus（`frontend/`），老系统在 `cono/`。部署到 NAS 192.168.1.202。

## 目录与脚本

```
cono_new/
├── cono/  cono_new/  manage.py   # 老系统（前后端不分离，8000）
├── api/                          # 新版 API（DRF，8001/8002）
├── frontend/                     # 新版前端（Vue3，5173 / Nginx 8001）
├── deploy/
│   ├── sync.sh                   # NAS 部署：old | new | vue | announce | migrate | all（由 scripts/sync.sh nas 调用）
│   ├── nginx-new.conf
│   └── docker-compose.new.yml
├── start.sh                      # 本地一键启停 8000/8001/5173（唯一实现）
└── local_test_settings.py        # 老系统本地设置（去 whitenoise，可选 SQLite）
```

- 本地启动：`./start.sh`（不可达生产库时加 `USE_SQLITE=1`）。
  支持 `start | restart | stop | status | log [old|api|web|all]`。
  `api/.venv` 与 `frontend/node_modules` 都不入库，首次运行脚本会自动创建并安装依赖。
  `USE_SQLITE=1` 会自动 migrate 并建测试账号 `admin / admin123`。

### 同步入口：仓库根目录 `scripts/sync.sh`
三个方向统一走这一个脚本，不要再用其它方式手工同步：
```bash
./scripts/sync.sh pull      # git → 本地（只快进，分叉时拒绝并提示）
./scripts/sync.sh push      # 本地 → git（默认只提交已跟踪文件 + 自动变基 + 推送）
./scripts/sync.sh nas old   # 本地 → NAS 老版（默认 old；默认 SKIP_MIGRATE=1）
./scripts/sync.sh all all   # pull → push → NAS all（old + new，跳过迁移）
./scripts/sync.sh sync-all  # pull → push → old → new → migrate（完整同步）
./scripts/sync.sh status    # 本地 / 远程状态
./scripts/sync.sh dev       # 本地开发服务（透传 start.sh 的参数）
```
`nas` 的目标沿用 `deploy/sync.sh` 的 `old | new | vue | announce | migrate |
all | db-status | db-promote`，默认 `old`。直接 `nas all` 默认被拒绝；菜单 4 会设置
`ALLOW_ALL=1` 执行 `old + new`，但仍跳过迁移。完整同步用 `sync-all`，按
`old → new → migrate` 顺序执行。
`push` 默认不提交未跟踪文件；确需一起提交时设 `PUSH_UNTRACKED=1`。
不带参数运行进入交互菜单，macOS 双击 `Sync.command` 走的就是这条路径：
菜单 3 选择 NAS 目标（含 all），菜单 4 拉取/推送后部署 NAS all（不迁移），
菜单 7 拉取/推送后部署 old、new 并执行数据库迁移。

底层部署细节：
- 老系统：`deploy/sync.sh old`（tar 上传；数据库地址、生产环境变量或启动命令变化时
  用 `docker compose` 重建容器，否则 `docker restart cono_web`；不重建镜像）。代码通过
  `/volume1/docker/cono_app:/app` bind mount 生效，compose 显式指定 `gunicorn` 启动命令，
  避免旧镜像的 `cp /host_app/...` CMD 继续生效；重建后自动检查并补装
  `xlrd/pandas/openpyxl/django/cryptography`。
- 新系统：`deploy/sync.sh new`（重建 API 镜像与容器 + 重载 Nginx；迁移由 wrapper
  默认跳过，需单独执行 `./scripts/sync.sh nas migrate`）
- 只同步前端产物：`deploy/sync.sh vue [文件]`
- 同步会删除 NAS 上本地已不存在的文件；`DRY_RUN=1` 只打印，`PRUNE=0` 关闭删除
- macOS 的 `tar` 会把 `com.apple.provenance` 扩展属性写成 pax 头，NAS 解包时逐文件打印
  `Ignoring unknown extended header keyword 'LIBARCHIVE.xattr...'`——正常提示，文件无损。
  脚本用 `TAR_MAC_OPT`（bsdtar 的 `--no-mac-metadata` 或 GNU tar 的 `--no-xattrs`）避免写入，
  远端再过滤同类提示；同步时显示文件数进度条，不再刷屏。
- 进度条总数与 `tar -T` 共用同一份 `find` 文件清单（`sync_file_list`），不再分别统计，
  避免显示的“文件数”和实际归档数量不一致；文件数会随仓库内容动态变化。
- `sync.sh new` 每次重建 `cono_api:latest`，旧镜像会变成 `<none>` 悬空镜像。**不要自动
  `docker image prune -f`**：旧版 Docker 的构建缓存本身就是悬空镜像，prune 会连带清掉缓存，
  下次构建要重新 apt/pip 安装（pandas/numpy 等），表现为「卡在 4/7 重建镜像」很久。
  磁盘紧张时再手动清，且要接受下次全量重建：
  `sudo <docker> image prune -f`。
- 4/7 直接流式输出 `docker build` 进度；不要再用 `-q` + 重定向到日志，否则长时间无输出
  看起来像卡死。
- 基础镜像源可用环境变量覆盖：`BASE_IMAGE=... ./scripts/sync.sh nas new`（透传为
  `--build-arg BASE_IMAGE`，`api/Dockerfile` 用 `ARG BASE_IMAGE` 接收）。默认
  `docker.1ms.run/library/python:3.12-slim`；该源拉不动时换成 NAS 能通的镜像站即可，
  不用改代码。
- pip 源可用 `PIP_INDEX_URL=... ./scripts/sync.sh nas new` 覆盖（透传为
  `--build-arg PIP_INDEX_URL`）。默认阿里云；下载慢时换清华/中科大/腾讯等镜像。
- API 镜像只在依赖变化时重建：`api/Dockerfile`/`api/.dockerignore`/`api/requirements.txt`/`BASE_IMAGE`
  的 hash 写进镜像 label `cono.deps`，一致就跳过 `docker build`。API 代码是 bind mount，
  改代码不需要重建镜像，这样普通部署不会再重装 pandas/numpy 或重拉基础镜像。
- **合同扫描件不入库**：`合同电子版/` 已从仓库删除（233 个文件、约 344MB），只保留在
  NAS 上（`/volume1/docker/cono_media/contract` 是应用读取的 media 副本，
  `/volume1/docker/cono_app/合同电子版` 是历史同步副本）。`deploy/sync.sh` 的
  `EXCLUDES` 与 `PRUNE_FIND` 已排除它：同步时不会上传，也不会被 prune 删掉。
  不要把它重新 `git add` 回来；`.gitignore` 已忽略 `合同电子版/`。

### 密码盐：校验用多候选，写入用共享盐
老密码哈希是 `md5(盐 + 明文)`。历史遗留导致同一个 `user` 表里的账号可能由不同盐值
生成：早期账号用 `settings.SECRET_KEY` 的默认值，后来部署脚本又注入
`nas-cono-deploy-key-2026`。**盐值不一致会表现为"用户名或密码错误"，页面上看不出原因。**

现在由 `cono/tools/password.py` 统一处理，不要在各处手写 `md5(...)` 比对：
- `verify_password(stored, 明文)`：按 `candidate_salts()` 逐个尝试，命中任一即通过；
  非 32 位十六进制时按明文兜底比对。登录、改密码校验旧密码都必须用它。
- `hash_password(明文)`：写入用 `shared_salt()`，即 `LEGACY_SECRET_KEY or SECRET_KEY`。
  不能用新 API 自己的 `SECRET_KEY`——那是新系统独有的值，老系统不认识，
  写进去的密码在老系统永远登不上。

`start.sh` 不再强推某个盐值（只在用户显式设置 `DJANGO_SECRET_KEY` 时才注入），
避免把一批历史账号锁死。`docker-compose.new.yml` / `sync.sh` 的 `LEGACY_SECRET_KEY`
仍需与老系统 `SECRET_KEY` 一致，那是写入时用的共享盐。

另外 `local_test_settings.py` 不设默认 SQLite 路径：空库没有 `user` 表，同样表现为密码错误。

### 登录失败先跑诊断
```bash
# 在仓库根目录，用你的真实账号
api/.venv/bin/python manage.py diagnose_login <用户名> <密码> --settings=local_test_settings
```
它会打印：连的是哪个库、`password` 字段存的是明文还是 md5、各候选盐算出的哈希。
结论含义：
- `库中哈希由「X」生成，已包含在候选盐列表中` → 能正常登录；若仍失败是残留进程或旧代码。
- `所有候选盐都对不上` → 哈希由未知盐生成，把该盐加入 `candidate_salts()` 或重设密码。
- `库里是明文密码` → 登录侧有明文兜底能登，但建议用修改密码功能重设为 md5。

## 媒体访问控制（2026-12）

- `/media/` 不再公开：Nginx 反代到 `/api/media/`，由 `api/core/views/media.py` 校验。
  浏览器用登录时下发的 HttpOnly `cono_media` cookie；JWT / API Key 也可直接访问。
- 移动端原生图片组件不会带 Authorization，`ProductImageSerializer`、用户头像接口和
  登录响应里的头像都返回带 `?sig=` 的签名 URL。签名只授予单个文件、默认 24 小时有效，
  不把 JWT 放进图片地址；`serve_media` 先验签再读盘。
- 退出登录必须调用 `/api/auth/logout/` 清 cookie；前端 `request.js` 的 `clearTokens()`
  已统一处理，新增退出入口不要只清 localStorage。
- 只信任 Nginx 覆盖写入的 `X-Real-IP`，不要从 `X-Forwarded-For` 取客户端 IP，
  否则 API 凭证 IP 白名单和限流可被伪造头绕过。

## 密码与敏感字段

- 登录成功会把旧盐 / 明文密码透明升级为 `hash_password()`（共享盐）；
  不能再按“密码哈希本身”匹配登录，避免拿到库中哈希即可登录。
- 改密码不强制其他设备下线（产品约定）；当前前端改密后保留会话。
- `AccountVault.password` 落库前用 `cono/tools/secret_box.py` 的 Fernet 加密（`enc:v1:` 前缀），
  读写走 `encrypt_secret` / `decrypt_secret`；密钥来自 `CONO_SECRET_KEY`，轮换前先解密回填。
- `ApiCredential.app_secret` 只存 Django 哈希（`app_secret_hash`），明文只在创建/重置响应返回一次；
  历史明文行由 `hash_api_secrets` 回填。

## 索引迁移（从库演练）

新增索引迁移 `cono/migrations/0086_collection_collection_ct_del_idx_and_more.py` 只做
`CREATE INDEX`，不改列、不删数据。上线前按下面顺序演练，不要直接在实际从库上执行 DDL：

```bash
# 1. 用从库/备份恢复出一个临时库（示例，按实际账号替换）
mysqldump -h 192.168.1.202 -P 3307 -u root -p --single-transaction cono \
  | mysql -h 192.168.1.202 -P 3307 -u root -p cono_index_dryrun

# 2. 对临时库生成并执行 SQL，确认没有锁表/重复索引报错
DJANGO_DB_HOST=192.168.1.202 DJANGO_DB_PORT=3307 DJANGO_DB_NAME=cono_index_dryrun \
  api/.venv/bin/python manage.py sqlmigrate cono 0086
DJANGO_DB_HOST=192.168.1.202 DJANGO_DB_PORT=3307 DJANGO_DB_NAME=cono_index_dryrun \
  api/.venv/bin/python manage.py migrate cono 0086

# 3. 在临时库上 EXPLAIN 常用查询，确认命中新索引后再上主库
```

主库执行仍走 `./scripts/sync.sh nas migrate`；迁移前先 `migrate --plan` 确认只包含
0086 索引迁移和 0087/0088 的 `account_vault.password` 扩容（改为 TEXT，容纳 Fernet 密文）。
索引覆盖合同列表（`is_delete,date`）、回款/发票按合同汇总（`contract,is_delete`）、
生产计划（`contract,is_delete`、`is_delete,delivery_date`）、报价单、任务单和操作日志。

## 本地验证环境

- 前端 dev server：`cd frontend && npm run dev`（5173）
- 后端：`api/` 下用 `.venv`，SQLite 测试库路径 `/workspace/project/my-ai-archive/local_cono_test/cono_local.sqlite3`
  （环境变量 `USE_SQLITE=1`、`CONO_LOCAL_DB_PATH=...`、`DJANGO_SETTINGS_MODULE=cono_api.settings`）
- 模型来自 `cono` 包（与老程序共用）。注意字段名：`Customer.company_name`（不是 `name`）、
  `Invoice.invoice_man` 必填、`Collection.collection_method` 是数字。
- 浏览器验证：`playwright-core` 装于 `/tmp`，浏览器 `/usr/bin/chromium`，JWT 从 `/tmp/token.json` 读取后写入 localStorage。

## 前端按需加载（`frontend/src/main.js`）

- Element Plus 组件和图标都**按需注册**，不再 `app.use(ElementPlus)`、也不再整包
  `import * as Icons`。入口包因此从 919 kB 降到约 541 kB（gzip 288→169 kB），
  未用组件与 235 个未用图标被 tree-shaking 剔除。CSS 仍整包引入
  （`element-plus/dist/index.css`，gzip 约 51 kB），按需 CSS 收益小、风险高，暂不做。
- 新增 `<el-xxx>` 时，必须把对应 `ElXxx` 补进 `main.js` 的导入和 `components` 数组；
  新增 `<Xxx />` 图标时，必须把 `Xxx` 补进图标导入和 `icons` 映射。
  漏加**不会构建报错**，但运行时该组件/图标不渲染（控制台提示 Failed to resolve component）。
- `v-loading` 由 `app.use(ElLoading)` 注册；用到其它 Element Plus 指令时同样要显式注册。
- 用 `npm run check:components`（`frontend/scripts/check-components.mjs`）核对：
  它按上面两条规则扫所有 `.vue` 的模板，列出漏注册的组件/图标并以退出码 1 结束；
  `npm run build` 前的 `prebuild` 会自动跑，漏注册直接构建失败。
- 2026-12 的「产品管理点查看图片、编辑页缩略图全空白」就是这个坑：`<el-image>` 一直没注册，
  接口和图片地址都正常（`/api/media/...` 直接访问 200），页面却什么都不显示，
  连带 `ArrowLeft`/`ArrowRight`/`Picture` 三个图标也是空占位。排查这类「数据对但不渲染」
  先看控制台有没有 `Failed to resolve component`，不要先去怀疑媒体路由或 base64 兜底。

## 样式约定与陷阱

- 主题色：`--el-color-primary: #0078e0`（`--navy-500`），成功绿 `#67c23a`。
- **`App.vue` 的 `<style>` 是全局的（非 scoped）**，其中 `.el-popper` 的卡片样式会命中所有浮层。
  深色 tooltip（`show-overflow-tooltip` 产生的 `.el-popper.is-dark`）默认是深底白字，
  被这条规则刷成白底后会变成「白底白字」的空白漂浮块。改浮层样式时务必用
  `.el-popper:not(.is-dark)` 排除深色浮层。
- 深色 tooltip 默认没有 `max-width`，超长文本会撑成横跨屏幕的宽条，需自行限制宽度并允许换行。
- `el-progress` 的 `status="success"` 会把百分比文字替换成对勾图标；需要「保留数字且变色」时
  改用 `color` prop，并单独覆盖 `.el-progress__text` 的颜色。
- 表格截断依赖列上的 `show-overflow-tooltip`；`op-cell`（操作列）的 cell 也会带 `el-tooltip` 类但不会弹窗。
- 验收脚本判定「换行/截断」时，`el-progress` 单元格会因行盒亚像素出现 `scrollHeight > clientHeight` 的误报，
  需结合文字实际渲染高度判断。
- **输入框右侧搜索按钮（`el-input` 的 `#append`）必须显式给文字颜色**。Element 把 append
  容器设成 `color: inherit`，而 `App.vue` 的 `.el-button--primary` 只覆盖了背景渐变没覆盖文字，
  结果深蓝底上继承到灰色 `#909399`，对比度仅 1.95:1（WCAG 最低要求 3:1），图标几乎看不见。
  append 容器还带 `0 20px` 内边距 + 按钮 `margin-left:-20px`，浅灰底会从按钮圆角处露出。
  相关规则集中在 `App.vue` 的「输入框右侧的搜索按钮」注释块里。
- 在 append 里写 `.el-button` 的通配规则时注意：它同时带 `!important` 且选择器比
  `.el-button--primary` 更具体，会盖掉主色按钮的渐变。必须再单独写一条 `.el-button--primary`
  把渐变和白色文字补回来，否则按钮变成白字透明底（比原问题更糟）。
- 无 `type` 的 `el-button` 只输出 `el-button` 类，**没有** `el-button--default`。想匹配「次要按钮」
  不能靠 `:not([class*="el-button--"])`——将来加个 `size="small"` 就失配。正确做法是先给
  `.el-button` 写次要样式，再用 `.el-button--primary` 覆盖。

## 角色与权限

- 角色来源是 `auth_role` 表（`AuthRole`），`User.role` 只是 key，**没有 choices 校验**。
  内置角色只有 `admin` / `upkeeper`（`BUILTIN_ROLE_KEYS`），其余角色可删。
- 新用户默认角色由 `default_role_key()` 决定，固定返回内置的 `upkeeper`（它会先调用
  `ensure_default_roles()` 保证角色存在）；注册、新建用户（新旧系统）都必须走它，不要硬编码角色名。
  不按「权限条数最少」动态挑选：条数会随管理员调整而变，且 finance 之类角色条数少却掌握金额数据。
- `admin` 权限/菜单由 `sync_admin_role()` 与 settings 对齐；权限管理页对 admin 只允许改中文名。
- 删除角色前必须先清空该角色下的用户（后端会拒绝），不会自动改用户角色。
- **权限解析 fail-closed**：`get_role_permissions()` / `get_effective_menus()` 先读 `auth_role`，
  查不到时**只有内置角色**（`BUILTIN_ROLE_KEYS`）回退到 `settings.CONO_PERMISSION` / `CONO_MENU`；
  非内置角色直接返回空集合。否则删掉的角色会因 settings 里还留着同名默认配置而继续生效，
  等于「删除角色」收不回权限。老系统 `cono/tools/auth_profile.py` 与新系统
  `api/core/permissions.py` 两处必须同步修改，否则两端行为不一致。
- 角色被删后仍可能有账号指向它（历史数据/导入）：权限管理页会把该角色作为禁用的占位项
  显示为「XX（角色已删除）」，避免下拉静默落到第一个角色上；管理员选个新角色保存即可恢复。
- **自助注册默认关闭**（`settings.CONO_ALLOW_REGISTER`，环境变量 `CONO_ALLOW_REGISTER=true` 可临时开放）。
  老系统 `/register/`、新系统 `/api/auth/register/` 都会拒绝，账号只能由管理员在用户管理里创建；
  匿名部门接口 `/api/auth/departments/` 已随注册页一起移除。原因：最低权限的 upkeeper 仍带
  `user_reset`，开放注册等于让局域网内任何人重置管理员密码。

## 产品单位

`Product.unit` 是产品级单位，电源类（感应加热电源、感应斩波电源）默认 `台`，其他默认 `Pic`。
留空时由 `Product.save()` 按分类补齐，迁移 `0085_product_unit` 已回填历史数据。合同、报价单、
发货单等业务表不重复存单位，展示和导出时读 `product.unit`（生产计划原有的 `Plan.unit` 除外，
它只用于生产环节；发货产品单位必须读 `product.unit`，否则非电源产品会显示成 `台`）。

## 首页性能

`/api/home/` 是单次聚合接口，查询次数要控制在 30 条以内（`test_home_query_count_is_bounded`）。
年度合同、电源装配按年汇总必须用 `TruncYear` 一次分组，不要逐年循环查询；指标的数量和金额用
同一次 `aggregate(Count, Sum)` 取回。新增首页最近列表时补齐 `select_related`，避免逐行触发关联查询。

## 数据导出

导出接口需要鉴权，前端下载必须带 token；后端各 `export` action 需调用 `filter_queryset`。

## 操作日志

`cono_userlog` 是新旧系统共用的表，但两端**各写各的**：
- 老系统：`cono/tools/middleware.py` 的 `AuthMiddleware`，在 `process_response`
  里只记真正改了数据的操作，操作人取 session 里的 `info.id`（8000 端口登录的账号）。
- 新系统：`api/core/middleware.py` 的 `OperationLogMiddleware` 只记
  POST/PUT/PATCH/DELETE 且状态码 <400 的请求，操作人取 JWT 认证出的 `request.user`。
  页面访问（打开列表/详情页）由前端路由 `afterEach` 上报
  `POST /api/log/page-view/`，记成「查看 XX（/path）」；该端点本身在
  `SKIP_PATHS` 里，避免再记一条 `POST /api/log/page-view/`。只按路径变化上报，
  同页筛选/翻页不记，`/login`、`/log` 也不记。
- API 日志是审计数据，只允许读取和 `POST /api/log/page-view/`；`POST /api/log/`、
  `PUT/PATCH/DELETE /api/log/{id}/` 一律返回 405，禁止手工新增、修改或删除日志。

新系统曾完全不写日志（表里 91 种 action 全是老系统路径，`/api/` 前缀 0 条），
结果是各管理员在 8001 上的操作一条都不留痕，日志页里只剩老系统那份，看起来像
「所有管理员都显示成 admin」。判断这类问题先看 `action` 前缀：
有 `/api/` 记录说明新系统在写，没有就是中间件没生效。

中间件必须排在 `MIDDLEWARE` 末尾：DRF 在视图里认证时才通过 `Request.user` 的
setter 写回底层 `HttpRequest`，早于视图执行读不到。取 user 时用
`request.__dict__['user']`，且**整段判断必须包在 try 里**：未认证的请求上
Django 的 `AuthenticationMiddleware` 把 user 放成 `SimpleLazyObject`，
`getattr` 乃至 `isinstance()` 都会触发它去查 `auth_user` 表——本项目账号在
`cono.User` 里，这次查询无用，数据库抖动时还会抛异常。而 `_record` 在视图
已成功返回之后才执行，异常一旦外泄就会把一次成功的业务操作变成 500。
（实测：已认证请求上 `__dict__['user']` 拿到的就是 `cono.User`，pk 正确。）

### 页面浏览也算一次操作（`POST /api/log/page-view/`）

写操作之外，「打开列表/详情页」也记一条，action 形如
`查看 合同详情（/contract/1）`。由前端路由 `afterEach` 上报，而不是在 API
侧逐 GET 记录——SPA 打开一页会打好几个接口，逐请求记会把表刷爆。

- 上报端点自己在 `SKIP_PATHS` 里，否则中间件会再记一条 `POST /api/log/page-view/`
- 只按**路径**变化上报：同页筛选、翻页（仅 query 变化）不记
- `/login`、`/log` 不记；导航被中止（`afterEach` 的 `failure` 非空）不记
- 该 action 用 `action_permission_codes = {'page_view': []}` 放开，普通用户也能上报

### 老系统只记写操作（`_WRITE_URL_NAMES`）

老系统原先在 `process_request` 里对**每个请求**写一条日志，包括公告铃铛每 60 秒
一次的 `/ajax/announcement/list/` 轮询（`layout.html` 里 `setInterval`）。一台机器
开着页面，24 小时就能刷 1440 条，日志页首屏全被它占满，看起来像「一直显示同一个人」。

现在改为在 `process_response` 里按 `url_name` 白名单（`_WRITE_URL_NAMES`）记录，
有两个不能想当然的地方：

1. **不能按 HTTP 方法判断**。老系统大量删除走 `GET + ?nid=`（`contract_delete`、
   `user_delete`、`plan_delete` 等），只记 POST 会把删除记录全丢掉。
2. **`*_add` / `*_edit` 的 GET 不写库**，只是渲染空表单。这些在
   `_FORM_RENDER_ONLY_GET` 里排除，否则每次打开新增页都会记一条「新增」。
3. **列表页也可能收 POST**。有的页面把新增做成内联 AJAX 提交到自己的列表地址
   （`department_list` 就是：`department_list.html` 里的新增表单 POST 到
   `/department/list/`），只登记 `*_add` 会让这条最常见的建部门路径一条日志都没有。
   处理这类路由时，白名单和 `_FORM_RENDER_ONLY_GET` 要**同时**加上它：
   只加前者，打开列表页也会记一条；只加后者，操作永远不记。

改路由时同步维护这两个集合，否则新功能不会进日志。校验办法：
把 `get_resolver().url_patterns` 里的 `url_name` 与 `_WRITE_URL_NAMES` 求差集，
并确认「视图里出现 `request.method == 'POST'` 且写库」的路由都在白名单内。
`cono/tests.py` 的 `WriteWhitelistConsistencyTests` 会在两个集合不自洽时失败。

已知取舍：表单校验失败会重新渲染（200），与成功的 POST 无法只靠状态码区分，
也会留一条记录。用户确实点了提交，保留比丢掉更合理。

## 老系统本地调试

- `api/.venv` 没装 `whitenoise`/`mysqlclient`，直接用 `cono_new.settings` 会 `ModuleNotFoundError`。
  用仓库根目录的 `local_test_settings.py`：它去掉 whitenoise，并在未设置
  `CONO_LOCAL_DB_PATH` 时退回 SQLite。启动加 `--settings=local_test_settings`。
- `DEBUG=False` 时 Django 用 `cached.Loader`，改模板后**必须重启进程**才生效，
  `--noreload` 下尤其容易误判「代码没改对」。
- 登录有图形验证码，浏览器测试可直接造 session 绕过：
  `SessionStore()` 写 `session['info']={'id','username','role'}` 后 `create()`，把 key 作为 `sessionid` cookie。
- 老系统部署走 `./deploy/sync.sh old`（tar 上传；数据库地址变化时用 compose 重建 `cono_web`）；
  新系统部署走 `./deploy/sync.sh new`。

## 双数据库与故障切换（2026-12）

- 主库：`192.168.1.201:3306`，MySQL 8.0.38 Windows，`lower_case_table_names=1`、`gtid_mode=OFF`。
- 从库：NAS `192.168.1.202:3307`，容器 `cono_db_replica`，配置在
  `deploy/docker-compose.db-replica.yml`，数据目录 `/volume1/docker/cono_mysql`。
- 连接参数统一在 `deploy/db.env`；`deploy/sync.sh` 和 `deploy/db-failover.sh` 都读取它。
  命令行可用 `DB_HOST` / `DB_PORT` 临时覆盖。
- NAS 从库必须用 `--lower-case-table-names=1` 初始化；复制使用 binlog 文件 + 位置，
  不使用 GTID。库很小（约 20MB），全量同步用 `mysqldump --single-transaction`。
- 日常检查：`DB_ROOT_PASSWORD='...' ./deploy/sync.sh db-status`。
- 201 故障：`DB_ROOT_PASSWORD='...' ./deploy/sync.sh db-promote`，会提升 NAS、
  改写 `db.env`、重建 MySQL 容器和两个应用/备份容器。
- `DB_ROOT_PASSWORD` 只临时通过环境变量传入，不写入仓库。
- `deploy/sync.sh old/new` 发现 `cono_web`、`cono_api`、`cono_backup` 的数据库地址与
  `db.env` 不一致时会重建容器；仅 `docker restart` 不会更新环境变量。

## 项目跟踪表（项目资料）

- 共享目录 `/volume1/CompanyFiles/项目跟踪表` 由另一套 Synology Drive 程序共用，**只读写、不改结构**。
- 目录约定：`<年度>年度/<序号:03d>----<合同号>----<客户名称>/`，下含 4 个固定子目录：
  `电气图纸及装箱打印资料`、`机构图纸`、`生产任务单技术说明`、`装箱资料`。
  合同号取 `Contract.contract_number`，序号取 `Contract.order_number`，年度取 `Contract.date.year`。
- 生产计划新增（`PlanViewSet.perform_create`）时，`transaction.on_commit` 调
  `ensure_contract_folder` 建主目录 + 4 个固定子目录；无合同的 `reserve_batch` 计划暂不建。
- 合同下拉 `/api/project-folder/contracts/` 只返回有未删除生产计划（`plans__is_delete=False`）的合同，
  按 `order_number` 倒序。
- 目录树一次性加载当前合同全部层级（`/project-folder/tree/`，`folder_tree` 返回整棵树，
  `file_count` 统计整个子树）；默认折叠，点击有子目录的节点展开并同步右侧内容。
- 右侧内容：当前目录的子文件夹和文件以图标网格列出（类似 File Station），
  文件夹在前、文件在后；点击文件夹进入，单击文件选中、双击下载，右键菜单操作。
  顶部有“上一层”按钮和压缩面包屑（单行显示，保留路径开头和结尾），上传通过右键菜单。
- 共享目录是唯一事实来源，数据库只做索引：
  - `ProjectFolder`：目录索引，`is_system=True` 的主目录/4 个固定目录禁止改名/删除。
  - `ProjectDocument`：文件索引，`source` 区分 `web`/`scan`，外部删除标 `missing`。
  - 两张索引表删除时物理删行，不再写 `is_delete=True`；历史软删除行用
    `python api/manage.py purge_project_file_index --apply` 清理（默认 dry-run）。
- 扫描：`scan_project_files`；页面“检测”扫描当前合同整个目录（递归所有子目录），
  不按文件夹逐个检测。按 `size` + `mtime` 增量，变化才重算 sha256；合同号匹配不到进“未匹配”。
- 自动扫描：`python api/manage.py scan_project_files --if-due --verbose` 每天在空闲窗口
  （默认 02:00-06:00）全量扫描一次，成功后写 `project_scan_state.json`；`--force` 可立即执行。
  部署后由 `cono_project_scan` 容器每 10 分钟检查一次，`CONO_PROJECT_SCAN_HOUR` /
  `CONO_PROJECT_SCAN_WINDOW_HOURS` 可调整窗口，避免每天手动点“检测”才能更新项目进度。
- 上传：`POST /api/project-document/upload/`，同名默认加 `_YYYYmmdd_HHMMSS`，`overwrite=1` 才覆盖。
- 下载：`GET /api/project-document/<id>/download/`，必须登录 + `project_file_download` 权限，
  用 `FileResponse` 处理中文文件名。
- 权限码：`project_file_list` / `project_file_upload` / `project_file_edit` /
  `project_file_delete` / `project_file_download`；`cono_new/settings.py` 的 admin/upkeeper
  和 `cono/tools/auth_profile.py` 的标签、菜单权限要同步。
- 部署：`deploy/sync.sh` 和 `docker-compose.new.yml` 用 NFS 卷 `cono_project_tracking`
  挂到 `/app/media/project_tracking`（不是 bind mount：Docker bind mount 写入不触发
  Synology Drive 的 Advanced Inotify，网站上传/改名/删除不会同步到 Drive 客户端；
  NFS 写入可正常同步）。DSM 需启用 NFS 并给 `CompanyFiles` 共享文件夹授权
  `127.0.0.1` 读写；`CONO_PROJECT_TRACKING_MODE=bind` 可回退（不同步）。
  `CONO_PROJECT_FILES_ROOT=/app/media/project_tracking`。
- 定时扫描容器：`deploy/sync.sh new` 自动创建/更新 `cono_project_scan`，与 API 共用
  `cono_api:latest` 和项目跟踪 NFS 卷；状态文件放在 `/app/backups/project_scan_state.json`。
- 备份：`/volume1/CompanyFiles/项目跟踪表` 不在 `cono_media` 卷里，要单独纳入备份。
- 缓存清理：`deploy/clean_tilde_cache.sh [--yes] [目录]` 删除项目跟踪表下 `~` 开头的
  普通文件（Office 临时文件），默认只预演。
- 临时文件清理（同时清索引）：`python manage.py clean_project_temp_files` 默认只列出
  `~~` / `~$` 文件，`--apply` 才删除文件并清理 `project_document` 对应记录。扫描也会跳过
  这两类文件，避免清理后又被重新索引。
- 权限：API 以 root 写 NFS，新建文件/目录统一走 `apply_shared_permissions()`，
  文件 0664、目录 0775，属主对齐共享根目录；否则 Synology Drive 账户会报
  “没有写入权限”，生成的 PDF 也会因 0600 无法打开。
- 修复存量权限：`python manage.py fix_project_file_permissions [--dry-run]`。
- 存量合同补建：`python manage.py ensure_contract_folders [--dry-run]`。
- 旧 `ContractFile` 迁移：`python manage.py migrate_contract_files [--dry-run]`
  （5 类文件对应 4 个固定目录 + `其他资料`）。
- 前端页面：`frontend/src/views/system/ProjectFileManager.vue`，路由 `/contract-file`
  （菜单“项目资料”）；新增了 `ElTree` / `ElBreadcrumb` / `ElBreadcrumbItem` 注册。
- 右键操作：目录节点右键可新建子文件夹/上传到此目录/重命名/删除/刷新；文件图标右键可下载/重命名/删除；
  空白处右键可刷新/上传到当前目录/新建文件夹。复用现有权限码和接口，无新增后端接口。
- iOS `ProjectFilesView.swift`：合同下拉 + 面包屑 + 当前目录列表，支持上传、新建文件夹、下载分享、
  删除；菜单入口仍是“我的 → 项目资料”，模块 key 保持 `contractFile`，权限改为
  `project_file_list`，`AdminModule.contractFile.endpoint` 设为 `nil` 走自定义屏。
- Android `ui/ProjectFilesScreen.kt`：同一套合同目录交互；`ModuleCatalog` 的 `contractFile`
  模块 `endpoint = null`、`customScreen = "projectFiles"`，由 `ModuleScreens` 路由到自定义屏。
- 两端下载均走 `project-document/<id>/download/`；Android 用 `FileProvider`（`file_paths.xml`
  的 `cache-path downloads`）打开缓存文件，iOS 用 `ShareSheet` 分享临时文件。

## 项目进度表

- 页面 `/project-progress`（菜单“项目进度”，归在“生产交付”下），接口 `GET /api/project-progress/`，
  权限复用 `plan_list`；按合同/备用编号聚合项目，再展开到产品计划，返回阶段、完成度、缺资料和逾期信息。
- 6 个主阶段：生产计划 → 项目筹备 → 采购确认 → 生产中 → 包装入库 → 客户发货。
  项目筹备中的生产BOM、电气图纸、机械图纸是项目级共享节点，只出现一次；多个产品不会重复显示。
- BOM 暂不建台账，自动通过；采购确认随主生产任务自动通过；产品铭牌记录生成即视为“包装入库完成”。
- 生产阶段按产品派生产任务；有附件线缆时增加“派附件生产任务单”，无附件线缆自动标记“不适用”。
  派任务后项目状态保持“生产中”，直到产品铭牌记录生成、包装入库完成才进入下一阶段。
- `missing_items` 只返回当前阶段缺少的事项，后续阶段事项不提前显示；例如“生产中”只显示
  派生产/附件任务单，“入库待发”才显示装箱清单和客户发货。
- “包装入库”和“待发货”在看板上合并为“入库待发”：铭牌记录生成即进入该阶段，
  装箱清单和客户发货作为该阶段缺失项。装箱清单按项目资料文件名前缀
  `电源装箱清单-`、`附件装箱清单-` 识别，仅附件线缆需要附件清单。
  状态流转为：派任务后“生产中” → 铭牌生成后“入库待发” → 登记发货后“已完成”。
- 登记发货信息即视为项目已完成，完成度按 100% 返回；缺失的装箱清单只作为资料提示，不再阻止完成状态。
- 默认只返回未发完项目：`has_delivery=False`；`include_delivered=1` 或 `status=completed` 可查看已发完项目。
- 项目按最新生产计划倒序排列，看板每列、时间轴和列表都保持最新项目在前。
- 接口支持 `all=1`（看板/时间轴一次取全量）、`status`、`overdue=1`、`missing=1`、日期和关键词筛选；
  `summary` 返回各状态数量、逾期数、缺图纸数和缺资料数。
- 性能：默认按 `ProjectDocument` 文件索引判断图纸/装箱状态，不逐项目扫共享盘；任务、发货、铭牌、
  附件线缆均批量查询，避免 N+1。索引只加载相关路径/文件名，且用 `.only()` 限制字段。
  外部新增文件若尚未进入索引，页面可能显示缺资料；先在项目资料页“检测”或上传文件更新索引。
  需要严格确认文件实际存在时可传 `?verify=1`，但会逐合同检查共享目录，速度较慢。
- 进度状态不落库，每次按计划、文件索引、任务单、铭牌和发货记录实时推导。
- 默认只统计 `effective_date` 落在当前年度的生产计划；接口支持 `?year=YYYY` 覆盖年份。
- 前端页面 `frontend/src/views/system/ProjectProgressList.vue`，默认看板，可切时间轴/列表；
  时间轴 6 个主节点，二级分支挂在主节点上，有 2 个二级节点时一上一下排列。
  组件在 `frontend/src/views/system/project-progress/`。点击卡片或节点打开详情抽屉，可跳转
  `/contract-file?contract=<id>` 查看项目资料。

## 发货资料与项目铭牌

- 「发货资料」是「生产交付」下的二级菜单，对应 `/shipping-docs`（发货资料/项目铭牌列表）；
  「产品铭牌」在「基础资料」下，对应 `/product-label`（产品铭牌库）。`MenuColumn` 默认
  分别挂到 `group:production` 和 `group:master`；迁移 `0007_move_shipping_menu` 会把
  已有栏目从旧的 `group:shipping` 分组改挂过去并删除旧分组。
- 项目铭牌表 `project_nameplate`（`api/core/models.py` 的 `ProjectNameplate`）按
  `plan` 一对一使用（同一计划只允许一个未删除记录）。`content`、`order_number`、
  `power`、`frequency`、`factory_date` 是本表字段；电源功率/频率默认从
  `ProductLabel` 复制，可在项目里覆盖，迁移 `0008_project_nameplate_power_frequency`
  会回填历史记录。其它铭牌参数不落库，接口 `GET /api/product-label/lookup/`
  按产品实时从 `ProductLabel` 读取，前端只展示。
- 新增/编辑页 `/shipping-docs/new`、`/shipping-docs/edit/:id`：先选项目，项目下拉由
  `GET /api/project-nameplate/options/` 按合同分组，返回该项目下的产品列表和是否已有铭牌；
  一个项目两个产品时分 tab，一个产品直接显示表单。同一项目重复排同一型号只保留
  一个 tab，并优先指向已录铭牌的那条计划，避免编辑页找不到记录。产品没有铭牌库记录时
  显示「请到铭牌管理中添加产品铭牌信息」并禁用保存。
- 订单号优先从 `<合同目录>/电气图纸及装箱打印资料` 的一级子文件夹名中提取第一个
  10 位连续数字（如 `订单 2026123456`），找不到时回退合同顺序号。
  `/project-nameplate/options/` 只返回合同顺序号兜底，**不要在下拉接口里扫描共享目录**：
  项目多时逐个 `contract_base()` 会拖到前端 30 秒超时，表现为「项目下拉为空」。选中项目后
  前端再请求 `GET /api/project-nameplate/order-number/?plan=<id>` 获取真实订单号；
  创建接口也走 `api/core/project_files.py` 的 `project_order_number()`，不要在前端另写解析。
- 保存时提交 `plan/content/order_number/power/frequency/factory_date`，后端
  `validate_plan` 会检查产品铭牌库是否存在，避免绕过前端写入无铭牌参数的项目铭牌；
  `power/frequency` 为空时后端回填铭牌库默认值。
- 前端 `content` 显示为「备注（选填）」，允许留空；后端字段本来就是
  `blank=True, default=''`，PDF 的 `H7` 留空即可。
- 编辑页采用左表单、右「单据生成」两栏：电源功率/频率是可编辑输入，供电条件/冷却水
  只读；右侧可直接生成附件/电源装箱清单和重新生成铭牌 PDF。列表操作列也保留
  「编辑铭牌 / 生成单据 / 更多（重新生成、删除）」，单据生成逻辑抽到
  `frontend/src/views/system/shipping/nameplateDocs.js`，避免两处重复。
- 产品铭牌库页 `LabelList.vue` 增加了「新增项目铭牌」入口，跳转
  `/shipping-docs/new`；权限码为 `projectnameplate_list/add/edit/delete`，
  已加入 `cono/tools/auth_profile.py` 与 `cono_new/settings.py` 的 admin/upkeeper 权限。
- 业务模板统一放在 `api/templates/`，按栏目建子目录，通过
  `api/core/template_files.py` 的 `template_path('栏目', '文件名')` 读取；
  不要把模板散落到视图或 core 包内。新增栏目时直接加子目录。
- 保存项目铭牌后自动生成 PDF：模板在 `api/templates/nameplate/产品铭牌.xlsx`，
  由 `api/core/nameplate_pdf.py` 用 openpyxl 填 `A5/E5/D7-D9/D10-D19/H7`，再用
  LibreOffice `soffice` 转 PDF；同一合同多个产品会合并成一个多页
  `<合同目录>/装箱资料/铭牌-<合同号>.pdf`。生成失败只返回 `pdf.error`，记录仍保存；
  编辑页「重新生成 PDF」调用 `POST /api/project-nameplate/<id>/generate-pdf/`。
  API 镜像安装 `libreoffice-calc`、`libreoffice-writer`，并加载仓库上传的
  `fonts/SIMSUN.TTC`（容器内路径 `/app/fonts`）；所有模板 PDF 统一使用 SimSun。
- 铭牌电源频率以型号中的 `PD/SD/MD` 两位数字为准（`PD20`=20kHz、`PD50`=50kHz）；
  `cono/tools/product_label.py` 负责识别，迁移 `0074` 会修正历史铭牌库。
- 发货资料「项目铭牌」列表每行有「生成单据」下拉，可生成附件装箱清单和电源装箱清单；
  不新增数据库表，只按 Excel 模板转 PDF。模板在
  `api/templates/packing/附件装箱清单.xlsx`、`api/templates/packing/电源装箱清单.xlsx`，
  由 `api/core/packing_pdf.py` 填充。附件/电源装箱清单保存到
  `<合同目录>/装箱资料/`，电源装箱清单按合同列出所有产品；附件装箱清单的线缆规格型号
  按「规格（单根长度米）」输出，例如 `RYJVS-33*2*1.5（5米）`。合同没有线缆时不生成
  附件装箱清单，返回「请补充附件信息后再重试」。接口为
  `POST /api/project-nameplate/<id>/generate-accessory-packing/` 和
  `POST /api/project-nameplate/<id>/generate-power-packing/`。
  附件生产任务单不再从发货资料生成，统一放到派任务单列表「生成文件」下拉。
- 派任务单列表「生成文件」下拉可生成两种 PDF：
  - 「生产任务单技术说明」：模板在 `api/templates/task/生产任务单技术说明.xlsx`，
    由 `api/core/task_instruction_pdf.py` 填充合同/产品信息、电源配置、柜体参数和
    计划备注，保存到 `<合同目录>/生产任务单技术说明/生产任务单技术说明-<合同号>.pdf`。
    同一合同多个产品时文件名追加产品型号，避免互相覆盖。新增/编辑任务单保存后自动生成；
    列表调用 `POST /api/task/<id>/generate-instruction/` 重新生成。
    备用编号未关联合同时不生成。删除任务单时，如果该计划已无其他未删除任务，
    会同时删除已生成的技术说明 PDF 并标记项目资料索引删除。
  - 「附件生产任务单」：模板在 `api/templates/task/附件生产任务单.xlsx`，由
    `api/core/packing_pdf.py` 的 `generate_accessory_task_pdf` 填充，保存到
    `<合同目录>/生产任务单技术说明/附件生产任务单-<合同号>.pdf`。
    日期取当天，交期取当天 +2 天；合同没有线缆时返回「请补充附件信息后再重试」。
    接口为 `POST /api/task/<id>/generate-accessory-task/`，按任务单关联的生产计划取合同。
  Excel 转 PDF 的公共逻辑在 `api/core/excel_pdf.py`，铭牌、装箱清单与任务单共用。
- 派任务单列表按生产计划分组：组头显示客户和生产状态，摘要显示计划数量、已派数量、
  剩余可派、生效/交货日期；组内展示项目参数、电源配置和计划备注。产品名称/型号优先
  取当前生产计划，任务单上的旧快照只作兜底，避免计划改产品后列表仍显示旧值。

## 公告附件

- 附件表 `announcement_attachment`，下载地址用 `token`（uuid4）而非公告 id——公告未保存时
  就要能上传并插入链接。`AnnouncementAttachment.download_path` 只给 `attachment/<token>/download/`，
  前缀由两端各自拼：新版 `/api/announcement/...`（8001），老版 `/announcement/...`（8000）。
- **绑定规则**：保存公告时按两个来源回填 `announcement`——正文里的 `/attachment/<token>/download/`
  链接，以及前端/表单显式提交的 `attachment_tokens`。只绑定 `announcement IS NULL` 或本条公告
  自己的附件，防止把别人公告的附件抢过来。前端必须传 `attachment_tokens`，否则用户「上传了但没
  插链接」时文件会变成孤儿草稿。
- **下载免登录**：正文里是普通 `<a>`，浏览器不会带 Authorization/session。新版 `download_attachment`
  用 `permission_classes=[]`；老版在 `AuthMiddleware._is_attachment_download` 里放行。token 不可猜，
  等价于能力链接。公告下架/软删后两端都返回 404。
- 老版正文若引用了新版 `/api/announcement/...` 地址，`layout.html` 的 `linkify` 会改写成
  `/announcement/...`，否则 8000 上点开 404。
- 单个附件上限 **100MB**，改上限时这几处必须同步：新版 `api/core/views/announcement.py` 的
  `MAX_ATTACHMENT_SIZE`、老版 `cono/views/announcement.py`、新版 `AnnouncementList.vue` 与老版
  `announcement_form.html` 的提示和前端校验。nginx `client_max_body_size` 要留出 multipart 余量
  （当前 110m）。新版上传请求单独放宽到 600 秒，gunicorn 也用 `--timeout 600`，不要沿用
  30 秒/120 秒。大文件报错先看状态码：413 是 nginx 拦的，JSON 里写「不能超过 50MB」说明
  API 容器还是旧代码，两者都需要重新部署才会生效。
- `sync.sh new` 部署后会从 `nginx -T` 读出生效的 `client_max_body_size`；不是 110m 时会重启
  `cono_web_new`（单文件 bind mount 被替换后 reload 仍读旧 inode），最后打印实际值。云端不跑
  `sync.sh`，要手动改 nginx 后 `nginx -t && nginx -s reload`。
- 草稿附件（`announcement IS NULL`）超过 24 小时由 `manage.py cleanup_announcement_attachments`
  清理，支持 `--dry-run`、`--hours`。
- 新版前端：`AnnouncementContent.vue`（正文链接识别）与 `AnnouncementAttachmentList.vue`（附件区，
  按扩展名配色）挂在 `AnnouncementBell.vue` 详情弹窗里；`AnnouncementList.vue` 管理页负责上传、
  插入链接、草稿/已发布附件列表。

## 产品图片（2026-12）

- 模型 `cono.ProductImage`（表 `product_image`，迁移 `0061_productimage.py`）：`product` 外键
  （`related_name='images'`，级联删除）、`image`（ImageField，落盘
  `media/product_images/<产品ID>/<uuid>.<ext>`）、`sort`、`create_time`。
- 接口：`GET /api/product/<id>/` 的 `ProductSerializer.images` 返回
  `[{id, url, sort, create_time}]`，`url` 是带 `?sig=` 的 `/api/media/product_images/...`，
  由 `api/core/views/media.py` 的 `serve_media` 提供（路由 `/api/media/<path>`，需登录或有效签名），
  不依赖 Nginx `/media/`；列表已 `prefetch_related('images')`，避免 N+1。
  `serve_media` 读取时会把 HEIC/TIFF/BMP/ICO/AVIF 转成 JPEG/PNG（透明转 PNG），
  历史 HEIC 图片无需重新上传即可显示。
- 上传：`POST /api/product/<id>/images/`（multipart 字段 `file`，需要 `product_edit`），支持
  JPG/PNG/WEBP/GIF/BMP/TIFF/HEIC/AVIF（含 iPhone 的 HEIC），≤20MB；上传后用 Pillow 统一
  转成 JPEG/PNG（带透明通道转 PNG，最长边压到 2400），保证浏览器和手机缩略图能直接显示；
  `sort` 取当前最大值 +1。依赖 `Pillow 13 + pillow-heif + pillow-avif-plugin`。删除：
  `DELETE /api/product/<id>/images/<image_id>/`（需要 `product_edit`），同时删除磁盘文件。
- Web：产品管理编辑页 `ProductForm.vue` 和列表弹窗 `ProductList.vue` 直接用
  `utils/media.js` 的 `mediaUrl()` 显示 `/api/media/...`；列表图片列只显示「查看」链接。
- iOS / Android：直接使用接口返回的带签名 `/api/media/...` 地址，iOS `absoluteURL`、Android
  `serverUrl + url` 拼出完整地址；原生图片组件不会带 Authorization，签名 URL 解决鉴权。
- iOS：产品编辑页和详情页都嵌入 `ProductImagesEditor`（详情页 `canEdit: module.canEdit`，
  上传按钮在「删除这条记录」上方）；点击缩略图全屏预览，`TabView` 左右滑动多张。
  上传用 `Task.detached { @MainActor in ... }`，避免关闭相册/相机 sheet 时任务被取消；
  `APIError.cancelled` 单独映射，不再把取消显示成「网络连接失败」。
- Android：产品编辑页 `ModuleFormScreen` 的「产品图片」区，拍照走
  `MediaStore.ACTION_IMAGE_CAPTURE` + `FileProvider`（`res/xml/file_paths.xml`），相册走
  `GetContent`；`ApiClient.uploadProductImage` / `deleteProductImage`。
- 验证：`PYTHONPATH=. USE_SQLITE=1 CONO_LOCAL_DB_PATH=/tmp/cono_api_test.sqlite3 api/.venv/bin/python api/manage.py test api.core`
  或用 Django shell 走 `APIClient` 上传/删除；媒体地址由 `api/core/views/media.py` 提供。

## 删除：软删还是硬删

模型分两类，删除方式不同：

- **继承 `ModelBase`** 的（Contract、Customer、Plan、Service、Invoice…）有
  `is_delete` 字段，删除是软删：`update(is_delete=True)`，查询要带 `is_delete=False`。
- **直接继承 `models.Model`** 的（Department、User、Warehouse、ProductCategory、
  Product）**没有** `is_delete` 列，删除是物理删除。

后 5 个模型历史上照抄了软删写法 `update(is_delete=True)`，字段不存在，请求必然
500，删除功能一直是坏的（`0011`/`0012` 那次迁移往返只给 11 个模型补了字段，
这 5 个从来没补过）。现在它们统一走 `cono/tools/hard_delete.py` 的
`delete_or_error()`：

```python
def warehouse_delete(request):
    nid = request.GET.get('nid')
    return delete_or_error(models.Warehouse, nid, '仓库')
```

`delete_or_error` 做三件事：物理删除、把 `ProtectedError` 转成
`{'status': False, 'error': '该仓库已被产品引用，无法删除。'}`、nid 缺失或记录
不存在时给可读原因。**不要**给它加 `is_delete` 分支。

这 5 个模型全部被 PROTECT 外键引用（仓库→产品、部门→员工、分类→产品、产品→计划），
所以大多数时候删不掉，这是预期行为，提示由 `_MODEL_LABELS` 翻成中文。

老系统删除一律走 `GET + ?nid=`，前端 `delete.html` 的 `confirmDelete` 读
`data.status`，失败时 `alert(data.error)`。新加删除接口请沿用这个返回约定。

## 只有一套账号：`User`

鉴权全链路只认 `cono.User`——登录（`account.login`）、中间件、权限表、
新 API 的 `request.user` 都是它。角色区分靠 `User.role`（`admin`/`saler`/…），
不是靠单独的表。

历史上还有过一张 `Admin` 表（老教程遗留的第二套账号体系），它**从未接入登录**：
`admin` 视图模块的路由一直没在 `urls.py` 注册，前端也没有任何入口，表里长期 0 条
记录。即使补上路由，从那张表建的账号也登不进来，只会让人误以为「创建了管理员却
无法登录」。已连同 `cono/views/admin.py`、`admin_list.html`、`admin_*` 权限码一起
删除（`0058_delete_admin`）。**不要再引入任何独立的账号表**，需要新角色就加
`User.ROLE_CHOICES` 与 `CONO_PERMISSION`。

`0058` 除删表外还做了一次数据清理：`sync_admin_role()` 与 settings 对齐时只做并集，
不会减去已失效权限码，库里 `AuthRole.permissions` 残留的 `admin_*` 必须显式删掉。
以后下线任何权限码，都要照这样补一条 `RunPython` 去清理存量数据。

## 网站标题

- 存在 `system_setting.site_title`（单行配置，pk=1），管理员在「系统设置」页修改，留空表示用默认
  「科诺智能管理平台」。`max_length=60`，serializer 里 strip 后校验，纯空格归一化成空串。
- 前端统一走 `stores/systemSetting.js` 的 `applySiteTitle()` 写 `document.title`，不要在页面里
  各自拼标题。`DEFAULT_SITE_TITLE` 与 `index.html` 的 `<title>` 必须一致，否则首屏会闪一下旧标题。
- **登录页读标题要绕开认证**：登录页没有 token，`/system-setting/` 必然 401。为此后端加了公开端点
  `GET /api/site-title/`（`SiteTitleView`，`authentication_classes=[]`），只返回标题和维护状态。
  路由守卫里 `to.path === '/login'` 或 `/maintenance` 时跳过 `settingStore.load()`，否则会白打 401 / 503。
- 老系统（8000）标题仍硬编码在 `cono/templates/layout.html` 等模板里，改这个字段不会影响老系统。

## 维护模式

- `system_setting.maintenance_mode`（迁移 `0077`）由「系统设置 → 基本设置」开关控制。
- 超级管理员固定按 `user.role == 'admin'` 判断；API Key 按其 `api_role` 判断。开启后
  `CoreUserJWTAuthentication` / `ApiKeyAuthentication` 对其它角色抛 503，响应带
  `maintenance: true`，前端拦截器统一 `location.replace('/maintenance')`。
- 登录接口仍允许非管理员登录，登录响应带 `maintenance_mode`；前端登录成功后直接把非管理员
  送到维护页。这样超级管理员仍能登录并关闭维护模式，不会出现“开了维护后没人能关闭”。
- `/maintenance` 是公开路由，不加载 `/system-setting/`；页面文案：系统更新维护中，
  开发者将在完成更新后尽快恢复服务。

## 网站栏目管理

- 页面 `/menu-columns`（系统设置 → 栏目管理），接口 `GET/PATCH /api/menu-columns/`、
  `POST /api/menu-columns/reorder/`；读接口对所有登录用户开放，改名/排序/显示开关需要
  `systemsetting_edit`。
- 数据表 `menu_column`（`api/core/models.py` 的 `MenuColumn`，迁移 `0005_menu_column`）：
  `path` 是稳定锚点，`parent_path` 表示分组，`title` 是显示名，`sort` 只在同级内比较，
  `is_visible=False` 时侧边栏隐藏。路径不可改、栏目不可新增/删除，避免出现没有路由的入口。
- 默认栏目在 `api/core/menu_defaults.py`，首次 GET 时补齐；只补缺失行，不覆盖管理员已改的值。
  新增侧边栏入口时必须同时更新：`frontend/src/config/menu.js` 的 `SIDEBAR_ITEMS` / `MENU_PERM`、
  `frontend/src/router/index.js` 的 `ROUTE_PERM`、`api/core/menu_defaults.py`、
  `cono_new/settings.py` 的 `CONO_MENU['admin']`、`cono/tools/auth_profile.py` 的
  `MENU_PERMISSIONS` / `MENU_GROUPS`。
- 前端 `stores/menuColumns.js` 拉取配置，`applyMenuColumns()` 按 `path` 合并到静态菜单；
  静态菜单仍是路由、图标和权限码的唯一来源，配置只覆盖名称/顺序/可见性。
- 权限校验使用 `menuTitle`（后端 `CONO_MENU` 的原始标题），不是显示名；因此管理员改名不会
  影响角色菜单授权。`/system-setting` 的显示名是「基本设置」，`menuTitle` 仍是「系统设置」。
- 新版权限管理页的栏目分组由 `api/core/permissions.py:grouped_menu_columns()` 读取
  `menu_column` 当前配置生成：`title` 是保存用的 canonical title，`display_title` 是栏目
  当前显示名，分组名称/顺序/隐藏状态也跟随「栏目管理」。角色/用户保存时仍提交 `title`，
  不要改成 `display_title`，否则栏目改名后授权会丢。
- 老系统（8000）没有该页面，`cono/templatetags/menu.py` 的 `LEGACY_HIDDEN_MENUS` 已把
  「栏目管理」隐藏，避免老侧边栏出现 404 链接。
- 老系统也没有「产品报价单」「API管理」页面，`menu_entry_url()` 会把这两个入口指向
  `NEW_APP_URL`（新版前端），新窗口打开；只有角色已有对应权限时才会补进老菜单。

## API 管理

- 页面 `/api-management`（系统设置 → API管理），接口 `/api/api-credential/`；
  数据表 `api_credential`（`api/core/models.py` 的 `ApiCredential`，迁移 `0011_apicredential` +
  `0012_apicredential_role` + `0013_apicredential_allowed_ips_and_more`）。
- 管理外部系统调用接口使用的 API Key / Secret。Key、Secret 由后端生成，Secret 只在创建、
  查看、重置时单独返回；列表只返回 `secret_masked`，不会把完整 Secret 放进分页数据。
- 权限码：`api_management_list/add/edit/delete/secret`。`secret` 同时控制查看和重置 Secret，
  编辑页不能修改已生成的 Key/Secret；删除为软删除。
- 外部系统调用使用请求头 `X-API-Key` + `X-API-Secret`；认证类
  `api/core/authentication.py:ApiKeyAuthentication` 会校验启用状态、过期时间和 Secret，
  并刷新 `last_used_at`（每分钟最多写一次）。
- 凭证按自己的 `role` 授权，**不继承创建人的角色或个人权限**；创建人即使是 admin，
  凭证角色没有的权限也不能用。角色被删除时按空权限处理（fail-closed）。
- 每个凭证可配置 `rate_limit_per_minute`（0 表示不限）和 `allowed_ips`
  （IP/CIDR，逗号或换行分隔）。超限返回 429，来源 IP 不在白名单返回 403；
  限流按凭证计数，缓存键为 `api-credential-rate:<id>`。
- 修改密码接口只接受 JWT，不接受 API Key。
- 菜单默认项、`CONO_MENU`、`MENU_PERMISSIONS`、`MENU_GROUPS`、前端 `SIDEBAR_ITEMS` /
  `MENU_PERM` / `ROUTE_PERM` 已同步，新增角色可在权限管理页勾选。
- 「接口目录」页签调用 `GET /api/api-credential/catalog/`，由 `api/core/api_catalog.py`
  在请求时从 DRF Router、自定义 action、APIView、根路由（如 `auth/refresh`）和函数视图
  （备份/数据库管理）自动生成，不维护数据库清单；新增接口后刷新页面即可看到。
- 目录按 `http_method_names` 和 `catalog_disabled_actions` 过滤，只展示实际可调用的方法；
  覆盖成 405/400 的 action 要把名字放进 `catalog_disabled_actions`，否则目录会显示假接口。
- 目录说明优先取 action 的 docstring；没有 docstring 时由 `CRUD_DESCRIPTIONS` /
  `ACTION_DESCRIPTIONS` 生成中文简介，函数视图和 APIView 也有独立说明映射，
  保证接口目录不出现空白说明。
- 新版合同列表预取 `contract_product_set`、`collection_set`、`invoice_set` 和
  `customer__saler`；`contract/ar` 用 Subquery 一次取出 `last_invoice_date`，禁止在行循环里
  逐条查发票或回款。
- 回款/发票列表用 Subquery 注解 `contract_collected_total` / `contract_invoiced_total`，
  序列化和回款导出优先读注解；月度统计统一走 `chart_utils.monthly_sums()`，
  不要再按 12 个月循环查询。
- 回款摘要按当前季度聚合总额/笔数和回款方式（1 电汇、2 银承、4 万纳信、5 迪链），
  `collection/stats/` 用一次 `values('collection_method')` 分组完成，不要逐方式查询。
- 售后/维修图表的月度数量走 `api/core/chart_utils.py:monthly_counts()`，用
  `ExtractMonth` 一次分组；近三年对比也不要按 36 个月循环 `count()`。
- 计划导出用 `_power_model_attachment_map()` 批量取型号记录和附件名称；
  不要在逐行导出里调用 `attachment_display()` / `power_model_info()`。
- 计划/派任务单列表走 `PowerModelInfoListMixin`，把
  `power_model_info_map` 放进序列化上下文；序列化器优先读预加载结果。
- 合同列表/详情/导出的回款、开票合计用 `collected_total` /
  `invoiced_total` 注解；不要为了合计 prefetch 整张回款/发票子表。
- 客户统计按业务员用 `values('saler__username').annotate(Count('id'))`
  聚合，不要遍历全部客户；聚合前先 `order_by()` 清掉列表排序。
- 产品统计按分类同样用分组 Count，避免加载产品图片预取和整行数据。
- 派任务单统计按生产人员用分组 Sum，不要遍历全部任务单。
- 合同卡片统计用一次 `aggregate(Count(filter=...))`，不要拆成多次 count。
- 售后图表客户占比只取前五组，总数另用 `count()`，不要遍历全部分组。
- 售后维修返件单的「收件时间」取售后服务 `Service.date`（接收日期），
  不能取 `ReturnProduct.date`（返件登记/发货日期）；同型号合并时取较晚的接收日期。

## 列表分页

- `system_setting.page_size` 控制新版列表默认每页条数；列表页必须把 `page_size` 传给 API，
  且 `el-pagination` 的 `page-size`、序号计算要用同一个值。否则后端按设置返回（例如 15 条），
  前端却按 50 分页，后面的记录会翻不到。
- 用户管理 `UserList.vue` 固定 `PAGE_SIZE = 50`，不跟系统设置；这是管理员高频页面，
  避免系统设置成 15 时只显示 15 条。其他列表页使用 `settingStore.pageSize`。

## 合同发货完结标记

- `Contract.shipping_completed` 用于历史合同：没有逐条发货记录，但业务上已发完。
  新增发货单的 `pending-customers` / `pending-contracts` 会排除该标记为 True 的合同；
  编辑历史发货单时仍可通过 `include_contract` 取回。
- 合同详情页的发货状态优先看该标记；有发货记录时显示条数，没有记录时只显示「已发货」。
- 删除或改小发货记录后，如果合同重新出现剩余未发数量，必须清掉该标记，否则
  `pending-customers` / `pending-contracts` 会继续排除这张合同。新旧系统发货删除都走这段逻辑。
- 老系统新增发货的候选计划包含待排产、生产中、部分完成；删掉发货记录后计划会退回待排产，
  不能只筛生产中/部分完成。
- 只写标记、不补发货记录：`api/core/management/commands/backfill_shipping_completed.py`。
- 补发货记录并标记完结：`api/core/management/commands/backfill_shipping_deliveries.py`。
  发货日期优先取发票日期（多张默认取最新，可用 `--invoice-date-mode earliest`），
  无发票取合同日期；数量按合同产品扣减已有发货记录。生产计划不参与：不创建/修改
  可见计划、不刷新计划状态，只用 `is_delete=True` 的占位计划承载发货单外键。
- 两个命令都必须用 `--exclude` 指定仍需发货的合同号，默认只预演，确认后加 `--apply`。

## 发货信息统计

- 发货流水和顶部统计默认都按全部产品分类；只有勾选「只看感应加热/斩波电源」时，
  前端才传 `power_only=1`，列表、年度趋势、客户 Top5、分类占比一起切换。
- 新增发货的 `pending-customers` / `pending-contracts` / `contract-items` / `batch-create`
  同样覆盖全部产品，不能按电源分类过滤；分类限制只属于项目进度、生产计划、项目资料、
  派任务单、发货资料。
- 年度发货趋势的累计发货单、总件数和分月发货量统一按当前年度发货日期统计，
  不能混入往年记录。

## 生产计划：备用编号与状态推导

- **状态不接受手改**。`cono/tools/plan_status.py` 是唯一推导入口（老系统 8000 与新 API 8001
  共用同一张 `plan` 表，两端必须走同一套规则，否则同一计划在两处显示不同状态）：
  发满计划量 → 已完成；有发货未发满 → 部分完成；只派了任务单 → 生产中；都没有 → 待排产。
  判定顺序不能调换。
- 状态编码沿用历史值：`1 待排产 / 2 生产中 / 4 部分完成 / 3 已完成`。**3 仍是已完成**，
  4 是新增的部分完成；`STATUS_CHOICES` 的展示顺序由元组顺序决定，与数值大小无关。
  改这些常量时不要按数值大小重排。
- **无合同计划不再挂占位合同**。`Plan.contract` 可为空，改用 `ReserveBatch`（`reserve_batch` 表，
  `code` 全库唯一）。`Plan.plan_number` 展示合同号，没有就展示备用编号。`is_temp_plan`
  判断 `contract_id is None`，不要再去比对 `TEMP_CONTRACT_NUMBER`。
- `Plan.contract_reserve` 是给老程序读的历史文本列，新代码只写不读（三期下线后删除）。
- **软删批次仍占着 `code`**（unique 约束不带 `is_delete`）。查批次时不要加 `is_delete=False`
  过滤，命中软删的就地恢复；`reserve-available` 也要放行软删编号，否则界面提示「已被使用」
  而保存却成功。
- 计划量可改，但有三条保护：不能小于「已派单量」与「已发货量」的较大值；改动必须填原因
  （`PlanQuantityLog` 留痕）；派单量不能超过计划剩余可派量。老系统 `plan_edit` 与
  API `PlanSerializer` 两处都要有，缺一处就能绕过。
- 派单后只重算真正被派到的计划行，**不能按合同批量刷** `completed_status`——同一合同下
  可能还有没派工的计划行。删除任务单/发货单同样走 `refresh_plan_status`，不要硬写状态值。
- 新增计划页的项目候选只保留产品分类为「感应加热电源」「感应斩波电源」，或分类 id 为
  10/20 的合同，由 `GET /api/plan/project-options/` 过滤；编辑页仍用全量合同下拉。
- 新增计划页选择项目后，`GET /api/plan/contract-products/?contract=<id>` 读取
  `Contract_Product`，按产品逐行展开（产品名称/型号只读，数量取合同数量，单位与备注信息可改）。
  备注信息允许为空：合同产品自动带出的行可先保存，之后再补备注。
  `POST /api/plan/bulk-create/` 在一个事务里批量建计划，任一校验失败整批回滚；
  备用编号仍按 `reserve_code_input` 建/取同一批次。
  `POST /api/plan/<id>/copy/` 复制单条计划到新项目编号：已有合同号挂合同，否则
  建/取备用编号；目标项目还没有项目参数时，一并复制源项目的柜体、方向和线缆配置。
- 列表每个项目卡片提供「编辑项目」，进入 `/plan/edit-project?contract=<id>` 或
  `?reserve_batch=<id>`，复用新增页的产品明细模板，可统一修改/新增/删除产品行。
  `GET /api/plan/project-detail/` 读取项目全部计划；`POST /api/plan/project-bulk-update/`
  在一个事务里更新、新增、软删计划；计划量变化必须带全局 `quantity_reason`，
  已有派单或发货的产品不允许删除。
- 项目参数按**项目**保存，项目下多个产品共用一套：柜体颜色（RAL7035(偏白)/RAL7045-灰）、
  空调与进出水口方向（面向柜体左/右）、显示方式（柜门开孔/柜门不开孔）、
  显示设备（10寸触摸屏/12寸工控机）在 `PlanProjectParameter`；线缆在 `PlanCable`，
  类型支持负载线/通讯线/反馈线，可配置多条「类型/规格/单根长度/根数/备注」。
  线缆配置总套数 `PlanProjectParameter.cable_set_count` 表示整套线缆配置需要几套，
  不是每根线缆各自几套；规格可留空，负载线规格只提供 RYJVS-33*2*1.5，
  反馈线规格只提供 RVVS-2*1.5，其他规格不再提供。
  新增项目默认柜体 RAL7035(偏白)、空调/进出水口左、柜门开孔、10寸触摸屏；
  有合同挂 `contract`，无合同挂 `reserve_batch`，两者只能二选一；备用编号关联合同后
  由 `merge_reserve_parameters` 把参数迁到合同。
- 生产计划列表提供「批量识别备注」：`POST /api/plan/parse-project-parameters/`
  按项目汇总 `Plan.configuration`，由 `api/core/plan_remark_parser.py` 识别柜体颜色、
  空调/进出水口方向、显示方式、显示设备、线缆和总套数；备注未提供的字段按默认值，
  已有非默认参数不覆盖，没有备注的项目按默认值创建。识别逻辑只认明确标签和关键词，不做模糊猜测。
- 行业附件仍按产品行保存（`Plan.industry_attachment_name/code`），因为它随产品型号变化；
  新增/编辑页把行业附件放在产品明细列，项目参数只显示一个面板，不再按产品分 Tab。
- 生产计划列表按项目号分组：每个项目底部显示一次「项目参数」行；
  每条产品计划下方显示自己的「配置信息」和「备注」。
  配置信息来自 `PlanSerializer.power_model_info`，按产品型号读取 `PowerModelRecord`
  参数快照，展示额定功率（固定 kW）、拓扑结构、控制方式、最高工作频率/最大电流、
  调功方式、应用行业和附件编码；项目参数不再随产品重复。项目参数和配置信息的标题
  主标题用粗体且不额外着色，参数小标题用浅灰蓝色、参数值用浅蓝色；
  各项参数之间用分号分隔且不留空隔。
- 列表行内操作统一为「编辑 / 复制 / 删除」；行内编辑进入项目编辑页并高亮该产品，
  项目卡片顶部另保留「编辑项目」批量入口。
- 行业附件由产品型号匹配 `PowerModelRecord.model_code`，从 `parameter_snapshot.segments`
  中取附件段的 `display/code`；显示名称优先按行业+附件编码查 `PowerIndustryAttachment`，
  快照里的旧名称只作回退。合同产品行随 `contract-products` 一起返回，手动选型号时调
  `GET /api/plan/product-power-info/?product=<id>`。没有选型记录时显示“未匹配”，不要阻断保存。
- 新增计划批量保存时，`POST /api/plan/bulk-create/` 顶层传 `project_parameters`，只落一套；
  编辑单条计划时 `PUT /api/plan/<id>/` 也带 `project_parameters`，保存后同项目其他产品读取到同一套参数。
  `GET /api/plan/project-parameters/?contract=<id>` 或 `?reserve=<code>` 用于新增页复用已有配置。
- `GET /api/plan/project-options/` 只返回尚未生成有效生产计划的合同项目；计划软删后项目会重新出现。
  新增页的交货日期由「生效日期 + 货期」自动计算，货期默认 60 天且可修改，交货日期不允许手工改。
- 历史数据修正：`api` 目录下 `manage.py fix_plan_status`（默认只报告，`--apply` 才写库，
  `--include-completed` 连已完成的一起重算）。

## 单号生成与并发（2026-11）

- **编号生成统一入口** `cono/tools/numbering.py`：老系统（8000）、新 API（8001）、
  `flow_bridge` 三处共用，不要在视图里各写一份。历史上 `flow_bridge.py` 与
  `cono/views/service.py` 各有一份硬编码 `CN2025WX` 的实现，已合并。
- 编号带年份（`CN{年}WX{流水}`），跨年自动换前缀；查询用 `startswith` 限定当年。
  不能用 `Max(number)`：流水过 999 后字符串比较会退回旧号，必须按 id 递增逐个探测空号。
- **唯一约束靠数据库**：`flow_number` 与 `service_number` 都是 `unique=True`。应用层
  「先查空号再写入」在并发下必然撞号，靠 `IntegrityError` 捕获后换号重试
  （`NUMBER_RETRIES=5`）。
- **陷阱：DRF 的 `UniqueValidator` 会让重试变成死代码**。它在校验阶段就把重复号判成
  400，根本走不到 `create()` 里的 `IntegrityError`。因此 `ServiceSerializer` 用
  `extra_kwargs={'service_number': {'validators': []}}` 关掉自动校验，改为
  `validate_service_number`（只校验用户手填的值）+ 数据库约束兜底。
  同理，**服务端生成的编号必须在 `perform_create` 里注入**，不能在 `create()` 里
  先塞进 `request.data`，否则同样会被校验器拦下。
- **软删除记录仍占着唯一索引**（unique 约束不带 `is_delete`）。生成器与
  `validate_flow_number` 都不能加 `is_delete=False` 过滤，否则会生成「看起来可用、
  实际冲突」的号，重试 5 次全部失败。
- 迁移 `0059` 加唯一索引前会先查历史重复号，报错时列出具体单号。生产库若报此错，
  先清理重复数据再重跑迁移。

## 列表接口的 N+1

- `UserSerializer.role_display` 曾经是模型属性，每个用户查一次 `auth_role`，
  用户列表因此 N+1。改为 `SerializerMethodField` + `UserViewSet.get_serializer_context()`
  注入 `role_names`（`cono/tools/auth_profile.py: role_name_map()` 整表取一次）。
  用户列表从 68 次查询降到 4 次，且与行数无关。新增列表页时留意同类「每行查一次字典表」。

## iOS 原生客户端（`ios/ConoAftersales`）

- 纯 SwiftUI 原生应用，不是 WebView 壳；XcodeGen 生成工程（`project.yml`）。
  最低 iOS 15.0，Bundle ID `com.cono.aftersales`，显示名「科诺」。
- 云端构建：`.github/workflows/cono-ios-native.yml` 产出**无签名 IPA**；
  `.github/workflows/cono-ios-native-smoke.yml` 在模拟器启动并截图。推送到 `main`
  或 `ios/ConoAftersales/**` 会触发，tag `ios-native-v*` 也会触发。
- 安装：iPhone Safari 下载 IPA → 分享 → TrollStore 安装。可用安装包有两处：
  GitHub Release 的 `ConoAftersales.ipa`，以及仓库内
  `ios/build/ConoAftersales-<版本>-build<构建号>.ipa`（随 Release 一起更新，
  避免仓库里留旧包导致装回老版本）。
- 底部导航固定五项：**业务 / 生产 / 售后 / 统计 / 我的**（`MainTabView.swift`）。
- 业务 / 生产 / 售后三个 Hub 的导航栏左上角有公告铃铛（`AnnouncementBell.swift`），
  未读数来自 `announcement/unread-count/`，有未读时显示红点；点击弹出公告列表
  （`AnnouncementListView.swift`），进入详情自动标记已读（`announcement/<id>/read/`）。
  未读数每 60 秒轮询一次，登出时清空并停止。
- 业务模块（`BusinessHubView.swift`）：
  - 合同管理：`ContractListView` / `ContractRecordView` / `ContractFormView`，
    接口 `contract/`、`contract/stats/`、`contract-product/`、`contract/export/`。
  - 回款登记：`CollectionListView` / `CollectionFormView`，接口 `collection/`、
    `collection/customers/`、`collection/contracts/`、`collection/export/`。
  - 发票登记：`InvoiceListView` / `InvoiceFormView`，接口 `invoice/`、
    `invoice/customers/`、`invoice/contracts/`。
- 售后模块（`ServiceHubView.swift`）顶部标签切换售后服务、维修记录、售后返件，
  以及售后流转的产品档案、寄出登记、返回登记；各页面去掉自己的
  `NavigationView`，由 Hub 提供外层导航。
- 统计（`StatisticsView.swift`）读取 `home/` 的 `charts` 与 `metrics`：
  顶部四项为本年度合同额、本季度回款金额、本月发货件数、客户数；下方为
  企业年度业绩柱状图、客户销售占比；图表需要 `chart_*` 权限才有数据。
- 金额字段：DRF Decimal 默认序列化为字符串，`BusinessModels.swift` 的
  `decodeFlexibleDouble` 同时接受数字和字符串；新增金额模型不要直接 `Double` 解码。
- 客户选择器 `CustomerPickerSource` 支持 `.business`（全量客户）、`.collection`
  （有欠款客户）、`.invoice`（可开票客户）等来源；合同表单用 `.business`，
  避免依赖售后权限接口。
- 合同金额由明细“数量 × 单价”计算，前端 `total > 0` 才允许保存，后端也会重算。
- 合同产品名称使用可搜索选择页；选中产品名称后按 `productcategory` 重新拉该分类的型号
  （最多 200 条），不再只依赖启动时 `allProducts()` 的前 200 条，避免选了产品名称却看不到型号。
- 我的页面新增「更多功能」：客户、产品分类、产品、仓库、产品铭牌、项目资料、
  合同产品、部门、用户、权限、公告、操作日志、账号密码、应收应付、公司信息、
  系统设置、数据备份；通用实现见 `AdminModels.swift` / `AdminStore.swift` /
  `AdminListView.swift`，按 `permissionCodes` 控制入口。
- 应收应付（iOS `AccountsView`、Android `AccountsScreen`、Web `ChartView`）顶部用
  「开票未付款 / 未开票未付款」tab 切换，只展示当前 tab 的合同列表，余额也跟随当前 tab。
- 个人资料与修改密码：`ProfileEditView.swift` 调用 `user/me`、`user/profile/`；
  `PasswordChangeView.swift` 调用 `auth/change-password/`。
- 修改资料只允许改头像/性别/手机/身份证/地址；部门、角色、入职时间由管理员在
  「更多 → 用户管理」里分配，`POST /api/user/profile/` 会忽略这三个字段。
- 「我的」页不再显示「我的资料」卡片；系统头像默认显示 12 个，点「更多」展开；
  手机/身份证/地址增加用途提示。
- 公告：`python manage.py publish_app_release_announcement` 读取
  `projects/cono_new/{windows,android,ios}/build` 里**最新**的安装包，原地更新置顶公告
  「科诺 App 最新版本下载（Windows / Android / iOS）」：标题/正文/发布人（默认 admin）
  自动刷新，附件替换为最新安装包，版本/大小/外网地址/SHA256 都由文件生成；内容变化时
  清空已读记录，所有人重新看到未读红点。构建新 App 后执行 `./deploy/sync.sh announce`
  只同步安装包并更新公告；`./deploy/sync.sh new` 会在迁移后自动执行一次。也可手动执行：
  `docker exec cono_api python manage.py publish_app_release_announcement`。
- 公告里的外网地址指向 GitHub Release：iOS 用 `ios-native-v<short>-build<build>`，
  Android/Windows 用 `android-v<version>` / `windows-v<version>`。发布新包时同步上传
  Release 资源（并删旧包），否则公告外网链接会 404。
- `avatar` 是新增接口：只跑 `./deploy/sync.sh vue` 同步前端、不跑 `new` 同步后端时，
  会出现头像不显示。改完后端必须 `./deploy/sync.sh new`（会重建 `cono_api` 镜像和容器）。
- 云端只读站点：`.env` 设 `CONO_READ_ONLY=1`，`ReadOnlyMiddleware` 拦截非 GET 写接口
  （登录/刷新/公告已读/page-view 除外），操作日志、公告已读、附件下载计数不落库；
  云 MySQL 用 `read_only`/`super_read_only` 副本。
- 统计页顶部取消客户数；新增「业务员销售占比」本年度 TOP5 卡片，数据来自
  `home/` 的 `charts.saler_pie_labels` / `saler_pie_values`。
- 「合同产品展示」已从我的页面移到业务顶部标签，与合同管理、回款管理、发票管理同级。
- 业务员销售占比使用 SwiftUI `Canvas` 绘制真实饼图，再配图例与金额。
- 合同产品列表只展示合同号、客户名称、产品名称、产品型号、数量、单价、金额。
- 业务顶部标签为合同管理、合同产品、回款管理、发票管理；合同管理不再显示统计卡片。
- 生产顶部标签为生产计划、项目进度、派任务单、发货管理。项目进度调用
  `project-progress/?all=1`，列表显示状态、完成度、交期与缺资料，详情展示阶段/节点；
  `ProjectProgressView.swift` 不做二次排序，沿用后端最新项目在前的顺序。
- 发票列表显示「剩余未开发票」（`contract_uninvoiced_amount`），金额为 0 显示绿色，
  仍有余额显示橙色；发票编辑页的「当前合同」也显示该字段。
- 发票批量导入预览支持逐行删除或一键删除错误行；提交时前端传 `row_nos`，
  后端 `/invoice/import/` 只导入选中的行。
- 公告管理列表不展示正文内容列，正文只在编辑弹窗里查看。
- 合同产品展示按后端返回顺序展示，后端已按合同序号倒序，App 不再自行排序。
- 业务员销售饼图调用 `/contract/charts/` 的第三个图表 `salesman`，标题使用接口 `year`，显示为「YYYY年度业务员销售业绩占比」。
- 基础资料分组与网站侧边栏一致：基础资料=客户管理/产品管理/产品分类/仓库管理/部门管理/公司信息/产品铭牌；
  生产交付=项目资料；业务单据=应收应付；系统设置=基本设置/用户/权限/公告/日志/备份/账号密码。
- 公司信息用 `CompanyInfoView` 直接展示并编辑 10 个字段（公司名称/税号/银行账号/开户行/银行行号/
  电话/地址/传真/邮箱/网址），走 `company/` 的 GET/POST/PUT；客户详情补税号/开户行/账号/开户行号。
  公司信息是单例，`DELETE /api/company/{id}/` 已禁用；新增/编辑需要 `company_edit`。
- 用户管理显示身份证号/入职时间，权限管理显示权限数/菜单数。
- 公司信息详情里的公司名标签用「公司名称」，不能复用客户模块的「客户名称」（`AdminListView.detailLabel`）。
- AppIcon 使用 `Assets.xcassets/AppIcon.appiconset/app.png`，必须是 **1024×1024**；`Contents.json` 只声明了 1024×1024，传 1254×1254 之类的尺寸会让 `actool` 报 `did not have any applicable content` 并直接构建失败。
- 图标是纯色底 + 单色 logo，入库用 **RGB（color type 2）1024×1024 PNG、无 alpha**；不要用调色板 PNG（color type 3）：`actool`/Pillow 对调色板 PNG 兼容性差，容易编译失败或显示不出图标。2026-12-07 的 `app.png` 就是调色板 PNG，已重编码为 RGB（约 36KB，IPA ≈2.1MB）。
- 版本：1.8.0（Build 36）；升级时同步 `project.yml` 的 `MARKETING_VERSION` /
  `CURRENT_PROJECT_VERSION`、`ios/build` 里的 IPA 和发布说明中的 SHA256。
- 1.8.0（Build 36）的 IPA SHA256：`09f9b2a9de3da7b75a6cd3f03dce252c53c81c439c1b5c4fea1134fabe8be45c`。
- 桌面显示名固定「科诺」，不带版本号：`Info.plist` 的 `CFBundleDisplayName` 为「科诺」。
- 页面背景统一使用 `PageBackground`（`DesignSystem.swift`）：顶部淡蓝 → 系统分组背景的
  竖向渐变；业务/生产/售后 Hub 的 `ModuleTabBar` 也用该渐变，统计/我的/登录页直接作为
  页面背景。页面中间不再放蓝色渐变页头。
- 二级页面顶部标题统一居中：`centeredNavTitle(_:)`（`DesignSystem.swift`）设置 inline
  导航标题，操作按钮仍放在 `.toolbar` 的 trailing；合同/生产计划/派任务单/发货/售后/
  维修记录/返件/产品档案/寄出/返回/回款/发票/通用管理列表都已接入。不要再在页面内
  重复写同名标题（导航标题 + Section header 会显示两遍）。
- 「我的 → 更多功能」里的公司信息/应收应付/基本设置/数据备份各自在页面内设置
  `centeredNavTitle`；`AdminListView` 只给通用列表设置标题，避免导航标题叠加。
  基本设置直接读单例详情 `system-setting/1/` 回填当前值（列表接口是分页的，
  字段在 `results` 里）。
- 1.7.0 起「我的」页改为卡片式布局；基础资料 / 系统设置模块支持新增、编辑、删除：
  客户（含联系人）、产品、产品分类、仓库、部门、用户（重置密码 / 权限配置）、
  角色（权限配置）、公告（发布 / 下架）、账号密码；基本设置改为表单，数据备份支持创建 / 恢复 / 删除。
  通用表单在 `AdminFormView`，字段定义在 `AdminFormSchema.swift` 的 `AdminModule.fields`。
- 「我的」页的分类顺序把 **基础资料** 放第一位（`AdminCategory` 枚举顺序），避免被「业务单据」「生产交付」的长列表淹没；调整顺序只改枚举声明顺序即可。
- 所有 API 路径必须带结尾 `/`：Django 的 `APPEND_SLASH` 会把 `/user/me` 301 到 `/user/me/`，
  而 `URLSession` 在重定向时会丢掉 `Authorization` 头，导致 401 → 全局登出（「我的 → 修改资料」
  会直接跳回登录页）。`APIClient.makeURL` 已统一补 `/`，新增路径也不要省略。

## Windows 客户端（`windows/ConoAftersales`）

- **WinUI 3 + WebView2 桌面壳**（Windows App SDK 1.8.x）+ .NET 8，目标 `net8.0-windows10.0.19041.0`，
  非打包（`WindowsPackageType=None`、`WindowsAppSDKSelfContained=true`），版本 1.8.0（文件版本 1.8.0.25），
  与 iOS 对齐。`MainWindow` 加载 NAS 前端 `http://192.168.1.202:8001`，不再走原生页面。
- Windows 端加载 NAS 上的 Vue 前端，项目进度、发票剩余未开发票、合同产品倒序等
  Web 新功能随前端部署自动生效，无需改原生壳；只有壳本身（地址、下载、窗口行为）变更才需重打包。
- 结构：`MainWindow`（WebView2 壳：加载中/失败重试、站内新窗口留在应用内、外链走系统浏览器）、
  `Services/`、`Models/`、`Modules/ModuleCatalog.cs`；`Views/` 下的原生页面保留但当前壳不再使用。
- WebView2 使用默认用户数据目录，登录态会保留；
  Inno Setup 会检测 WebView2 运行时，缺失时提示打开微软下载页。
- 构建：`.github/workflows/cono-windows.yml` 在 `windows-latest` 上
  `dotnet publish -c Release -r win-x64 --self-contained true -p:WindowsAppSDKSelfContained=true`，
  再用 Inno Setup 打包成 `projects/cono_new/windows/build/ConoAftersales-Setup-1.8.0.exe`，
  上传 artifact `ConoAftersales-windows`。
- Inno Setup 的中文语言文件已随仓库放在 `windows/installer/ChineseSimplified.isl`，
  不要再引用 `compiler:Languages\ChineseSimplified.isl`（Chocolatey 安装的 Inno Setup 不带该文件）。
- 注意：`MicaBackdrop` 在 `Microsoft.UI.Xaml.Media`（不是 `Microsoft.UI.Composition.SystemBackdrops`）；
  `ConoAftersales.Models.ColumnDefinition` 与 `Microsoft.UI.Xaml.Controls.ColumnDefinition` 同名，
  在代码里创建 Grid 列时要写全名。
- Release：`windows-v1.8.0`（https://github.com/wkonline/my-ai-archive/releases/tag/windows-v1.8.0），
  资产 `ConoAftersales-Setup-1.8.0.exe`；SHA256 `f6b2b90db53f14b53e98d50c0652ab668fafab771b5e681b8f3edb619b1761a7`。

## Android 客户端（`android/ConoAftersales`）

- **原生 Kotlin + Jetpack Compose（Material3）**，已从 WebView 壳重写；Hilt 依赖注入，
  Vico 2.0.2 图表，Coil 图片，DataStore + EncryptedSharedPreferences 会话。
  包名 `com.cono.aftersales`，显示名固定「科诺」，最低 Android 7.0（API 24），targetSdk 35。
- 生产顶部标签包含「项目进度」（`ProjectProgressScreen.kt`），读取
  `project-progress/?all=1`，卡片展示状态、完成度、交期、缺资料，点击查看阶段节点；
  权限沿用 `plan_list`，不提供新增/编辑/删除。
- 发票行显示「剩余未开发票」（`contract_uninvoiced_amount`），0 为绿色、有余额为橙色。
- 合同产品列表直接使用接口顺序；后端按合同序号倒序，客户端不再排序。
- 结构：`ConoApp.kt`（`@HiltAndroidApp`）→ `MainActivity.kt`（`@AndroidEntryPoint`）→
  `ui/AppNav.kt` 的 `ConoNavHost`；底部导航「业务 / 生产 / 售后 / 统计 / 我的」。
  `ui/MainShell.kt` 放 iOS 风格底部 Tab、大标题和内嵌 `NavHost` 的胶囊二级 Tab；
  `ui/ModuleScreens.kt` 按 `modules/ModuleCatalog.kt` 的字段定义生成通用列表/详情/表单；
  `ui/ProfileScreens.kt` 放「我的」、修改资料、修改密码、服务器地址；
  `ui/AdminScreens.kt` 放公司信息、基本设置、数据备份、用户/角色权限、应收应付。
- 数据层：`data/Models.kt`、`data/SessionStore.kt`、`data/ApiClient.kt`
  （OkHttp + JWT，`/api` 前缀，401 自动刷新）、`data/Repositories.kt`。
- 视觉 1:1 对齐 iOS：`ui/Theme.kt` 是 iOS `DesignSystem.swift` 的 Compose 映射
  （`IOS.Accent`、渐变、字号、圆角），`ui/Common.kt` 提供 `PageScaffold`（白底居中标题 +
  蓝色返回键）、`LargeTitle`、`SectionCard`（18dp 圆角 + 13sp 灰色小标题）、`ModuleTile`
  （2 列网格）、`ModuleLinkRow`、`ModuleTabBar`（胶囊二级导航）、`EmptyStateView`、
  `PrimaryButton`。页面背景统一 `PageSurface`/`pageGradientBrush()`（顶部 10% 强调色渐变到
  `#F2F2F7`）。新增页面优先复用这些组件，不要再写渐变顶栏或 Material 默认卡片。
- 图标：`res/mipmap-*` 的 `ic_launcher.png` / `ic_launcher_round.png` 和
  `ic_launcher_foreground.png` 都从 iOS 的 1024×1024 `app.png` 生成；
  API 26+ 用 `mipmap-anydpi-v26/ic_launcher.xml` 自适应图标（蓝底 + 白 logo）。
  换 Logo 后重新生成即可，源图仍要求 1024×1024。
- 桌面显示名固定「科诺」，不带版本号：`AndroidManifest.xml` 用
  `android:label="@string/app_name"`，`strings.xml` 的 `app_name` 为「科诺」。
- 构建：`.github/workflows/cono-android.yml` 在 `ubuntu-latest` 上用 JDK 17 +
  预装 Android SDK 跑 `./gradlew :app:assembleRelease`，产物
  `app/build/outputs/apk/release/app-release.apk`，上传 artifact
  `ConoAftersales-android`。本地构建：
  ```bash
  cd projects/cono_new/android/ConoAftersales
  JAVA_HOME=/path/to/jdk17 ANDROID_HOME=/path/to/android-sdk ./gradlew :app:assembleRelease
  ```
- 签名：release 复用 debug keystore（`signingConfig = signingConfigs.getByName("debug")`）。
  CI 把 `ANDROID_USER_HOME` 固定到项目内 `.android-user/`，并缓存
  `.android-user/debug.keystore`（key `cono-android-debug-keystore-v2`），保证后续版本
  同一签名；缓存丢失会导致签名变化，需要卸载重装。
- 版本：1.8.0（versionCode 14），与 iOS 1.8.0 功能对齐。升版本时改
  `app/build.gradle.kts` 的 `versionCode` / `versionName`，并同步 CI 里
  `ConoAftersales-1.8.0-build<构建号>.apk` 的文件名。
- 依赖注意：Kotlin **2.1.0** + Compose compiler 2.1.0 + KSP `2.1.0-1.0.29`；
  Vico 必须用 **2.0.2**（2.4/2.5 用 Kotlin 2.3 编译，2.0.21 编译器读不了；
  且 2.5 要求 compileSdk 37）。`androidx.core` 用 `resolutionStrategy` 固定 1.15.0，
  避免传递依赖升到 1.16/1.17 触发 AGP/compileSdk 升级要求。
- 安装包：仓库内 `android/build/ConoAftersales-<版本>-build<构建号>.apk`
  （随 Release 更新，只留最新包，避免仓库里留旧包导致装回旧版本，和 iOS 的
  `ios/build` 一致）。当前 1.8.0 build 14：`ConoAftersales-1.8.0-build14.apk`（项目资料接入共享合同目录），
  约 16.0 MB，SHA256 `56fce64a3197cd4e668aa2b43908d931ff7c881a6765db4c391053908e8d4427`。

## 个人资料与头像（2026-12）

- `cono.User` 新增 `avatar`（CharField 255，可空），迁移 `cono/migrations/0060_user_avatar.py`。
  存两种值：系统头像 `/QQimage/...`，或上传头像 `/media/avatars/avatar_<id>_<rand>.<ext>`。
- 系统头像：`frontend/public/QQimage/`（QQ01-03 + 动物/男生/女生，共 96 张，约 2MB）。
  `frontend/public/QQimage/manifest.json` 由目录生成，`ProfileEdit.vue` 启动时 fetch 加载；
  新增/替换图片后重新生成 manifest 即可。`frontend/public/avatars/` 已删除不再使用。
- 上传：`POST /api/user/avatar/`（multipart 字段 `file`，`UserViewSet.upload_avatar`），
  仅 PNG/JPG/WEBP/GIF、≤2MB，Pillow 校验后保存到 `MEDIA_ROOT/avatars/`，
  返回 `{"avatar": "/media/avatars/..."}`；替换时删除旧的上传头像（系统头像不删）。
- `UserSerializer.validate_avatar` 只放行 `/QQimage/...` 与 `/media/avatars/<name>.<ext>`（禁止 `..`），
  防止把任意外链写进头像；`POST /api/user/profile/` 的允许字段已加入 `avatar`。
- 个人资料页不再允许修改部门；部门/角色/入职时间由管理员在用户管理里编辑。
- 系统头像默认只显示 12 个，点「更多」展开；手机/身份证/地址增加用途提示。
- 登录/注册响应与 `GET /api/user/me/` 都返回 `avatar`；前端 `ProfileView`/`ProfileEdit`
  保存后同步 `userStore.user`，顶栏头像立即更新。
- 前端：`ProfileEdit.vue` 提供上传按钮 + 系统头像（默认 12 个，点「更多」展开）；
  `ProfileView.vue` 显示头像并保留「更换头像」入口；`AppLayout.vue` 的 `el-avatar`
  使用 `src=user.avatar`。
- Android/iOS 的「我的」页已移除「我的资料」卡片；修改资料页支持上传自定义头像和
  选择 96 张 QQimage 系统头像（默认 12 个，点「更多」展开）；Windows 壳直接加载 web。
  系统头像清单来自 `${serverRoot}/QQimage/manifest.json`，头像值存相对路径。
- Web `ProfileView.vue` 也移除了「我的资料/详细信息」信息表，只保留头像、姓名、
  角色/部门和最近操作日志。
- 本地 Vite dev 已代理 `/media` 到 8001；生产由 Nginx 同源提供。
- 测试：`UserAvatarTests`（me 返回 avatar、系统头像保存、外链拒绝、上传落盘）。
  运行：
  `PYTHONPATH=. USE_SQLITE=1 CONO_LOCAL_DB_PATH=/tmp/cono_api_test.sqlite3 api/.venv/bin/python api/manage.py test api.core`
  （从 `projects/cono_new` 目录执行；API 测试用 `api/manage.py`，不要用根 `manage.py`，
  后者是旧系统设置，会把未认证请求 302 到旧登录页）。
- 部署：`./deploy/sync.sh new`（重建 API、执行迁移 0060、重启）+ `./deploy/sync.sh vue`（前端 index.html + QQimage + assets）。

## 电源型号历史回填（2026-12）

- `cono/tools/power_model.py` 的 `parse_model_code` 按当前启用的规则把已有型号反解成
  `parameter_snapshot.segments`；只解析进入型号的字段，解析后校验规则条件。
- 回填入口：`POST /api/power-model/records/backfill-plans/`（权限 `power_model_save`），
  或管理命令 `python manage.py backfill_power_model_records [--dry-run] [--user <用户名>]`。
- 回填只处理未删除生产计划中出现的产品型号；已存在的 `PowerModelRecord` 跳过，
  无法解析的型号在 `unmatched` 中返回，命令会逐条打印。
- 生成的记录 `source='plan'`、备注「生产计划产品匹配生成」，创建人默认取计划制单人。
- 电源型号历史页有「从生产计划生成」按钮，执行后刷新列表并提示新增/已存在/未匹配数量。

## 账号密码分类（2026-12）

- `AccountVault.category` 内置 `myself` / `cono` 两种，新增默认 `myself`。
- 老版 `AccountVaultModelForm` 使用下拉框；新版 `VaultForm.vue` 使用 `el-select`，两边保持一致。
- 历史自由文本分类在编辑时临时加入选项，避免旧记录被迫丢失原值；新增只展示两个内置分类。

## 数据库字段与冗余审计（2026-12）

- 全站字段说明：`docs/database_schema.md`，由
  `python api/manage.py db_schema_doc` 从模型生成，不要手工维护。
- 冗余/派生字段一致性：`docs/database_audit.md`，只读命令
  `python api/manage.py db_redundancy_audit`（`--json --fail-on-issues` 可用于定时任务）。
  `service_return_status_legacy` 是历史例外，不计入失败。
- 修复冗余字段漂移：`python api/manage.py db_repair_redundant_fields` 默认 dry-run；
  加 `--apply` 才写库。合同汇总金额必须显式 `--only contract_totals`，会重算财务口径。
- 老系统 8000 与新 API 8002 共用同一个库。六个客户冗余列已完成代码切换：
  0081/0082/0083 均已删除并验证。
  读取统一走 `contract.customer` / `service.customer` / `plan.contract.customer`。
  删列后老系统查询和模板也必须走父单据：`Invoice`/`Collection` 没有 `customer`，
  `select_related` 只能写 `contract__customer`，模板用 `obj.contract.customer`；
  首页曾因 `select_related('customer')` 直接 500。
  部署时必须先升级 8000/8002，再执行迁移；旧代码不能和删列后的库混用。安全顺序：
  `SKIP_MIGRATE=1 ./deploy/sync.sh old` → `SKIP_MIGRATE=1 ./deploy/sync.sh new`
  → `./deploy/sync.sh migrate`。
- 发货单客户不再存 `product_delivery.customer`；API 的 `customer`/`customer_name`
  是只读别名，经 `plan.contract.customer` 派生，供旧客户端兼容。
- 容易误读的字段：`production_task.contract_id`、`contractfile.contract_id`、
  `product_delivery.contract_id` 实际都指向 `plan.id`；`plan.contract_id` 才指向合同。
- `plan.completed` 必须与 `completed_status=3` 一致；改这类派生字段时同步更新审计规则。
- 合同产品导入后必须调用 `Contract.refresh_totals()`；否则合同表头数量/金额会停在
  导入前的值。2026-12 生产首次审计的 1243/1253 条合同汇总漂移主要来自这里。
- `service.return_status=2` 但无 `return_product` 的 627 条是历史数据，不要自动补
  `return_product` 假记录。`db_repair_redundant_fields --only return_status` 默认只修
  “有返件记录但全部软删除”的工单；完全无返件记录的历史工单需显式
  `--include-legacy`，且必须先业务确认。
- 售后返件待返件列表只展示 `Service.date >= 2025-01-01` 的维修单，统一走
  `Service.pending_return_services()`，老系统和新 API 不要各写一份条件。
  更早的未返件历史数据用 `mark_legacy_unreturned_services_returned` 标记为已返；
  该命令默认 dry-run，`--apply` 才写库，且只改状态和备注，不补假返件记录。

## 数据库管理（2026-12）

- 新版「系统管理 → 数据库管理」路由 `/database`（旧 `/backup` 重定向），页面
  `frontend/src/views/system/BackupView.vue`；菜单权限仍是 `backup_database` /
  `restore_database`，切换库额外要求 `systemsetting_edit`。
- API：`/api/backup/*` 负责备份列表/创建/恢复/删除，`/api/backup/restore/latest/`
  恢复最新备份；`/api/database/info|test|switch/` 查看、测试和切换主备库。
- `cono/tools/runtime_db.py` 的 `RuntimeDatabaseMiddleware` 已加入新 API 和老系统
  `MIDDLEWARE`。每个请求读取 `deploy/db.env`，参数变化时关闭本线程连接并替换
  `connections.databases['default']`，因此不重启容器也能让所有 worker 切库。
- 切换接口用页面输入的 NAS root 密码连接 3307，检查 `SHOW REPLICA STATUS` 后执行
  `STOP REPLICA / RESET REPLICA ALL / SET GLOBAL super_read_only=OFF, read_only=OFF`，
  再改 `deploy/db.env`。密码不落库、不写日志。
- 备份/恢复、`cono_backup` 定时任务都优先读 `db.env` 的当前库，切到 NAS 后备份也走 NAS。
- `deploy/sync.sh` 默认保留 NAS 上的 `deploy/db.env`，`DB_ENV_PUSH=1` 才用本地覆盖；
  `db-failover.sh` 默认读取 NAS 版本，避免 Mac 旧 201 配置把线上切回故障库。
- 201 完全宕机时 API 无法登录，数据库管理页不可用；仍需
  `DB_ROOT_PASSWORD=... ./deploy/sync.sh db-promote` 带外切换。

## 老版 Django（8000）性能与维护（2026-12）

- 图表按月聚合统一走 `cono/tools/chart_data.py` 的 `monthly_series` / `monthly_series_by_year`；
  禁止在视图里按 12 个月循环查询。合同、回款、发票、发货、售后列表的图表均已改用该工具。
- 列表视图优先 `select_related` / `prefetch_related`；`Contract.total_collection()` /
  `total_invoice()` 会优先读取 `collection_set` / `invoice_set` 的预取缓存，合同列表已预取，
  避免每行再发聚合查询。
- 列表表格统一放在 `.cono-table-scroll`（历史页面为 `.scrollablr-table`）中，低分辨率下横向滚动；
  固定布局表格（如维修记录）额外设置 `min-width`，避免列被压扁。
- `cono/test_performance.py` 覆盖列表页查询数、图表聚合和合同统计缓存。运行：
  `DJANGO_SETTINGS_MODULE=local_test_settings CONO_LOCAL_DB_PATH=/tmp/cono_old_test.sqlite3 api/.venv/bin/python manage.py test cono`
- `/upload/` 旧 Excel 导入占位已废弃，重定向首页；如要恢复导入，另建管理命令，不要恢复注释块。

## 测试与依赖审计（2026-12）

- API 全量测试：`PYTHONPATH=. USE_SQLITE=1 CONO_LOCAL_DB_PATH=/tmp/cono_test.sqlite3 api/.venv/bin/python api/manage.py test core`
  （当前 388 条；LibreOffice 缺失时的 `RuntimeError` 是测试 mock 的预期日志，不算失败）。
- 老系统测试：同环境执行 `manage.py test cono`（26 条）。
- 前端单测：`cd frontend && npm test`（Vitest + jsdom，`src/**/*.test.js`）。
- 前端冒烟：`npm run test:e2e`（Playwright，先 `npx playwright install chromium`；用 `vite preview` 起 dist，API 请求在测试内 mock）。
- `npm run build` 的 `postbuild` 会检查 JS gzip 体积上限 750 KB；新增依赖导致超限时先拆包，不要直接调高阈值。
- CI：`.github/workflows/cono-frontend.yml` 在 frontend 变更时跑 `npm ci → npm test → npm run build → Playwright`；`.github/workflows/cono-api.yml` 在 api/cono 变更时跑 API 388 条与老系统 26 条测试（SQLite + `local_test_settings`，不依赖生产库）。
- 依赖审计：`uvx pip-audit -r api/requirements.txt`、`npm audit`。`api/requirements.txt` 已升到 Django 5.2.20 / DRF 3.18.3 / simplejwt 5.5.1 / pandas 3.1.2 / cryptography 51.0.1 / pypdf 7.4.2；CI、Docker、start.sh 统一用 Python 3.12。Django 6.x 要求 MySQL 8.4+，当前 NAS 是 MySQL 8.0.38，升级数据库前不要升 Django 6。Pillow 13.0.0 的 CVE-2026-137940 暂无修复版本，升级前先确认上游。
