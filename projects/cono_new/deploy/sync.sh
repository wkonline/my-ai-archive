#!/bin/bash
# NAS 部署统一入口（192.168.1.202）
#
#   ./deploy/sync.sh old         老版系统（前后端不分离，8000）
#   ./deploy/sync.sh new         新版系统（前后端分离，8001 → API 8002）
#   ./deploy/sync.sh vue [文件]  只同步前端产物（可选指定单个组件）
#   ./deploy/sync.sh all         先 old 再 new
#   ./deploy/sync.sh migrate     只执行数据库迁移，不同步代码
#
# 环境变量：
#   DRY_RUN=1   只打印将要从 NAS 删除的文件，不实际删除
#   PRUNE=0     不同步删除，保留 NAS 上多余的文件
#   SKIP_MIGRATE=1  同步/重启后不自动迁移；用于 8000/8002 分步升级后单独执行 migrate
#   BASE_IMAGE=...  覆盖 API 镜像基础镜像源（默认 docker.1ms.run/library/python:3.12-slim）
#
# 线上架构：
#   8000  cono_web      老版 Django（容器，代码 bind mount）
#   8001  cono_web_new  Nginx：静态前端 + /api/ 反代到 127.0.0.1:8002
#   8002  cono_api      新版 DRF 后端（Gunicorn，工作目录 /app/api）
# 数据库默认连 192.168.1.201:3306；连接参数在 deploy/db.env，
# 201 故障时用 deploy/db-failover.sh promote 切到 NAS 从库。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOST="cono-nas"
DEST="/volume1/docker/cono_app"
DOCKER="/var/packages/ContainerManager/target/usr/bin/docker"
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 \
  -o ControlMaster=no -o ControlPath=none -o StrictHostKeyChecking=accept-new)

# 数据库连接默认值放在 deploy/db.env；DB_HOST/DB_PORT 可以在命令行临时覆盖。
DB_ENV_FILE="${DB_ENV_FILE:-$ROOT/deploy/db.env}"
_saved_db_host="${DB_HOST:-}"
_saved_db_port="${DB_PORT:-}"
if [ -f "$DB_ENV_FILE" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$DB_ENV_FILE"
  set +a
fi
DB_HOST="${DB_HOST:-192.168.1.201}"
DB_PORT="${DB_PORT:-3306}"
DB_NAME="${DB_NAME:-cono}"
DB_USER="${DB_USER:-cono}"
DB_PASSWORD="${DB_PASSWORD:-cono2024}"
SKIP_MIGRATE="${SKIP_MIGRATE:-0}"

# 数据库管理页切换主备库后会改写 NAS 上的 deploy/db.env。默认以远端为准，
# 避免下次部署用 Mac 上的旧值把应用切回已故障的 201；要强制推送本地配置时设
# DB_ENV_PUSH=1。
case "${1:-}" in
  old|new|vue|announce|all|migrate) _read_remote_db_env=1 ;;
  *) _read_remote_db_env=0 ;;
esac
if [ "$_read_remote_db_env" = "1" ] && [ "${DB_ENV_PUSH:-0}" != "1" ]; then
  _remote_db_env=$(ssh "${SSH_OPTS[@]}" "$HOST" "cat '$DEST/deploy/db.env' 2>/dev/null" || true)
  if [ -n "$_remote_db_env" ]; then
    _remote_db_tmp=$(mktemp)
    printf '%s\n' "$_remote_db_env" > "$_remote_db_tmp"
    set -a
    # shellcheck disable=SC1090
    . "$_remote_db_tmp"
    set +a
    rm -f "$_remote_db_tmp"
  fi
fi
[ -n "$_saved_db_host" ] && DB_HOST="$_saved_db_host"
[ -n "$_saved_db_port" ] && DB_PORT="$_saved_db_port"
unset _saved_db_host _saved_db_port

# NAS 上的 /usr/bin/rsync 是群晖 setuid 特制版，不支持 --server 模式
# （报 "rsync service is no running"），所以统一用 tar over ssh。
# tar 解包只覆盖同名文件、从不删除，因此本地删掉的文件会一直留在 NAS 上，
# 同步后再对比两端文件清单删掉远端独有的（prune_remote）。

# 不参与同步与比对：依赖、缓存，以及 NAS 上的独立挂载（media/backups）
# 合同扫描件只保留在 NAS（media 卷与 /volume1/docker/cono_app/合同电子版），
# 本地仓库不再保存，也不参与 prune，避免同步时把 NAS 上的副本删掉。
EXCLUDES=(
  --exclude='.git' --exclude='.venv' --exclude='node_modules' --exclude='__pycache__'
  --exclude='*.pyc' --exclude='.DS_Store' --exclude='._*' --exclude='.idea'
  --exclude='.vscode' --exclude='.chrome-profile' --exclude='.vite'
  --exclude='db.sqlite3' --exclude='local_cono.sqlite3'
  --exclude='media' --exclude='staticfiles' --exclude='backups' --exclude='frontend/dist'
  --exclude='合同电子版' --exclude='deploy/db.env'
)

PRUNE_FIND=(
  -type f
  -not -path './.git/*' -not -path './api/.venv/*' -not -path './frontend/node_modules/*'
  -not -path '*/__pycache__/*' -not -path './media/*' -not -path './backups/*'
  -not -path './staticfiles/*' -not -path './frontend/dist/*' -not -path './合同电子版/*'
  -not -path './.idea/*' -not -path './.vscode/*' -not -path './.chrome-profile/*'
  -not -path './.vite/*' -not -path './deploy/db.env'
  -not -name '*.pyc' -not -name '.DS_Store' -not -name '._*'
  -not -name 'db.sqlite3' -not -name 'local_cono.sqlite3'
)

