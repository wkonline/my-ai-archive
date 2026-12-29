#!/bin/bash
# 本地开发一键启停
#
#   8000  老版系统    Django runserver
#   8001  新版 API    gunicorn（--reload，改代码即生效）
#   5173  新版前端    Vite dev server
#
# 用法：
#   ./start.sh              启动（已在运行的服务会跳过）
#   ./start.sh restart      全部重启
#   ./start.sh stop         全部停止
#   ./start.sh status       查看状态
#   ./start.sh log [名字]   跟踪日志（old / api / web / all）
#
# 数据库：
#   默认连 192.168.1.201:3306 的 cono 生产库，账号与生产一致。
#   不在局域网时改用本地 SQLite：
#     USE_SQLITE=1 ./start.sh restart
#   本地库默认 local_cono.sqlite3，可用 CONO_LOCAL_DB_PATH 指定别的路径。
#
# 环境变量：
#   USE_SQLITE=1            改用本地 SQLite 测试库
#   CONO_LOCAL_DB_PATH=...  SQLite 文件路径
#   DJANGO_SECRET_KEY=...   老系统密码盐值
#   LEGACY_SECRET_KEY=...   新 API 密码盐值（不填则跟随 DJANGO_SECRET_KEY）

ROOT="$(cd "$(dirname "$0")" && pwd)"
VENV="$ROOT/api/.venv"
PY="$VENV/bin/python"
STATE_DIR="${TMPDIR:-/tmp}/cono-dev-state"

OLD_LOG=/tmp/cono-old.log
API_LOG=/tmp/gunicorn.log
WEB_LOG=/tmp/vite.log

PORTS="8000 8001 5173"

die() { echo "!! $*" >&2; exit 1; }

# ── 端口探测 ──────────────────────────────────────────────
# 精简容器里常常没有 lsof/ss/netstat，退回 bash 自带的 /dev/tcp
port_alive() {
    if command -v lsof >/dev/null 2>&1; then
        lsof -nP -iTCP:"$1" -sTCP:LISTEN >/dev/null 2>&1
    else
        (exec 3<>"/dev/tcp/127.0.0.1/$1") >/dev/null 2>&1
    fi
}

# 找占用端口的 PID。lsof 优先，否则按命令行特征匹配
port_pids() {
    local port="$1" pattern="$2"
    if command -v lsof >/dev/null 2>&1; then
        lsof -nP -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null
    elif [ -n "$pattern" ]; then
        ps aux | grep -F "$pattern" | grep -v grep | awk '{print $2}'
    fi
}

# ── 环境准备 ──────────────────────────────────────────────
python_supported() {
    "$1" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1
}

find_python() {
    local candidate
    for candidate in "${PYTHON:-}" python3.11 python3.12 python3.13 python3; do
        [ -n "$candidate" ] || continue
        command -v "$candidate" >/dev/null 2>&1 || continue
        if python_supported "$candidate"; then
            command -v "$candidate"
            return 0
        fi
    done
    return 1
}

prepare_venv() {
    local req="$ROOT/api/requirements.txt"
    local stamp="$VENV/.requirements.sha256"
    local want
    # api/.venv 不入库，新克隆的仓库没有它，首次运行自动创建
    if [ -x "$PY" ] && "$PY" -c "import django" >/dev/null 2>&1; then
        if python_supported "$PY"; then
            # requirements.txt 变更后旧 venv 可能缺新依赖，按内容哈希补装一次。
            want="$("$PY" -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$req")"
            if [ ! -f "$stamp" ] || [ "$(cat "$stamp" 2>/dev/null)" != "$want" ]; then
                echo "==> Python 依赖有更新，安装 requirements"
                "$PY" -m pip install -r "$req" || die "安装依赖失败"
                printf '%s\n' "$want" > "$stamp"
            fi
        else
            # 老机器可能已有 3.9 venv；requirements 里的 Pillow 13 等已不支持 3.9，
            # 不做全量升级，只补当前代码新增的 docx，避免把原本可用的环境弄坏。
            echo "!! 当前 $("$PY" -V 2>&1) 低于推荐的 Python 3.11，跳过 requirements 全量更新"
            if ! "$PY" -c "import docx" >/dev/null 2>&1; then
                echo "==> 补装 python-docx"
                "$PY" -m pip install 'python-docx==1.2.0' || die "安装 python-docx 失败"
            fi
        fi
        return 0
    fi
    local PY3
    PY3="$(find_python)" || die "需要 Python 3.11+（当前 api/.venv 是 $("$PY" -V 2>&1 || echo '未知版本')）。请安装 Python 3.11+ 后重试，例如 brew install python@3.11。"
    if [ -x "$PY" ]; then
        echo "==> 当前虚拟环境 Python 版本低于 3.11，使用 $PY3 重建"
        rm -rf "$VENV"
    else
        echo "==> 初始化虚拟环境（首次运行，需要联网）"
    fi
    "$PY3" -m venv "$VENV" || die "创建 venv 失败"
    "$PY" -m pip --version >/dev/null 2>&1 || "$PY" -m ensurepip --upgrade >/dev/null 2>&1
    "$PY" -m pip install --upgrade pip >/dev/null
    "$PY" -m pip install -r "$req" || die "安装依赖失败"
    want="$("$PY" -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$req")"
    printf '%s\n' "$want" > "$stamp"
}

