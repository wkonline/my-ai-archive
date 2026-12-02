#!/bin/bash
# 本地开发启动（兼容入口）
#
# 实际逻辑全部在 ../start.sh：它支持 start / restart / stop / status / log，
# 且会写 check_login.sh 需要的盐指纹。这里只做转发，避免两份实现各自漂移。
#
#   ./deploy/dev.sh                启动（已在运行的服务会跳过）
#   USE_SQLITE=1 ./deploy/dev.sh   生产库不可达时改用本地 SQLite
#
# 参数原样透传，例如 ./deploy/dev.sh restart
exec "$(cd "$(dirname "$0")/.." && pwd)/start.sh" "$@"