# ── 助手 ──────────────────────────────────────────────────────
nas() { ssh "${SSH_OPTS[@]}" "$HOST" "$@"; }

# 在 NAS 上以 root 跑 docker
dkr() { nas "sudo -n $DOCKER $*"; }

# 读取容器环境变量，用于判断数据库地址是否变化。
container_env() {
  local name="$1" key="$2"
  dkr "inspect -f '{{range .Config.Env}}{{println .}}{{end}}' $name 2>/dev/null" \
    | tr -d '\r' | sed -n "s/^${key}=//p" | head -1 || true
}

die() { echo "!! $*" >&2; exit 1; }

# macOS 只有 md5，Linux 只有 md5sum
hash_of() {
  if command -v md5sum >/dev/null 2>&1; then md5sum "$1" | awk '{print $1}'; else md5 -q "$1"; fi
}

hash_stdin() {
  if command -v md5sum >/dev/null 2>&1; then md5sum | awk '{print $1}'; else md5 -q; fi
}

# macOS bsdtar 会把 com.apple.provenance 等扩展属性写成 pax 头，NAS 解包时逐文件打印
# 「Ignoring unknown extended header keyword ...」。文件本身不受影响，但输出很吵。
# bsdtar 支持 --no-mac-metadata；部分 GNU tar 支持 --no-xattrs；都不支持时由远端过滤。
TAR_MAC_OPT=""
if tar --no-mac-metadata -cf /dev/null --files-from /dev/null >/dev/null 2>&1; then
  TAR_MAC_OPT="--no-mac-metadata"
elif tar --no-xattrs -cf /dev/null --files-from /dev/null >/dev/null 2>&1; then
  TAR_MAC_OPT="--no-xattrs"
fi

# 远端 tar 读到 macOS 扩展属性时，每个文件都会打印一行
# 「tar: Ignoring unknown extended header keyword ...」。只过滤这一类提示，
# 其它 tar 错误照常输出。
filter_tar_noise() {
  local line
  while IFS= read -r line; do
    case "$line" in
      "tar: Ignoring unknown extended header keyword"*) ;;
      *) printf '%s\n' "$line" >&2 ;;
    esac
  done
}

# 生成与 EXCLUDES 一致的待同步文件清单。tar 和进度条共用这份清单，
# 避免 find 统计数量与 tar 实际归档数量不一致。
sync_file_list() {
  ( cd "$ROOT" && find . \
      \( -name .git -o -name .venv -o -name node_modules -o -name __pycache__ \
         -o -name .idea -o -name .vscode -o -name .chrome-profile -o -name .vite \
         -o -name media -o -name staticfiles -o -name backups -o -name 合同电子版 \
         -o -path './frontend/dist' -o -path './deploy/db.env' \) -prune -o \
      \( -type f -o -type l \) \
      ! -name '*.pyc' ! -name '.DS_Store' ! -name '._*' \
      ! -name 'db.sqlite3' ! -name 'local_cono.sqlite3' -print )
}

count_sync_files() {
  wc -l < "$1" | tr -d ' '
}

# 读取 tar -v 的文件名，按总数画进度条；目录和 tar 提示不计入。
tar_progress() {
  local label="$1" total="$2" current=0 last_pct=-1 line pct filled empty
  [ "$total" -gt 0 ] 2>/dev/null || total=1
  while IFS= read -r line; do
    case "$line" in
      "tar: Ignoring unknown extended header keyword"*) continue ;;
      tar:*) printf '\r%s\n' "$line" >&2; continue ;;
      ''|.|./|*/) continue ;;
    esac
    current=$((current + 1))
    [ -t 2 ] || continue
    pct=$((current * 100 / total))
    [ "$pct" -gt 100 ] && pct=100
    [ "$pct" = "$last_pct" ] && continue
    last_pct=$pct
    filled=$((pct * 24 / 100))
    empty=$((24 - filled))
    printf '\r    %s [%s%s] %3d%% (%d/%d)' \
      "$label" \
      "$(printf '%*s' "$filled" '' | tr ' ' '#')" \
      "$(printf '%*s' "$empty" '')" \
      "$pct" "$current" "$total" >&2
  done
  if [ -t 2 ]; then
    [ "$current" -lt "$total" ] && current="$total"
    printf '\r    %s [%s] 100%% (%d/%d)\n' \
      "$label" "$(printf '%*s' 24 '' | tr ' ' '#')" \
      "$current" "$total" >&2
  fi
}

# ── 同步主体 ──────────────────────────────────────────────────
# 打包仓库并解到 NAS 上的 $DEST。原地覆盖，不换 inode：
# nginx 容器的 html 是 bind mount，目录被 mv 换成新 inode 会让容器 403。
sync_repo() {
  local total list
  list=$(mktemp)
  sync_file_list > "$list"
  total=$(count_sync_files "$list")
  echo "==> 整仓同步到 $HOST:$DEST ...（$total 个文件）"
  COPYFILE_DISABLE=1 tar $TAR_MAC_OPT -czvf - -C "$ROOT" -T "$list" \
    2> >(tar_progress "整仓同步" "$total" >&2) \
    | nas "mkdir -p $DEST && tar -xzf - -C $DEST" 2> >(filter_tar_noise >&2)
  rm -f "$list"

  if [ "${DB_ENV_PUSH:-0}" = "1" ] || ! nas "test -f '$DEST/deploy/db.env'"; then
    nas "mkdir -p '$DEST/deploy' && cat > '$DEST/deploy/db.env'" < "$DB_ENV_FILE"
    echo "    已推送本地 deploy/db.env"
  else
    echo "    保留 NAS 上的 deploy/db.env（DB_ENV_PUSH=1 可强制覆盖）"
  fi

  if [ "${PRUNE:-1}" = "0" ]; then
    echo "    (PRUNE=0，保留远端多余文件)"
    return 0
  fi
  prune_remote
}

