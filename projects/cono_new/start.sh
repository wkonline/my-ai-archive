#!/bin/bash
# 本地服务启停脚本（一键重启）
#   8000  老版系统    Django runserver（SQLite）
#   8001  新版 API    Django runserver（同 SQLite，USE_SQLITE=1）
#   5173  新版前端    Vite dev server

ROOT="$(cd "$(dirname "$0")" && pwd)"
python="$ROOT/.venv/bin/python"
DB_PATH="/tmp/cono_local.sqlite3"

die() { echo "❌ $*"; exit 1; }
[ -x "$python" ] || die ".venv 不存在，请先 python3 -m venv $ROOT/.venv"

kill_port() { lsof -t -iTCP:"$1" -sTCP:LISTEN 2>/dev/null | xargs -r kill -9 2>/dev/null || true; sleep 1; }

stop_all() {
    echo "停止所有服务..."
    pkill -9 -f "manage.py runserver" 2>/dev/null || true
    pkill -9 -f "node.*vite" 2>/dev/null || true
    kill_port 8000; kill_port 8001; kill_port 5173
    sleep 2
}

case "${1:-start}" in
    stop)
        stop_all; echo "已停止。"; exit 0 ;;
    restart|*)
        stop_all

        # 首次启动确保数据库有表
        [ -f "$DB_PATH" ] || touch "$DB_PATH"
        echo "同步数据库迁移..."
        cd "$ROOT"
        "$python" manage.py migrate --settings=local_test_settings --run-syncdb --noinput 2>&1 | tail -3
        cd "$ROOT/api"
        CONO_LOCAL_DB_PATH="$DB_PATH" \
            "$python" manage.py migrate --settings=cono_api.settings --noinput 2>&1 | tail -3

        echo "启动老版系统 (8000, SQLite) ..."
        cd "$ROOT"
        CONO_LOCAL_DB_PATH="$DB_PATH" \
            nohup "$python" manage.py runserver 127.0.0.1:8000 \
            --settings=local_test_settings \
            > /tmp/cono-old.log 2>&1 &
        echo "  PID: $!"

        echo "启动新版 API (8001, SQLite) ..."
        cd "$ROOT/api"
        USE_SQLITE=1 CONO_LOCAL_DB_PATH="$DB_PATH" \
            nohup "$python" manage.py runserver 127.0.0.1:8001 \
            --settings=cono_api.settings \
            > /tmp/cono-api.log 2>&1 &
        echo "  PID: $!"

        echo "启动新版前端 (5173) ..."
        cd "$ROOT/frontend"
        nohup node node_modules/vite/bin/vite.js --host 0.0.0.0 --port 5173 \
            > /tmp/vite.log 2>&1 &
        echo "  PID: $!"

        sleep 6
        echo ""
        echo "=== 状态 ==="
        ok=0 fail=0
        for port in 8000 8001 5173; do
            if lsof -nP -i ":$port" >/dev/null 2>&1; then
                echo "  ✅ :$port OK"
                ok=$((ok+1))
            else
                echo "  ❌ :$port FAIL"
                fail=$((fail+1))
            fi
        done
        echo ""
        echo "老版: http://localhost:8000/"
        echo "前端: http://localhost:5173/"
        echo "API : http://localhost:8001/"
        echo "日志: /tmp/cono-old.log  /tmp/cono-api.log  /tmp/vite.log"
        [ "$fail" -eq 0 ] || { echo "⚠️ $fail 个服务异常"; exit 1; }
        ;;
esac