prepare_frontend() {
    [ -f "$ROOT/frontend/node_modules/vite/bin/vite.js" ] && return 0
    command -v npm >/dev/null 2>&1 || die "找不到 npm，请先安装 Node.js 18+"
    echo "==> 安装前端依赖（首次运行，需要联网）"
    ( cd "$ROOT/frontend" && npm install ) || die "npm install 失败"
}

# 数据库选型。老系统与新系统必须读同一套变量，否则一个连 MySQL
# 一个连 SQLite，表现为「登录不上」。
prepare_db() {
    if [ "${USE_SQLITE:-}" = "1" ]; then
        export CONO_LOCAL_DB_PATH="${CONO_LOCAL_DB_PATH:-$ROOT/local_cono.sqlite3}"
        echo "数据库: 本地 SQLite $CONO_LOCAL_DB_PATH"
        echo "==> 迁移 + 确保测试账号"
        "$PY" "$ROOT/manage.py" migrate --noinput --settings=local_test_settings >/dev/null \
            || die "老系统迁移失败"
        "$PY" "$ROOT/manage.py" ensure_dev_user --settings=local_test_settings >/dev/null
        ( cd "$ROOT/api" && USE_SQLITE=1 "$PY" manage.py migrate --noinput >/dev/null ) \
            || die "新版 API 迁移失败"
    else
        local host="${DJANGO_DB_HOST:-192.168.1.201}"
        local port="${DJANGO_DB_PORT:-3306}"
        # 库不可达时 runserver 会直接退出，只留「端口未监听」，很难查。提前探一次。
        "$PY" - "$host" "$port" <<'PROBE' >/dev/null 2>&1 \
            || die "连不上数据库 ${host}:${port}；不在内网时请改用 USE_SQLITE=1 ./start.sh"
import socket, sys
socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=3).close()
PROBE
        echo "数据库: ${host}:${port}（生产库，账号与生产一致）"
    fi

    # 密码哈希是 md5(盐 + 明文)。两个系统用不同变量名取盐值，
    # 显式传了 DJANGO_SECRET_KEY 就让新 API 跟着走，避免两边对不上。
    if [ -n "${DJANGO_SECRET_KEY:-}" ]; then
        export DJANGO_SECRET_KEY
        export LEGACY_SECRET_KEY="${LEGACY_SECRET_KEY:-$DJANGO_SECRET_KEY}"
    fi
}

# ── 停止 ──────────────────────────────────────────────────
stop_one() {
    local port="$1" name="$2" pattern="$3" pids
    pids="$(port_pids "$port" "$pattern")"
    if [ -z "$pids" ] && ! port_alive "$port"; then
        echo "  $name ($port) 未运行"
        return 0
    fi
    for pid in $pids; do kill "$pid" 2>/dev/null || true; done
    sleep 1
    # 优雅退出失败就强杀：gunicorn 的 reload 主进程有时不肯走
    pids="$(port_pids "$port" "$pattern")"
    if [ -n "$pids" ]; then
        for pid in $pids; do kill -9 "$pid" 2>/dev/null || true; done
        sleep 1
    fi
    if port_alive "$port"; then
        echo "  $name ($port) 停止失败，请手动结束占用该端口的进程"
        return 1
    fi
    echo "  $name ($port) 已停止"
}

stop_all() {
    echo "==> 停止服务"
    stop_one 8000 "老版系统" "runserver 0.0.0.0:8000"
    stop_one 8001 "新版 API" "gunicorn cono_api.wsgi"
    stop_one 5173 "新版前端" "vite"
    rm -f "$STATE_DIR"/8000.fp "$STATE_DIR"/8001.fp 2>/dev/null
}

# ── 启动 ──────────────────────────────────────────────────
# 记录启动时的配置指纹。端口占用就跳过会让改过库路径/盐值的旧进程继续跑旧配置，
# 登录会莫名失败，所以配置变了就重启对应服务。
config_fp() {
    local db_key="${CONO_LOCAL_DB_PATH:-mysql:${DJANGO_DB_HOST:-192.168.1.201}/${DJANGO_DB_NAME:-cono}}"
    printf '%s|%s|%s' "${DJANGO_SECRET_KEY:-}" "${LEGACY_SECRET_KEY:-}" "$db_key" | cksum | cut -d' ' -f1
}

# 把盐值指纹（md5 前 8 位）写进状态目录，供 check_login.sh 在无法读取进程
# 环境变量时比对。check_login.sh 依赖这两个文件，缺了会退化成按 settings 推算。
write_salt_fingerprints() {
    for spec in "8000:${DJANGO_SECRET_KEY:-}" "8001:${LEGACY_SECRET_KEY:-}"; do
        printf '%s' "${spec#*:}" \
            | "$PY" -c 'import hashlib,sys;print(hashlib.md5(sys.stdin.read().encode()).hexdigest()[:8])' \
            > "$STATE_DIR/${spec%%:*}.fp8" 2>/dev/null || true
    done
}