# 删除远端独有的文件，让 NAS 与本地保持一致。
# 任何一步异常都直接放弃删除——留下多余文件远比误删线上数据安全。
prune_remote() {
  local tmp_local tmp_remote tmp_del remote_find e
  tmp_local=$(mktemp); tmp_remote=$(mktemp); tmp_del=$(mktemp)

  if ! ( cd "$ROOT" && find . "${PRUNE_FIND[@]}" ) | LC_ALL=C sort > "$tmp_local" \
      || [ ! -s "$tmp_local" ]; then
    rm -f "$tmp_local" "$tmp_remote" "$tmp_del"
    echo "!! 无法生成本地文件清单，跳过删除步骤"
    return 0
  fi

  # 远端执行同一个 find 表达式，逐项加单引号以免 * 被远端 shell 展开
  remote_find=""
  for e in "${PRUNE_FIND[@]}"; do remote_find+=" '$e'"; done

  if ! nas "cd '$DEST' && find . $remote_find" 2>/dev/null | LC_ALL=C sort > "$tmp_remote" \
      || [ ! -s "$tmp_remote" ]; then
    rm -f "$tmp_local" "$tmp_remote" "$tmp_del"
    echo "!! 无法获取远端文件清单（$DEST 可能不存在），跳过删除步骤"
    return 0
  fi

  LC_ALL=C comm -13 "$tmp_local" "$tmp_remote" > "$tmp_del"
  rm -f "$tmp_local" "$tmp_remote"

  if [ ! -s "$tmp_del" ]; then
    rm -f "$tmp_del"
    echo "    远端无多余文件"
    return 0
  fi

  echo "==> 清理远端多余文件 $(wc -l < "$tmp_del" | tr -d ' ') 个 ..."
  sed 's|^\./||' "$tmp_del" | head -10 | sed 's/^/      /'
  if [ "$(wc -l < "$tmp_del")" -gt 10 ]; then
    echo "      ..."
  fi

  if [ "${DRY_RUN:-}" = "1" ]; then
    rm -f "$tmp_del"
    echo "    (DRY_RUN=1，未实际删除)"
    return 0
  fi

  # 清单走 stdin 逐行 rm；文件名不拼进命令，避免引号与空格问题
  if ! nas "cd '$DEST' && while IFS= read -r f; do rm -f -- \"\$f\"; done" < "$tmp_del"; then
    rm -f "$tmp_del"
    echo "!! 删除远端文件失败"
    return 0
  fi
  rm -f "$tmp_del"

  # 删空的目录一并清掉；受保护目录即使为空也不动
  nas "cd '$DEST' && find . -mindepth 1 -type d -empty \
      -not -path './media*' -not -path './backups*' -not -path './staticfiles*' \
      -not -path './frontend/dist*' -not -path './api/.venv*' \
      -not -path './frontend/node_modules*' -not -path './.git*' \
      -delete 2>/dev/null || true"
}

# 老版容器数据库地址变化时，仅 restart 不会更新环境变量，必须用 compose 重建。
ensure_old_web_container() {
  local host port secret hosts django_secret cmd
  host=$(container_env cono_web DJANGO_DB_HOST)
  port=$(container_env cono_web DJANGO_DB_PORT)
  secret=$(container_env cono_web CONO_SECRET_KEY)
  hosts=$(container_env cono_web DJANGO_ALLOWED_HOSTS)
  django_secret=$(container_env cono_web DJANGO_SECRET_KEY)
  cmd=$(dkr "inspect -f '{{join .Config.Cmd \" \"}}' cono_web 2>/dev/null" || true)
  if [ "$host" = "$DB_HOST" ] && [ "$port" = "$DB_PORT" ] \
      && [ "$secret" = "nas-cono-secret-box-2026" ] \
      && [ -n "$hosts" ] && [ "$hosts" != "*" ] \
      && [ -n "$django_secret" ] && [ "${django_secret#django-insecure-}" = "$django_secret" ] \
      && [[ "$cmd" == *"gunicorn"* ]]; then
    dkr "restart cono_web"
    return
  fi

  if [ "$host" = "$DB_HOST" ] && [ "$port" = "$DB_PORT" ]; then
    echo "==> [old] 生产环境变量或启动命令无效，重建 cono_web ..."
  else
    echo "==> [old] 数据库地址变化（${host:-默认}:${port:-默认} → ${DB_HOST}:${DB_PORT}），重建 cono_web ..."
  fi
  nas "cd '$DEST' && sudo -n $DOCKER compose \
      --env-file deploy/db.env -f docker-compose.yml up -d --force-recreate web"
  sleep 2
}

# ── 老版 ──────────────────────────────────────────────────────
sync_old() {
  echo "==> [old] 上传老版代码 ..."
  # 老版代码以 bind mount 挂载进容器，无需重建镜像，上传后重启即可生效
  sync_repo

  ensure_old_web_container

  # 必须在容器重建后检查：重启中的旧容器 exec 会失败，容易误判为依赖齐全
  echo "==> [old] 检查容器内依赖 ..."
  local missing
  missing=$(dkr "exec cono_web python -c \"
import importlib.util as u
need = ['xlrd', 'pandas', 'openpyxl', 'django', 'cryptography']
print(' '.join(m for m in need if u.find_spec(m) is None))
\"" 2>/dev/null || true)
  if [ -n "$missing" ]; then
    echo "==> [old] 容器缺少依赖: ${missing}，正在安装 ..."
    dkr "exec cono_web pip install --no-cache-dir $missing"
  else
    echo "==> [old] 依赖齐全"
  fi

  if [ "$SKIP_MIGRATE" = "1" ]; then
    echo "==> [old] 跳过数据库迁移（SKIP_MIGRATE=1）"
  else
    echo "==> [old] 执行数据库迁移 ..."
    dkr "exec cono_web python manage.py migrate --noinput 2>&1 | tail -3"
  fi

  echo "==> [old] 收集静态文件 ..."
  dkr "exec cono_web python manage.py collectstatic --noinput 2>&1 | tail -2"

  ensure_old_backup_container

  echo "==> [old] 校验 ..."
  sleep 6
  dkr "exec cono_web python -c 'import xlrd; print(\"    xlrd\", xlrd.__version__)'"
  curl -s -o /dev/null -w "    老版站点: %{http_code}  (期望 200)\n" --max-time 15 http://192.168.1.202:8000/login/
  echo "==> [old] 完成，刷新 http://192.168.1.202:8000 即可。"
}

