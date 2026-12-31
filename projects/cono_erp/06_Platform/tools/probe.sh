#!/usr/bin/env bash
# 金蝶账套只读探测 - macOS / Linux 启动脚本
#
# 用法：
#   ./probe.sh --dry-run        只打印 SQL，不连数据库（送审用）
#   ./probe.sh                  使用默认参数并提示输入密码
#   ./probe.sh --exact-counts   对范围内表执行精确计数
#   ./probe.sh --driver FreeTDS 手动指定 ODBC 驱动

set -u

HERE="$(cd "$(dirname "$0")" && pwd)"
PY="${PYTHON:-python3}"

if ! command -v "$PY" >/dev/null 2>&1; then
    echo "[错误] 未找到 $PY，请先安装 Python 3（macOS: brew install python@3.11）"
    exit 3
fi

# --dry-run / --self-test 不需要 pyodbc，直接放行
for arg in "$@"; do
    case "$arg" in
        --dry-run|--self-test) exec "$PY" "$HERE/probe_kingdee.py" "$@" ;;
    esac
done

if ! "$PY" -c "import pyodbc" >/dev/null 2>&1 \
   && ! "$PY" -c "import pymssql" >/dev/null 2>&1; then
    echo "[提示] 缺少数据库驱动。推荐直接用 pymssql（自带驱动，不需要 brew）："
    echo "    $PY -m pip install pymssql"
    echo ""
    echo "  或者用 pyodbc + 微软 ODBC 驱动（需要能访问 GitHub 装 brew tap）："
    echo "    $PY -m pip install pyodbc"
    echo "    brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release"
    echo "    ACCEPT_EULA=Y brew install microsoft/mssql-release/msodbcsql17 unixodbc"
    exit 3
fi

exec "$PY" "$HERE/probe_kingdee.py" "$@"
