#!/bin/bash
# 双数据库运维入口：201 主库，NAS MySQL 从库。
#
#   ./deploy/db-failover.sh status       查看复制状态
#   ./deploy/db-failover.sh promote      201 故障时提升 NAS 从库并切换两个应用
#   ./deploy/db-failover.sh switch-app   只切换应用连接（已手动提升数据库时使用）
#
# promote 需要 root 密码，临时传入，不要写进仓库：
#   DB_ROOT_PASSWORD='...' ./deploy/db-failover.sh promote
#
# 复制正常后，NAS 从库应保持只读；提升为主库后会自动改成可写。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
HOST="cono-nas"
DEST="/volume1/docker/cono_app"
DOCKER="/var/packages/ContainerManager/target/usr/bin/docker"
MYSQL_CONTAINER="${MYSQL_CONTAINER:-cono_db_replica}"
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 \
  -o ControlMaster=no -o ControlPath=none -o StrictHostKeyChecking=accept-new)

DB_ENV_FILE="${DB_ENV_FILE:-$ROOT/deploy/db.env}"
if [ -f "$DB_ENV_FILE" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$DB_ENV_FILE"
  set +a
fi

# 数据库管理页可能已经把 NAS 上的 db.env 改成 NAS 主库；运维脚本默认读远端，
# 避免在 Mac 上还拿着旧的 201 配置重复 promote。DB_ENV_USE_REMOTE=0 可禁用。
if [ "${DB_ENV_USE_REMOTE:-1}" = "1" ]; then
  _remote_db_env=$(ssh "${SSH_OPTS[@]}" "$HOST" "cat '$DEST/deploy/db.env' 2>/dev/null" || true)
  if [ -n "$_remote_db_env" ]; then
    _remote_db_tmp=$(mktemp)
    printf '%s\n' "$_remote_db_env" > "$_remote_db_tmp"
    DB_ENV_FILE="$_remote_db_tmp"
    set -a
    # shellcheck disable=SC1090
    . "$_remote_db_tmp"
    set +a
    trap 'rm -f "$_remote_db_tmp"' EXIT
  fi
fi
DB_HOST="${DB_HOST:-192.168.1.201}"
DB_PORT="${DB_PORT:-3306}"
DB_NAME="${DB_NAME:-cono}"
DB_USER="${DB_USER:-cono}"
DB_PASSWORD="${DB_PASSWORD:-cono2024}"
DB_STANDBY_HOST="${DB_STANDBY_HOST:-192.168.1.202}"
DB_STANDBY_PORT="${DB_STANDBY_PORT:-3307}"
DB_NAS_HOST="${DB_NAS_HOST:-$DB_STANDBY_HOST}"
DB_NAS_PORT="${DB_NAS_PORT:-$DB_STANDBY_PORT}"
DB_READ_ONLY="${DB_READ_ONLY:-ON}"
DB_SUPER_READ_ONLY="${DB_SUPER_READ_ONLY:-ON}"

nas() { ssh "${SSH_OPTS[@]}" "$HOST" "$@"; }
dkr() { nas "sudo -n $DOCKER $*"; }
die() { echo "!! $*" >&2; exit 1; }

usage() {
  cat <<'EOF'
用法: ./deploy/db-failover.sh <命令>

  status       查看 NAS 从库复制状态
  promote      提升 NAS 从库为主库，并切换老版、新版和备份容器
  switch-app   只把应用切到 deploy/db.env 当前配置的数据库
  help         显示本帮助

环境变量：
  DB_ROOT_PASSWORD   NAS MySQL root 密码，status/promote 需要
  FORCE=1            跳过确认或复制异常检查（谨慎使用）
  DB_ENV_FILE        指定其他 db.env 文件
  DB_ENV_USE_REMOTE=0  不读取 NAS 上的 db.env，只用本地文件
EOF
}

require_root() {
  [ -n "${DB_ROOT_PASSWORD:-}" ] || die "请先设置 DB_ROOT_PASSWORD，例如：DB_ROOT_PASSWORD='...' $0 $*"
}

mysql_exec() {
  local sql="$1"
  dkr "exec -e MYSQL_PWD='$DB_ROOT_PASSWORD' $MYSQL_CONTAINER mysql -uroot -e \"$sql\""
}

mysql_status() {
  local out
  out=$(mysql_exec "SHOW REPLICA STATUS\G" 2>&1 || true)
  if ! printf '%s' "$out" | grep -q 'Replica_IO_Running:'; then
    printf '%s\n' "$out" | tail -20
    return 1
  fi
  printf '%s\n' "$out" | grep -E \
    'Source_Host:|Source_Port:|Replica_IO_Running:|Replica_SQL_Running:|Seconds_Behind_Source:|Last_Error:'
}

wait_mysql() {
  local i
  for i in $(seq 1 30); do
    if mysql_exec "SELECT 1" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
  done
  die "NAS MySQL 启动超时，请检查 docker logs $MYSQL_CONTAINER"
}

set_kv() {
  local key="$1" value="$2" file="$3"
  if grep -q "^${key}=" "$file" 2>/dev/null; then
    sed -i.bak "s|^${key}=.*|${key}=${value}|" "$file"
  else
    printf '%s=%s\n' "$key" "$value" >> "$file"
  fi
}

update_env() {
  local host="$1" port="$2" read_only="$3" super_read_only="$4"
  local standby_host="$5" standby_port="$6"
  set_kv DB_HOST "$host" "$DB_ENV_FILE"
  set_kv DB_PORT "$port" "$DB_ENV_FILE"
  set_kv DB_READ_ONLY "$read_only" "$DB_ENV_FILE"
  set_kv DB_SUPER_READ_ONLY "$super_read_only" "$DB_ENV_FILE"
  set_kv DB_STANDBY_HOST "$standby_host" "$DB_ENV_FILE"
  set_kv DB_STANDBY_PORT "$standby_port" "$DB_ENV_FILE"
  rm -f "${DB_ENV_FILE}.bak"
  DB_HOST="$host"
  DB_PORT="$port"
  DB_READ_ONLY="$read_only"
  DB_SUPER_READ_ONLY="$super_read_only"
  DB_STANDBY_HOST="$standby_host"
  DB_STANDBY_PORT="$standby_port"
}

sync_env_to_nas() {
  nas "mkdir -p '$DEST/deploy' && cat > '$DEST/deploy/db.env'" < "$DB_ENV_FILE"
}

compose_up_app() {
  local file="$1" service="$2"
  nas "cd '$DEST' && sudo -n $DOCKER compose \
      --env-file deploy/db.env -f '$file' up -d --force-recreate '$service'"
}

compose_up_db() {
  local file="deploy/docker-compose.db-replica.yml" service="cono_db_replica"
  printf 'DB_ROOT_PASSWORD=%s\n' "${DB_ROOT_PASSWORD:?}" \
    | nas "umask 077; cat > /tmp/cono_db_root.env"
  if ! nas "cd '$DEST' && sudo -n $DOCKER compose \
      --env-file deploy/db.env --env-file /tmp/cono_db_root.env \
      -f '$file' up -d --force-recreate '$service'"; then
    nas "rm -f /tmp/cono_db_root.env" || true
    return 1
  fi
  nas "rm -f /tmp/cono_db_root.env" || true
}

switch_apps() {
  echo "==> 切换新版 API 到 $DB_HOST:$DB_PORT ..."
  compose_up_app deploy/docker-compose.new.yml cono_api

  echo "==> 切换老版 Web 到 $DB_HOST:$DB_PORT ..."
  compose_up_app docker-compose.yml web

  echo "==> 重建备份容器 ..."
  dkr "rm -f cono_backup >/dev/null 2>&1 || true"
  dkr "run -d --name cono_backup --restart unless-stopped --network host \
      -e DJANGO_DB_NAME='$DB_NAME' -e DJANGO_DB_USER='$DB_USER' -e DJANGO_DB_PASSWORD='$DB_PASSWORD' \
      -e DJANGO_DB_HOST='$DB_HOST' -e DJANGO_DB_PORT='$DB_PORT' \
      -v /volume1/docker/cono_app:/app \
      -v /volume1/docker/cono_backups:/app/backups \
      cono_api:latest sh -c 'while true; do python api/manage.py backup_database --if-due --retention-days 60 --verbose; sleep 300; done'"
}

verify_apps() {
  local page="" api="" old=""
  for _ in $(seq 1 15); do
    page=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://192.168.1.202:8001/ || true)
    api=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://192.168.1.202:8001/api/ || true)
    old=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://192.168.1.202:8000/login/ || true)
    [ "$page" = "200" ] && [ "$api" = "401" ] && [ "$old" = "200" ] && break
    sleep 3
  done
  echo "    数据库   : $DB_HOST:$DB_PORT"
  echo "    新版前端 : $page   (期望 200)"
  echo "    新版 API : $api   (期望 401)"
  echo "    老版系统 : $old   (期望 200)"
  [ "$page" = "200" ] && [ "$api" = "401" ] && [ "$old" = "200" ] \
    || die "应用切换后校验失败，请检查 cono_api / cono_web 日志"
}

cmd_status() {
  require_root status
  echo "==> 应用当前数据库: $DB_HOST:$DB_PORT"
  echo "==> NAS 数据库: $DB_NAS_HOST:$DB_NAS_PORT (read_only=$DB_READ_ONLY)"
  if [ "$DB_HOST" = "$DB_NAS_HOST" ] && [ "$DB_PORT" = "$DB_NAS_PORT" ]; then
    echo "==> 当前已运行在 NAS 数据库，复制已停止"
    return 0
  fi
  mysql_status || die "NAS 从库复制未配置或不可用"
}

cmd_promote() {
  require_root promote
  local new_host="$DB_NAS_HOST" new_port="$DB_NAS_PORT"
  [ "$new_host" != "$DB_HOST" ] || die "当前应用已经连在 NAS 上（$DB_HOST:$DB_PORT），不需要 promote"

  if [ "${FORCE:-0}" != "1" ]; then
    echo "!! 即将把 NAS 从库 $new_host:$new_port 提升为主库，并切换老版/新版/备份容器。"
    read -r -p "确认请输入 yes: " answer
    [ "$answer" = "yes" ] || die "已取消"
  fi

  local status lag io sql
  status=$(mysql_exec "SHOW REPLICA STATUS\G" 2>&1 || true)
  io=$(printf '%s\n' "$status" | sed -n 's/^ *Replica_IO_Running: //p' | head -1)
  sql=$(printf '%s\n' "$status" | sed -n 's/^ *Replica_SQL_Running: //p' | head -1)
  lag=$(printf '%s\n' "$status" | sed -n 's/^ *Seconds_Behind_Source: //p' | head -1)

  if [ "$sql" != "Yes" ]; then
    if [ "${FORCE:-0}" != "1" ]; then
      printf '%s\n' "$status" | tail -20
      die "从库 SQL 线程未运行；确认要强制提升请加 FORCE=1"
    fi
    echo "!! 从库 SQL 线程异常，FORCE=1 继续提升"
  elif [ "$io" != "Yes" ]; then
    # 201 已宕机时 IO 线程通常是 Connecting；只要 SQL 线程已追平，允许切换。
    echo "!! 从库 IO 线程状态为 ${io:-未知}，按 201 不可达处理"
  fi

  if [ "${lag:-}" != "0" ] && [ "${lag:-}" != "NULL" ] \
     && [ "${FORCE:-0}" != "1" ]; then
    die "从库延迟为 ${lag:-未知} 秒；等追平后再提升，或加 FORCE=1 强制继续"
  fi
  if [ "${lag:-}" = "NULL" ]; then
    echo "!! 从库延迟未知（Seconds_Behind_Source=NULL），请确认 201 已宕机且 NAS 数据完整"
  fi

  echo "==> 停止复制并取消只读 ..."
  mysql_exec "STOP REPLICA; RESET REPLICA ALL; SET GLOBAL read_only=OFF; SET GLOBAL super_read_only=OFF;"

  echo "==> 更新数据库配置 ..."
  update_env "$new_host" "$new_port" OFF OFF "$DB_HOST" "$DB_PORT"
  set_kv DB_NAS_HOST "$new_host" "$DB_ENV_FILE"
  set_kv DB_NAS_PORT "$new_port" "$DB_ENV_FILE"
  DB_NAS_HOST="$new_host"
  DB_NAS_PORT="$new_port"
  sync_env_to_nas

  echo "==> 以可写模式重建 NAS MySQL 容器 ..."
  compose_up_db
  wait_mysql

  switch_apps
  verify_apps
  echo "==> 已切换为 NAS 主库: $DB_HOST:$DB_PORT"
}

cmd_switch_app() {
  switch_apps
  verify_apps
}

case "${1:-}" in
  status) cmd_status ;;
  promote) cmd_promote ;;
  switch-app) cmd_switch_app ;;
  help|-h|--help|"") usage ;;
  *) usage; exit 1 ;;
esac