# 老版备份容器：每天 01:00 由 cono_backup 每 5 分钟检查一次，到点且当天未备份才执行
ensure_old_backup_container() {
  local host port hosts
  if nas "sudo -n $DOCKER ps -a --format '{{.Names}}' | grep -qx cono_backup"; then
    host=$(container_env cono_backup DJANGO_DB_HOST)
    port=$(container_env cono_backup DJANGO_DB_PORT)
    hosts=$(container_env cono_backup DJANGO_ALLOWED_HOSTS)
    if [ "$host" = "$DB_HOST" ] && [ "$port" = "$DB_PORT" ] \
        && [ -n "$hosts" ]; then
      echo "==> [old] cono_backup 已存在"
      return
    fi
    echo "==> [old] cono_backup 数据库地址或环境变量变化，重建 ..."
    dkr "rm -f cono_backup >/dev/null 2>&1 || true"
  fi
  echo "==> [old] 创建定时备份容器 cono_backup ..."
  dkr "run -d --name cono_backup \
      --restart unless-stopped --network host \
      -e DJANGO_SECRET_KEY=nas-cono-deploy-key-2026 -e DJANGO_DEBUG=false \
      -e CONO_SECRET_KEY=nas-cono-secret-box-2026 \
      -e DJANGO_ALLOWED_HOSTS=192.168.1.202,localhost,127.0.0.1 \
      -e DJANGO_DB_NAME='$DB_NAME' -e DJANGO_DB_USER='$DB_USER' -e DJANGO_DB_PASSWORD='$DB_PASSWORD' \
      -e DJANGO_DB_HOST='$DB_HOST' -e DJANGO_DB_PORT='$DB_PORT' \
      -v /volume1/docker/cono_app:/app \
      -v /volume1/docker/cono_backups:/app/backups \
      cono_web sh -c 'while true; do python manage.py backup_database --if-due; sleep 300; done'"
}