# 返回 0 表示需要（重新）启动，1 表示已在运行且配置未变
need_start() {
    local port="$1" name="$2" fp="$STATE_DIR/$1.fp"
    port_alive "$port" || return 0
    if [ -f "$fp" ] && [ "$(cat "$fp")" = "$CONFIG_FP" ]; then
        return 1
    fi
    echo "  配置已变更，重启 $name ($port)"
    stop_one "$port" "$name" "$3"
    return 0
}

start_all() {
    prepare_venv
    prepare_frontend
    prepare_db
    mkdir -p "$STATE_DIR"
    CONFIG_FP="$(config_fp)"
    write_salt_fingerprints

    echo "==> 启动服务"

    if need_start 8000 "老版系统" "runserver 0.0.0.0:8000"; then
        cd "$ROOT"
        nohup "$PY" manage.py runserver 0.0.0.0:8000 --noreload \
            --settings=local_test_settings > "$OLD_LOG" 2>&1 &
        echo $! > "$STATE_DIR/8000.pid"
        echo "  老版系统 (8000) 启动中"
        echo "$CONFIG_FP" > "$STATE_DIR/8000.fp"
    else
        echo "  老版系统 (8000) 已在运行，跳过"
    fi

    if need_start 8001 "新版 API" "gunicorn cono_api.wsgi"; then
        # --reload：改 api/ 下的代码浏览器刷新即生效；多 worker 无法热重载，故单 worker。
        # DJANGO_SETTINGS_MODULE 显式钉住：shell 残留值会让 wsgi 的 setdefault 失效。
        cd "$ROOT/api"
        DJANGO_SETTINGS_MODULE=cono_api.settings \
            nohup "$PY" -m gunicorn cono_api.wsgi:application \
                --bind 127.0.0.1:8001 --workers 1 --timeout 600 --reload \
                > "$API_LOG" 2>&1 &
        echo $! > "$STATE_DIR/8001.pid"
        echo "  新版 API (8001) 启动中"
        echo "$CONFIG_FP" > "$STATE_DIR/8001.fp"
    else
        echo "  新版 API (8001) 已在运行，跳过"
    fi

    if need_start 5173 "新版前端" "vite"; then
        cd "$ROOT/frontend"
        nohup node node_modules/vite/bin/vite.js \
            --host 0.0.0.0 --port 5173 > "$WEB_LOG" 2>&1 &
        echo $! > "$STATE_DIR/5173.pid"
        echo "  新版前端 (5173) 启动中"
    else
        echo "  新版前端 (5173) 已在运行，跳过"
    fi

    # 等端口起来，最多 15 秒
    local i=0
    while [ $i -lt 15 ]; do
        sleep 1
        if port_alive 8000 && port_alive 8001 && port_alive 5173; then break; fi
        i=$((i + 1))
    done
    show_status
}

show_status() {
    echo ""
    echo "=== 状态 ==="
    local fail=0
    for p in $PORTS; do
        if port_alive "$p"; then
            echo "  $p  已监听"
        else
            echo "  $p  未监听"
            fail=$((fail + 1))
        fi
    done
    echo ""
    echo "老版系统: http://localhost:8000/"
    echo "新版前端: http://localhost:5173/"
    echo "新版 API: http://localhost:8001/"
    if [ "${USE_SQLITE:-}" = "1" ]; then
        echo "登录账号: admin / admin123（本地测试库）"
    else
        echo "登录账号: 与生产库 192.168.1.201 一致"
    fi
    echo "日志    : $OLD_LOG  $API_LOG  $WEB_LOG"
    if [ "$fail" -gt 0 ]; then
        echo ""
        echo "!! $fail 个服务未启动，查看上面的日志文件排查"
        return 1
    fi
}

# ── 日志 ──────────────────────────────────────────────────
show_log() {
    case "${1:-all}" in
        old|8000)       tail -f "$OLD_LOG" ;;
        api|8001)       tail -f "$API_LOG" ;;
        web|front|5173) tail -f "$WEB_LOG" ;;
        all)            tail -f "$OLD_LOG" "$API_LOG" "$WEB_LOG" ;;
        *) die "未知日志名 $1（可用 old / api / web / all）" ;;
    esac
}

# ── 入口 ──────────────────────────────────────────────────
cd "$ROOT" || die "无法进入 $ROOT"

case "${1:-start}" in
    start)   start_all ;;
    restart) stop_all; echo ""; start_all ;;
    stop)    stop_all; echo "已停止" ;;
    status)  show_status ;;
    log)     show_log "${2:-all}" ;;
    *)
        echo "用法: $0 {start|restart|stop|status|log [old|api|web|all]}"
        exit 1
        ;;
esac
