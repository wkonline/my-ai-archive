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

if ! "$PY" -c "import pyodbc" >/dev/null 2>&1; then
    echo "[提示] 缺少 pyodbc。"
    echo "  pip 安装：$PY -m pip install pyodbc"
    echo "  驱动安装（macOS）："
    echo "    brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release"
    echo "    brew install microsoft/mssql-release/msodbcsql17 unixodbc"
    echo "  驱动安装（Ubuntu/Debian）：msodbcsql17 + unixodbc-dev"
    echo "  装好后重跑本脚本；驱动名默认按平台选，无需手填。"
    exit 3
fi

exec "$PY" "$HERE/probe_kingdee.py" "$@"