# ── 新版 ──────────────────────────────────────────────────────
sync_new() {
  echo "==> [new] 1/8 重新构建前端 ..."
  command -v npm >/dev/null 2>&1 || die "找不到 npm，请先安装 Node.js 18+"
  [ -d "$ROOT/frontend/node_modules" ] || die "前端依赖未安装：cd $ROOT/frontend && npm install"
  ( cd "$ROOT/frontend" && npm run build )

  echo "==> [new] 2/8 整仓同步 ..."
  # 新版后端依赖仓库根目录的 cono/（复用老版模型）和 cono_new/settings.py
  # （CONO_PERMISSION / CONO_MENU），所以必须整仓同步，不能只传 api/。
  sync_repo

  echo "==> [new] 3/8 同步前端产物（原地覆盖 + 清理旧 hash 文件）..."
  nas "mkdir -p $DEST/frontend/dist"
  local dist_total
  dist_total=$( cd "$ROOT/frontend/dist" && find . -type f -print \
    | wc -l | tr -d ' ' )
  COPYFILE_DISABLE=1 tar $TAR_MAC_OPT -czvf - -C "$ROOT/frontend/dist" . \
    2> >(tar_progress "前端产物" "$dist_total" >&2) \
    | nas "tar -xzf - -C $DEST/frontend/dist" 2> >(filter_tar_noise >&2)

  local tmp_remote tmp_local tmp_del
  tmp_remote=$(mktemp); tmp_local=$(mktemp); tmp_del=$(mktemp)
  nas "cd $DEST/frontend/dist && find . -type f" | sed 's|^\./||' | LC_ALL=C sort > "$tmp_remote"
  ( cd "$ROOT/frontend/dist" && find . -type f | sed 's|^\./||' | LC_ALL=C sort ) > "$tmp_local"
  LC_ALL=C comm -23 "$tmp_remote" "$tmp_local" > "$tmp_del"
  if [ -s "$tmp_del" ]; then
    { echo "cd '$DEST/frontend/dist'"; sed 's|^|rm -f -- "|; s|$|"|' "$tmp_del"; } | nas "bash -s"
    echo "    清理旧文件 $(wc -l < "$tmp_del" | tr -d ' ') 个"
  fi
  rm -f "$tmp_remote" "$tmp_local" "$tmp_del"

  echo "==> [new] 4/8 同步 API 镜像（依赖未变则跳过重建）..."
  # API 代码是 bind mount（-v /volume1/docker/cono_app:/app），运行时用的不是镜像里的
  # COPY 内容；镜像只负责 Python 依赖与系统库。因此只有 Dockerfile / requirements /
  # 基础镜像变化时才重建，避免每次部署都重装 pandas/numpy 甚至重拉基础镜像。
  local deps_hash image_label build_arg base_image
  base_image="${BASE_IMAGE:-docker.1ms.run/library/python:3.12-slim}"
  deps_hash=$( { cat "$ROOT/api/Dockerfile" "$ROOT/api/.dockerignore" "$ROOT/api/requirements.txt"; \
      printf '%s' "$base_image"; } | hash_stdin )
  image_label=$(dkr "inspect -f '{{index .Config.Labels \"cono.deps\"}}' cono_api:latest" 2>/dev/null || true)

  if [ "$image_label" = "$deps_hash" ]; then
    echo "    依赖未变，复用现有镜像（跳过 docker build）"
  else
    build_arg="--label cono.deps=$deps_hash"
    if [ -n "${BASE_IMAGE:-}" ]; then
      build_arg="$build_arg --build-arg BASE_IMAGE=$BASE_IMAGE"
    fi
    if [ -n "${PIP_INDEX_URL:-}" ]; then
      build_arg="$build_arg --build-arg PIP_INDEX_URL=$PIP_INDEX_URL"
    fi
    # 直接流式输出构建进度，长时间构建时不再看起来像卡死。
    if nas "cd $DEST/api && sudo -n $DOCKER build $build_arg -t cono_api:latest ."; then
      echo "    镜像已更新"
    else
      echo "!! 镜像构建失败，容器保持原状"
      exit 1
    fi
  fi

  echo "==> [new] 5/8 重建 API 容器 ..."
  # 项目资料目录必须用 NFS 卷：Docker bind mount 的写入不会触发 Synology Drive 的
  # Advanced Inotify，Drive 客户端看不到网站上传/改名/删除的变化。
  local tracking_mount
  if [ "${CONO_PROJECT_TRACKING_MODE:-nfs}" = "bind" ]; then
    tracking_mount="/volume1/CompanyFiles/项目跟踪表:/app/media/project_tracking"
    echo "    !! 使用 bind mount：网站写入不会触发 Synology Drive 同步"
  else
    local nfs_addr="${CONO_NFS_ADDR:-192.168.1.202}"
    local created_volume=0
    if dkr "volume inspect cono_project_tracking >/dev/null 2>&1"; then
      local vol_opts
      vol_opts=$(dkr "volume inspect -f '{{ index .Options \"o\" }}' cono_project_tracking" 2>/dev/null || true)
      if [ -n "$vol_opts" ] && ! printf '%s' "$vol_opts" | grep -q "addr=$nfs_addr"; then
        echo "    现有 NFS 卷地址不是 ${nfs_addr}，重建 ..."
        dkr "volume rm cono_project_tracking >/dev/null 2>&1 || true"
      fi
    fi
    if ! dkr "volume inspect cono_project_tracking >/dev/null 2>&1"; then
      echo "    创建 NFS 卷 cono_project_tracking（addr=${nfs_addr}）..."
      dkr "volume create --driver local \
          -o type=nfs \
          -o o=addr=$nfs_addr,rw,nfsvers=4 \
          -o device=:/volume1/CompanyFiles/项目跟踪表 \
          cono_project_tracking" >/dev/null \
        || die "NFS 卷创建失败：请先在 DSM 启用 NFS，并给 CompanyFiles 共享文件夹添加 $nfs_addr 读写权限"
      created_volume=1
    fi
    local nfs_test
    if ! nfs_test=$(dkr "run --rm -v cono_project_tracking:/mnt cono_api:latest \
        sh -c 'touch /mnt/.cono_write_test && rm -f /mnt/.cono_write_test'" 2>&1); then
      echo "$nfs_test" | tail -20
      if [ "$created_volume" = 1 ]; then
        dkr "volume rm cono_project_tracking >/dev/null 2>&1 || true"
      fi
      die "NFS 卷挂载/写入失败（addr=${nfs_addr}）：连接被拒绝通常是 NFS 服务未启用或未监听该地址。请确认 DSM 已启用 NFS，且 CompanyFiles 的 NFS 权限包含 ${nfs_addr}，读写、Squash 无映射；如果卷是之前用 127.0.0.1 建的，先 sudo docker volume rm cono_project_tracking 再重试"
    fi
    tracking_mount="cono_project_tracking:/app/media/project_tracking"
  fi
  # restart 不会切换到新镜像，必须 rm + run；-w /app/api 让 cono_api 包可导入
  dkr "rm -f cono_api >/dev/null 2>&1 || true"
  dkr "run -d --name cono_api --restart unless-stopped --network host \
      -w /app/api \
      -e DJANGO_SECRET_KEY=nas-cono-new-api-key-2026 \
      -e LEGACY_SECRET_KEY=nas-cono-deploy-key-2026 \
      -e CONO_SECRET_KEY=nas-cono-secret-box-2026 \
      -e DJANGO_DEBUG=false -e USE_MYSQL=1 \
      -e DJANGO_ALLOWED_HOSTS=192.168.1.202,localhost,127.0.0.1 \
      -e CONO_MEDIA_X_ACCEL_PREFIX=/_protected_media/ \
      -e DJANGO_DB_NAME='$DB_NAME' -e DJANGO_DB_USER='$DB_USER' -e DJANGO_DB_PASSWORD='$DB_PASSWORD' \
      -e DJANGO_DB_HOST='$DB_HOST' -e DJANGO_DB_PORT='$DB_PORT' \
      -e CONO_PROJECT_FILES_ROOT=/app/media/project_tracking \
      -v /volume1/docker/cono_app:/app \
      -v /volume1/docker/cono_media:/app/media \
      -v /volume1/docker/cono_backups:/app/backups \
      -v $tracking_mount \
      cono_api:latest gunicorn cono_api.wsgi:application --bind 0.0.0.0:8002 --workers 2 --timeout 600 >/dev/null"
  dkr "ps --filter name=cono_api --format '    {{.Names}}  {{.Status}}'"

  if [ "$SKIP_MIGRATE" = "1" ]; then
    echo "==> [new] 6/8 跳过数据库迁移（SKIP_MIGRATE=1）"
  else
    echo "==> [new] 6/8 执行数据库迁移 ..."
    # 容器重建后新代码已生效，但表结构还没跟上，少了这步新增迁移对应的页面会 500。
    # 走 cono_api（工作目录 /app/api，PyMySQL），与备份命令同一条路径。
    dkr "exec cono_api python manage.py migrate --noinput 2>&1 | tail -5"
  fi

  if dkr "exec cono_web_new nginx -t >/dev/null 2>&1"; then
    dkr "exec cono_web_new nginx -s reload >/dev/null 2>&1" || true
    local body_limit
    body_limit=$(dkr "exec cono_web_new nginx -T" 2>/dev/null \
      | grep -o 'client_max_body_size [0-9]*[kKmM];' | sort -u || true)
    # 单文件 bind mount 在文件被替换后仍指向旧 inode，reload 读到的还是旧配置；
    # 重启容器会重新解析挂载点。只在生效值不对时重启，避免每次部署都断连接。
    if ! printf '%s\n' "$body_limit" | grep -qx 'client_max_body_size 110m;'; then
      echo "    当前 Nginx body 限制 ${body_limit:-未知}，重启 cono_web_new 刷新挂载配置 ..."
      dkr "restart cono_web_new" >/dev/null 2>&1 || true
      sleep 3
      body_limit=$(dkr "exec cono_web_new nginx -T" 2>/dev/null \
        | grep -o 'client_max_body_size [0-9]*[kKmM];' | sort -u || true)
    fi
    echo "    Nginx 已重载，client_max_body_size: ${body_limit:-未读取到}"
    if ! printf '%s\n' "$body_limit" | grep -qx 'client_max_body_size 110m;'; then
      echo "!! 警告：Nginx 生效的 client_max_body_size 不是 110m，大附件上传仍会被 413 拒绝"
      echo "!! 请确认已同步 deploy/nginx-new.conf，并检查是否有前置反向代理限制请求体大小"
    fi
  else
    echo "!! Nginx 配置校验失败，未重载："
    dkr "exec cono_web_new nginx -t" 2>&1 | tail -5
  fi

  ensure_new_backup_container
  ensure_new_project_scan_container "$tracking_mount"

  echo "==> [new] 7/8 更新 App 下载公告 ..."
  # 命令是原地更新：安装包没变只刷新正文，不会重复创建；有变化才替换附件并清空已读。
  if ! dkr "exec cono_api python manage.py publish_app_release_announcement"; then
    echo "!! 公告更新失败；可稍后手动执行："
    echo "   docker exec cono_api python manage.py publish_app_release_announcement"
  fi

  echo "==> [new] 8/8 校验 ..."
  verify_new
}

verify_new() {
  local page="" api="" old=""
  for _ in $(seq 1 10); do
    page=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://192.168.1.202:8001/ || true)
    api=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://192.168.1.202:8001/api/ || true)
    [ "$page" = "200" ] && [ "$api" = "401" ] && break
    sleep 3
  done
  old=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://192.168.1.202:8000/login/ || true)

  # /api/ 返回 401 只能说明服务活着，表缺失时照样 401，所以直接查未执行迁移数
  local pending
  pending=$(dkr "exec cono_api python manage.py showmigrations cono --plan 2>/dev/null | grep -c '\\[ \\]' || true")

  echo "    数据库   : $DB_HOST:$DB_PORT"
  echo "    新版前端 : $page   (期望 200)"
  echo "    新版 API : $api   (期望 401，代表服务已响应未认证请求)"
  echo "    老版系统 : $old   (期望 200)"
  echo "    待执行迁移: ${pending:-?}   (期望 0)"

  [ "$page" = "200" ] || { echo "!! 新版前端异常"; exit 1; }
  [ "$api" = "401" ] || { echo "!! 新版 API 异常"; exit 1; }
  [ "$old" = "200" ] || { echo "!! 老版系统异常"; exit 1; }
  [ "$pending" = "0" ] || { echo "!! 还有未执行的数据库迁移"; exit 1; }
  echo "==> [new] 完成: http://192.168.1.202:8001/"
}

# 新版备份容器：每天 01:00，保留 60 天
# 必须走 api/manage.py（cono_api.settings 用 PyMySQL 充当 MySQLdb）；cono_api 镜像里
# 没有 mysqlclient，跑根目录 manage.py（cono_new.settings）会直接 ImproperlyConfigured。
ensure_new_backup_container() {
  local backup_cmd backup_state running image_id latest_image host port reason
  backup_cmd=$(dkr "inspect -f '{{join .Config.Cmd \" \"}}' cono_backup 2>/dev/null" || true)
  backup_state=$(dkr "inspect -f '{{.State.Running}}|{{.Image}}' cono_backup 2>/dev/null" || true)
  latest_image=$(dkr "inspect -f '{{.Id}}' cono_api:latest 2>/dev/null" || true)
  running="${backup_state%%|*}"
  image_id="${backup_state#*|}"

  if [ -n "$backup_cmd" ]; then
    reason=""
    # 早期部署创建的 cono_backup 用的是旧命令，会静默失败，检测到不一致就重建
    if [[ "$backup_cmd" != *"api/manage.py"* ]] || [[ "$backup_cmd" != *"--verbose"* ]]; then
      reason="命令已过期"
    elif [ "$running" != "true" ]; then
      reason="容器未运行"
    elif [ -n "$latest_image" ] && [ "$image_id" != "$latest_image" ]; then
      reason="API 镜像已更新"
    else
      host=$(container_env cono_backup DJANGO_DB_HOST)
      port=$(container_env cono_backup DJANGO_DB_PORT)
      if [ "$host" != "$DB_HOST" ] || [ "$port" != "$DB_PORT" ]; then
        reason="数据库地址变化"
      fi
    fi
    if [ -z "$reason" ]; then
      echo "==> [new] cono_backup 已存在且运行中"
      return
    fi
    echo "==> [new] cono_backup ${reason}，重建 ..."
    dkr "rm -f cono_backup >/dev/null 2>&1 || true"
  fi

  echo "==> [new] 创建定时备份容器 cono_backup ..."
  dkr "run -d --name cono_backup --restart unless-stopped --network host \
      -e DJANGO_DB_NAME='$DB_NAME' -e DJANGO_DB_USER='$DB_USER' -e DJANGO_DB_PASSWORD='$DB_PASSWORD' \
      -e DJANGO_DB_HOST='$DB_HOST' -e DJANGO_DB_PORT='$DB_PORT' \
      -v /volume1/docker/cono_app:/app \
      -v /volume1/docker/cono_backups:/app/backups \
      cono_api:latest sh -c 'while true; do python api/manage.py backup_database --if-due --retention-days 60 --verbose; sleep 300; done'"
  sleep 2
  dkr "ps --filter name=cono_backup --format '    {{.Names}}  {{.Status}}'" || true
  dkr "logs --tail 5 cono_backup" || true
}

# 新版项目资料扫描容器：默认每天 02:00-06:00 空闲窗口全量扫描一次。
# 扫描结果写入 /app/backups/project_scan_state.json，容器每 10 分钟检查一次是否到点。
ensure_new_project_scan_container() {
  local tracking_mount="$1"
  local scan_cmd scan_state running image_id latest_image reason scan_hour scan_window
  scan_cmd=$(dkr "inspect -f '{{join .Config.Cmd \" \"}}' cono_project_scan 2>/dev/null" || true)
  scan_state=$(dkr "inspect -f '{{.State.Running}}|{{.Image}}' cono_project_scan 2>/dev/null" || true)
  latest_image=$(dkr "inspect -f '{{.Id}}' cono_api:latest 2>/dev/null" || true)
  running="${scan_state%%|*}"
  image_id="${scan_state#*|}"

  if [ -n "$scan_cmd" ]; then
    reason=""
    if [[ "$scan_cmd" != *"api/manage.py"* ]] || [[ "$scan_cmd" != *"scan_project_files"* ]]; then
      reason="命令已过期"
    elif [ "$running" != "true" ]; then
      reason="容器未运行"
    elif [ -n "$latest_image" ] && [ "$image_id" != "$latest_image" ]; then
      reason="API 镜像已更新"
    elif [ -z "$(container_env cono_project_scan CONO_SECRET_KEY)" ] \
        || [ -z "$(container_env cono_project_scan DJANGO_ALLOWED_HOSTS)" ]; then
      reason="环境变量缺失"
    fi
    if [ -z "$reason" ]; then
      echo "==> [new] cono_project_scan 已存在且运行中"
      return
    fi
    echo "==> [new] cono_project_scan ${reason}，重建 ..."
    dkr "rm -f cono_project_scan >/dev/null 2>&1 || true"
  fi

  scan_hour="${PROJECT_SCAN_HOUR:-2}"
  scan_window="${PROJECT_SCAN_WINDOW_HOURS:-4}"
  echo "==> [new] 创建项目资料定时扫描容器 cono_project_scan ..."
  dkr "run -d --name cono_project_scan --restart unless-stopped --network host \
      -e DJANGO_SECRET_KEY=nas-cono-new-api-key-2026 \
      -e CONO_SECRET_KEY=nas-cono-secret-box-2026 \
      -e DJANGO_DEBUG=false -e USE_MYSQL=1 \
      -e DJANGO_ALLOWED_HOSTS=192.168.1.202,localhost,127.0.0.1 \
      -e DJANGO_DB_NAME='$DB_NAME' -e DJANGO_DB_USER='$DB_USER' -e DJANGO_DB_PASSWORD='$DB_PASSWORD' \
      -e DJANGO_DB_HOST='$DB_HOST' -e DJANGO_DB_PORT='$DB_PORT' \
      -e CONO_PROJECT_FILES_ROOT=/app/media/project_tracking \
      -e CONO_PROJECT_SCAN_HOUR='$scan_hour' \
      -e CONO_PROJECT_SCAN_WINDOW_HOURS='$scan_window' \
      -e CONO_PROJECT_SCAN_STATE=/app/backups/project_scan_state.json \
      -v /volume1/docker/cono_app:/app \
      -v /volume1/docker/cono_media:/app/media \
      -v /volume1/docker/cono_backups:/app/backups \
      -v $tracking_mount \
      cono_api:latest sh -c 'while true; do python api/manage.py scan_project_files --if-due --verbose; sleep 600; done'"
  sleep 2
  dkr "ps --filter name=cono_project_scan --format '    {{.Names}}  {{.Status}}'" || true
  dkr "logs --tail 5 cono_project_scan" || true
}

# ── 只同步前端产物 ────────────────────────────────────────────
# 按文件内容 hash 比对，只传变化的 assets，适合改一个组件后快速上线。
sync_vue() {
  local assets="$DEST/frontend/dist/assets"
  local tmp_local tmp_remote
  tmp_local=$(mktemp); tmp_remote=$(mktemp)

  if [ -z "${1:-}" ] && [ -z "$(git -C "$ROOT" diff --name-only HEAD -- frontend/src/ frontend/public/ || true)" ]; then
    echo "==> 无 git 变更，请指定要同步的文件"
    exit 1
  fi

  command -v npm >/dev/null 2>&1 || die "找不到 npm，请先安装 Node.js 18+"
  [ -d "$ROOT/frontend/node_modules" ] || die "前端依赖未安装：cd $ROOT/frontend && npm install"

  echo "==> [vue] 重新构建前端 ..."
  ( cd "$ROOT/frontend" && npm run build >/dev/null 2>&1 )

  # index.html 引用本次构建的 hash 资源，必须和 assets 一起同步；
  # public 下的 QQimage 系统头像目录 sync_vue 之前不会同步。
  nas "mkdir -p '$DEST/frontend/dist' '$assets'"
  COPYFILE_DISABLE=1 tar $TAR_MAC_OPT -czf - -C "$ROOT/frontend/dist" index.html QQimage \
    | nas "tar -xzf - -C $DEST/frontend/dist" 2> >(filter_tar_noise >&2)

  local name h
  for f in "$ROOT/frontend/dist/assets/"*; do
    [ -f "$f" ] || continue
    name=$(basename "$f")
    # index.html 等固定名文件由 nginx 直接引用，不参与 hash 比对
    case "$name" in index.html|favicon.svg|icons.svg|logo.png) continue ;; esac
    echo "$(hash_of "$f")  ${name}"
  done | sort > "$tmp_local"

  # 远端统一用 md5sum（群晖是 Linux）
  nas "
    cd '$assets'
    for f in *; do
      [ -f \"\$f\" ] || continue
      case \"\$f\" in index.html|favicon.svg|icons.svg|logo.png) continue ;; esac
      echo \"\$(md5sum \"\$f\" 2>/dev/null | awk '{print \$1}')  \$f\"
    done
  " | sort > "$tmp_remote" 2>/dev/null || true

  # 需要上传的：hash 不同，或本地有而远端没有
  local upload_list=() remote_match
  while read -r line; do
    h="${line%%  *}"
    name="${line#*  }"
    remote_match=$(grep "  ${name}$" "$tmp_remote" 2>/dev/null | head -1 || true)
    if [ -z "$remote_match" ] || [ "${remote_match%%  *}" != "$h" ]; then
      upload_list+=("$name")
    fi
  done < "$tmp_local"

  if [ ${#upload_list[@]} -eq 0 ]; then
    rm -f "$tmp_local" "$tmp_remote"
    echo "==> [vue] 所有资产已是最新，无需同步"
    return 0
  fi

  echo "==> [vue] 需要同步 ${#upload_list[@]} 个变更文件："
  printf '      %s\n' "${upload_list[@]}"
  COPYFILE_DISABLE=1 tar $TAR_MAC_OPT -czvf - -C "$ROOT/frontend/dist/assets" "${upload_list[@]}" \
    2> >(tar_progress "前端资产" "${#upload_list[@]}" >&2) \
    | nas "tar -xzf - -C $assets" 2> >(filter_tar_noise >&2)
  rm -f "$tmp_local" "$tmp_remote"
  echo "==> [vue] 完成。硬刷新浏览器（Cmd/Ctrl+Shift+R）即可看到效果。"
}

sync_announce() {
  echo "==> [announce] 同步安装包与公告命令 ..."
  # 公告命令从 {windows,android,ios}/build 读取最新包；cono_api 的 /app 是 bind mount，
  # sync_repo 后新代码和安装包立即可见，不需要重建镜像。
  sync_repo

  echo "==> [announce] 更新「科诺 App 最新版本下载」公告 ..."
  if ! dkr "exec cono_api python manage.py publish_app_release_announcement"; then
    echo "!! 公告更新失败；请确认 cono_api 在运行，或手动执行："
    echo "   docker exec cono_api python manage.py publish_app_release_announcement"
    exit 1
  fi
  echo "==> [announce] 完成。"
}

usage() {
  cat <<'EOF'
用法: ./deploy/sync.sh <目标>

  old          老版系统（前后端不分离，8000）
  new          新版系统（前后端分离，8001 → API 8002）
  vue [文件]   只同步前端产物（可选指定单个组件）
  announce     只同步安装包并更新「科诺 App 最新版本下载」公告
  all          先 old 再 new
  db-status    查看 NAS 从库复制状态
  db-promote   201 故障时提升 NAS 从库并切换两个应用

环境变量：
  DRY_RUN=1    只打印将要从 NAS 删除的文件，不实际删除
  PRUNE=0      不同步删除，保留 NAS 上多余的文件
  DB_HOST=...  临时覆盖数据库地址（默认读取 NAS 上的 deploy/db.env）
  DB_PORT=...
  DB_ENV_PUSH=1  用本地 deploy/db.env 覆盖 NAS 配置（默认保留 NAS 上的主备切换结果）
  PROJECT_SCAN_HOUR=2          项目资料自动扫描开始小时（默认 2 点）
  PROJECT_SCAN_WINDOW_HOURS=4  空闲窗口长度（默认 4 小时，即 02:00-06:00）

线上架构：
  8000  cono_web          老版 Django（容器，代码 bind mount）
  8001  cono_web_new      Nginx：静态前端 + /api/ 反代到 127.0.0.1:8002
  8002  cono_api          新版 DRF 后端（Gunicorn，工作目录 /app/api）
        cono_project_scan 项目资料定时全量扫描（每 10 分钟检查是否到空闲窗口）
数据库默认 192.168.1.201:3306；NAS 从库 192.168.1.202:3307。
EOF
}

case "${1:-}" in
  old) sync_old ;;
  new) sync_new ;;
  migrate)
    echo "==> 执行数据库迁移 ..."
    dkr "exec cono_api python manage.py migrate --noinput 2>&1 | tail -5"
    dkr "exec cono_web python manage.py migrate --noinput 2>&1 | tail -3"
    ;;
  vue) shift; sync_vue "${1:-}" ;;
  announce) sync_announce ;;
  db-status) exec "$ROOT/deploy/db-failover.sh" status ;;
  db-promote) exec "$ROOT/deploy/db-failover.sh" promote ;;
  all) sync_old; sync_new ;;
  *)
    usage
    exit 1
    ;;
esac
