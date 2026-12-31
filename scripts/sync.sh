#!/bin/bash
# 同步与本地开发的统一入口
#
#   ./scripts/sync.sh pull        git → 本地（拉取远程更新）
#   ./scripts/sync.sh push        本地 → git （提交并推送）
#   ./scripts/sync.sh nas [目标]  本地 → NAS（old | new | vue | announce | migrate | all | db-status | db-promote，默认 old）
#   ./scripts/sync.sh all [目标]  依次 pull → push → nas（默认 old；all 表示 old + new）
#   ./scripts/sync.sh sync-all    依次 pull → push → old → new → migrate（完整同步）
#   ./scripts/sync.sh status      查看本地 / 远程状态
#   ./scripts/sync.sh dev [参数]  本地开发服务（start | restart | stop | status | log）
#   ./scripts/sync.sh erp [参数]  cono_erp → 另一台 Windows（参数透传 deploy_push.py，默认先预览）
#
# 不带参数运行时进入交互菜单，供 Sync.command 双击使用；执行完一项后返回菜单，选 0 退出。
# 完整说明见 ./scripts/sync.sh help
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAS_SYNC="$ROOT/projects/cono_new/deploy/sync.sh"
ERP_PLATFORM="$ROOT/projects/cono_erp/06_Platform"
ERP_PUSH="$ERP_PLATFORM/tools/deploy_push.py"
ERP_HOST="${ERP_HOST:-192.168.1.158}"
ERP_USER="${ERP_USER:-Administrator}"
ERP_PATH="${ERP_PATH:-D$/cono_erp/06_Platform}"

die() { echo "错误：$*" >&2; exit 1; }

git_() { git -C "$ROOT" "$@"; }

current_branch() {
    local b
    b=$(git_ branch --show-current 2>/dev/null || true)
    if [ -z "$b" ]; then
        # 游离 HEAD 多半是手动 checkout 了某个 tag/commit。工作区干净时自动切回
        # main，避免每次同步都卡在“无法确定当前分支”；有未提交改动则拒绝，
        # 让用户先自己备份，避免 checkout 失败或把改动带到别的分支。
        if [ -z "$(git_ status --porcelain 2>/dev/null || true)" ]; then
            if git_ checkout main >/dev/null 2>&1; then
                b=main
            elif git_ checkout -b main origin/main >/dev/null 2>&1; then
                b=main
            fi
            if [ -n "$b" ]; then
                echo "!! 检测到游离 HEAD，已自动切回 main" >&2
            fi
        fi
    fi
    [ -n "$b" ] || die "无法确定当前分支（HEAD 可能处于游离状态）。请先执行：cd $ROOT && git stash -u && git checkout main"
    printf '%s' "$b"
}

require_repo() {
    git_ rev-parse --is-inside-work-tree >/dev/null 2>&1 || die "$ROOT 不是 Git 仓库"
    git_ remote get-url origin >/dev/null 2>&1 || die "没有配置远程仓库 origin"
}

remote_branch_exists() {
    git_ show-ref --verify --quiet "refs/remotes/origin/$1"
}

configured_proxies() {
    local name names=()
    for name in HTTPS_PROXY https_proxy HTTP_PROXY http_proxy ALL_PROXY all_proxy; do
        [ -n "${!name:-}" ] && names+=("$name")
    done
    git_ config --get http.proxy >/dev/null 2>&1 && names+=("http.proxy")
    git_ config --get https.proxy >/dev/null 2>&1 && names+=("https.proxy")
    git_ config --get remote.origin.proxy >/dev/null 2>&1 && names+=("remote.origin.proxy")
    printf '%s' "${names[*]-}"
}

proxy_url() {
    if [ -n "${HTTPS_PROXY:-}" ]; then printf '%s' "$HTTPS_PROXY"
    elif [ -n "${https_proxy:-}" ]; then printf '%s' "$https_proxy"
    elif [ -n "${ALL_PROXY:-}" ]; then printf '%s' "$ALL_PROXY"
    elif [ -n "${all_proxy:-}" ]; then printf '%s' "$all_proxy"
    elif [ -n "${HTTP_PROXY:-}" ]; then printf '%s' "$HTTP_PROXY"
    elif [ -n "${http_proxy:-}" ]; then printf '%s' "$http_proxy"
    else git_ config --get remote.origin.proxy 2>/dev/null \
        || git_ config --get http.proxy 2>/dev/null \
        || git_ config --get https.proxy 2>/dev/null \
        || true
    fi
}

# 代理进程没启动时，git/libcurl 可能一直等连接超时。先用 5 秒探测，
# 不可用就直接走直连，避免每次同步都先卡几十秒。
proxy_reachable() {
    local proxy="$1"
    [ -n "$proxy" ] || return 0
    command -v curl >/dev/null 2>&1 || return 0
    curl -sS -I --connect-timeout 5 --max-time 10 --noproxy '' \
        -x "$proxy" https://github.com >/dev/null 2>&1
}

# 代理挂了时 curl 可能卡到默认超时。这里把输出同时写到日志，
# 网络类错误后自动去掉代理再试一次直连。
fetch_attempt() {
    local mode="$1" log="$2" rc
    local low_speed_limit="${GIT_LOW_SPEED_LIMIT:-1}"
    local low_speed_time="${GIT_LOW_SPEED_TIME:-60}"
    local -a opts=(
        -c http.version=HTTP/1.1
        -c http.lowSpeedLimit="$low_speed_limit"
        -c http.lowSpeedTime="$low_speed_time"
        -c http.maxRequests=1
        -c fetch.parallel=1
        -c gc.auto=0
    )

    if [ "$mode" = "direct" ]; then
        opts+=(-c http.proxy= -c https.proxy= -c remote.origin.proxy=)
        (
            unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
            GIT_TERMINAL_PROMPT=0 git_ "${opts[@]}" fetch origin --prune --progress \
                '+refs/heads/*:refs/remotes/origin/*'
        ) 2>&1 | tee "$log"
    else
        GIT_TERMINAL_PROMPT=0 git_ "${opts[@]}" fetch origin --prune --progress \
            '+refs/heads/*:refs/remotes/origin/*' 2>&1 | tee "$log"
    fi
    rc=${PIPESTATUS[0]}
    return "$rc"
}

is_network_error() {
    grep -qiE 'proxy|CONNECT tunnel|connection timed out|failed to connect|recv failure|empty reply|expected flush|curl (28|35|52|56)|SSL_ERROR|could not resolve' "$1"
}

fetch_remote() {
    local remote_url proxy_names proxy log
    remote_url=$(git_ remote get-url origin 2>/dev/null || true)
    proxy_names=$(configured_proxies)
    proxy=$(proxy_url)

    # SSH 认证/主机指纹确认在后台脚本里会表现为“卡住”，这里改成快速失败。
    if [ -z "${GIT_SSH_COMMAND:-}" ] && printf '%s' "$remote_url" | grep -qE '^(ssh://|git@)'; then
        export GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=10"
    fi

    echo "    连接远程仓库 ..."
    log=$(mktemp "${TMPDIR:-/tmp}/cono-sync-fetch.XXXXXX") || log=""
    [ -n "$log" ] || log=/dev/null

    local direct_mode="${SYNC_NO_PROXY:-0}"
    if [ "$direct_mode" != "1" ] && [ -n "$proxy" ] && ! proxy_reachable "$proxy"; then
        echo "!! 代理不可用（${proxy_names:-已配置}），直接尝试直连 ..." >&2
        direct_mode=1
    fi

    if [ "$direct_mode" = "1" ]; then
        [ "${SYNC_NO_PROXY:-0}" = "1" ] && echo "    已按 SYNC_NO_PROXY=1 忽略代理，直连远程仓库 ..."
        if ! fetch_attempt direct "$log"; then
            echo "!! 直连拉取失败：请检查网络或 Git 凭据。" >&2
            echo "   远程：${remote_url:-未配置}" >&2
            echo "   网络自检：curl -I --max-time 15 https://github.com" >&2
            [ "$log" = /dev/null ] || rm -f "$log"
            return 1
        fi
    elif ! fetch_attempt proxy "$log"; then
        if [ -n "$proxy_names" ] && is_network_error "$log"; then
            echo "!! 代理连接异常（$proxy_names），自动尝试绕过代理直连 ..." >&2
            if ! fetch_attempt direct "$log"; then
                echo "!! 绕过代理后仍然失败：请检查网络或 Git 凭据。" >&2
                echo "   远程：${remote_url:-未配置}" >&2
                [ "$log" = /dev/null ] || rm -f "$log"
                return 1
            fi
        else
            echo "!! 拉取远程失败：请检查网络、代理或 Git 凭据。" >&2
            echo "   远程：${remote_url:-未配置}" >&2
            [ -n "$proxy_names" ] && echo "   检测到代理配置：$proxy_names" >&2
            echo "   可绕过代理重试：SYNC_NO_PROXY=1 ./scripts/sync.sh pull" >&2
            echo "   也可调低速度阈值：GIT_LOW_SPEED_LIMIT=0 GIT_LOW_SPEED_TIME=600 ./scripts/sync.sh pull" >&2
            echo "   网络自检：curl -I --max-time 15 https://github.com" >&2
            [ "$log" = /dev/null ] || rm -f "$log"
            return 1
        fi
    fi

    [ "$log" = /dev/null ] || rm -f "$log"
}

# ── git → 本地 ────────────────────────────────────────────────
do_pull() {
    require_repo
    local branch ahead behind
    branch=$(current_branch)

    echo "==> 拉取 origin/$branch ..."
    fetch_remote

    if ! remote_branch_exists "$branch"; then
        echo "!! 远程没有分支 origin/$branch。" >&2
        echo "   如果是本地新分支，先执行：./scripts/sync.sh push" >&2
        return 1
    fi

    if [ -n "$(git_ status --porcelain --untracked-files=no)" ]; then
        echo "!! 工作区有未提交的已跟踪文件改动，先提交或暂存后再拉取。" >&2
        echo "   ./scripts/sync.sh push   或   git stash -u" >&2
        return 1
    fi

    ahead=$(git_ rev-list --count "origin/$branch..HEAD")
    behind=$(git_ rev-list --count "HEAD..origin/$branch")

    if [ "$behind" -eq 0 ]; then
        if [ "$ahead" -gt 0 ]; then
            echo "    已是最新（本地领先 $ahead 个提交，尚未推送）"
        else
            echo "    已是最新"
        fi
        return 0
    fi

    if [ "$ahead" -gt 0 ]; then
        echo ""
        echo "!! 本地与远程已分叉（本地 $ahead 个提交，远程 $behind 个提交）。" >&2
        echo "   先推送本地提交再拉取：./scripts/sync.sh push" >&2
        echo "   或手动处理：cd $ROOT && git rebase origin/$branch" >&2
        return 1
    fi

    # 只接受快进：本地没有未推送提交时，合并不会产生意外的 merge commit
    if ! git_ merge --ff-only "origin/$branch"; then
        echo "!! 快进合并失败，请检查工作区状态。" >&2
        return 1
    fi
    echo "    已更新到 $(git_ log --oneline -1)"
}

# ── 本地 → git ────────────────────────────────────────────────
do_push() {
    require_repo
    local branch untracked ahead behind
    branch=$(current_branch)
    untracked=$(git_ ls-files --others --exclude-standard)

    if [ -n "$(git_ status --porcelain)" ]; then
        echo "==> 提交本地修改 ..."
        # 默认只提交已跟踪文件，避免把 .docx/.xls 等临时资料一起带上。
        if [ "${PUSH_UNTRACKED:-0}" = "1" ]; then
            git_ add -A
        else
            git_ add -u
        fi

        if git_ diff --cached --quiet; then
            echo "    没有已跟踪文件改动"
        else
            git_ commit -q -m "Update: $(date '+%Y-%m-%d %H:%M:%S')"
            echo "    $(git_ log --oneline -1)"
        fi

        if [ -n "$untracked" ] && [ "${PUSH_UNTRACKED:-0}" != "1" ]; then
            echo "!! 未跟踪文件不会自动提交："
            printf '%s\n' "$untracked" | head -10 | sed 's/^/      /'
            if [ "$(printf '%s\n' "$untracked" | wc -l | tr -d ' ')" -gt 10 ]; then
                echo "      ..."
            fi
            echo "   如确需一起提交：PUSH_UNTRACKED=1 ./scripts/sync.sh push"
        fi
    else
        echo "==> 工作区干净，无需提交"
    fi

    echo "==> 检查远程 ..."
    fetch_remote

    if remote_branch_exists "$branch"; then
        ahead=$(git_ rev-list --count "origin/$branch..HEAD")
        behind=$(git_ rev-list --count "HEAD..origin/$branch")
        if [ "$ahead" -gt 0 ] && [ "$behind" -gt 0 ]; then
            echo "    远程有新提交，先变基"
            if ! git_ pull --rebase origin "$branch"; then
                echo "!! 变基失败，请手动处理：" >&2
                echo "   cd $ROOT && git status && git rebase --continue（或 git rebase --abort）" >&2
                return 1
            fi
        fi
    else
        echo "    远程还没有 origin/$branch，将创建分支"
    fi

    if remote_branch_exists "$branch" &&
       [ "$(git_ rev-list --count "origin/$branch..HEAD")" -eq 0 ]; then
        echo "    远程已包含全部提交"
        return 0
    fi

    echo "==> 推送到 origin/$branch ..."
    if remote_branch_exists "$branch"; then
        git_ -c http.version=HTTP/1.1 -c http.postBuffer=524288000 push origin "$branch"
    else
        git_ -c http.version=HTTP/1.1 -c http.postBuffer=524288000 push -u origin "$branch"
    fi
    echo "    完成"
}

# ── 本地 → NAS ────────────────────────────────────────────────
do_nas() {
    local target="${1:-old}"
    case "$target" in
        old|new|vue|announce|migrate|all|db-status|db-promote) ;;
        *) die "nas 目标只能是 old / new / vue / announce / migrate / all / db-status / db-promote，收到：$target" ;;
    esac
    [ -x "$NAS_SYNC" ] || die "找不到部署脚本 $NAS_SYNC"

    # 分步部署默认只同步代码，迁移必须单独执行，避免老版/新版代码与表结构错位。
    if [ "$target" = "all" ] && [ "${ALLOW_ALL:-0}" != "1" ]; then
        die "禁止直接部署 all。请按 old → new → migrate 分步执行；确需全套请设 ALLOW_ALL=1"
    fi
    case "$target" in
        old|new|all)
            export SKIP_MIGRATE="${SKIP_MIGRATE:-1}"
            echo "    SKIP_MIGRATE=${SKIP_MIGRATE}（默认 1；需要迁移请显式 SKIP_MIGRATE=0 或 nas migrate）"
            ;;
        migrate)
            unset SKIP_MIGRATE
            ;;
    esac

    if [ -n "$(git_ status --porcelain 2>/dev/null || true)" ]; then
        echo "!! 注意：工作区有未提交的修改，部署的是当前磁盘上的代码"
        echo ""
    fi
    "$NAS_SYNC" "$target"
}

do_nas_prompt() {
    local choice target
    echo "部署目标："
    echo "  1) old       老版 8000（默认）"
    echo "  2) new       新版 8001/8002"
    echo "  3) vue       只同步前端产物"
    echo "  4) announce  只同步安装包公告"
    echo "  5) migrate   只执行数据库迁移"
    echo "  6) all       old + new（跳过迁移）"
    printf "请选择 [1-6，默认 1]: "
    if ! read -r choice; then
        return 1
    fi
    case "$choice" in
        1|"") target=old ;;
        2) target=new ;;
        3) target=vue ;;
        4) target=announce ;;
        5) target=migrate ;;
        6) target=all; export ALLOW_ALL=1 ;;
        *) die "无效部署目标：$choice" ;;
    esac
    do_nas "$target"
}

# ── 状态 ─────────────────────────────────────────────────────
do_status() {
    require_repo
    local branch ahead behind dirty
    branch=$(current_branch)

    echo "分支：$branch"
    echo "远程：$(git_ remote get-url origin)"

    if fetch_remote >/dev/null 2>&1; then
        if remote_branch_exists "$branch"; then
            ahead=$(git_ rev-list --count "origin/$branch..HEAD" 2>/dev/null || echo 0)
            behind=$(git_ rev-list --count "HEAD..origin/$branch" 2>/dev/null || echo 0)
            echo "未推送：$ahead 个提交    未拉取：$behind 个提交"
        else
            echo "远程还没有分支 origin/$branch"
        fi
    else
        echo "!! 无法访问远程，跳过远程比较"
    fi

    dirty=$(git_ status --porcelain | wc -l | tr -d ' ')
    if [ "$dirty" -eq 0 ]; then
        echo "工作区：干净"
    else
        echo "工作区：$dirty 个文件有改动"
        git_ status --short | head -10
    fi

    echo ""
    echo "最近提交："
    git_ log --oneline -3
}

# ── 本地开发 ─────────────────────────────────────────────────
do_dev() {
    local script="$ROOT/projects/cono_new/start.sh"
    [ -x "$script" ] || die "找不到 $script"
    "$script" "$@"
}

# ── cono_erp 推送到 Windows ──────────────────────────────────
# 默认只预览。真推会把程序文件同步到目标机的管理共享，不含 config.ini、
# 日志和数据库；推完要重启目标机的服务，否则跑的还是旧代码。
do_erp() {
    local python="${PYTHON:-python3}" extra=() rc=0
    [ -f "$ERP_PUSH" ] || die "找不到 $ERP_PUSH"
    command -v "$python" >/dev/null 2>&1 \
        || die "找不到 $python（macOS 上只有 python3，没有 python）"

    # 预览不需要账号；真推才带 --user，密码由脚本自己提示输入
    case " $* " in
        *" --dry-run "*|*" --print-only "*) ;;
        *)
            if [ -n "${ERP_MOUNTPOINT:-}" ]; then
                extra=(--mountpoint "$ERP_MOUNTPOINT")
            else
                extra=(--user "$ERP_USER")
            fi
            ;;
    esac

    echo "源   $ERP_PLATFORM"
    echo "目标 //$ERP_HOST/$ERP_PATH"
    echo ""
    # bash 3.2（macOS 自带）在 set -u 下展开空数组会报错，用 ${a[@]+...} 兜住
    "$python" "$ERP_PUSH" --host "$ERP_HOST" --path "$ERP_PATH" \
        ${extra[@]+"${extra[@]}"} "$@"
    rc=$?
    return $rc
}

do_erp_prompt() {
    local choice
    echo "推送 cono_erp 到 Windows："
    echo "  1) 预览（只列命令和要传的文件，不动目标机）"
    echo "  2) 真推（会提示输密码）"
    printf "请选择 [1-2，默认 1]: "
    if ! read -r choice; then
        return 1
    fi
    case "$choice" in
        1|"") do_erp --dry-run ;;
        2) do_erp ;;
        *) die "无效选择：$choice" ;;
    esac
}

# ── 全套 ─────────────────────────────────────────────────────
do_all() {
    local target="${1:-old}"
    if [ "$target" = "all" ]; then
        export ALLOW_ALL=1
    fi
    do_pull
    echo ""
    do_push
    echo ""
    do_nas "$target"
}

# 完整同步：代码先 old/new 分步部署，最后统一执行数据库迁移。
do_sync_all() {
    do_pull || return 1
    echo ""
    do_push || return 1
    echo ""
    SKIP_MIGRATE=1 do_nas old || return 1
    echo ""
    SKIP_MIGRATE=1 do_nas new || return 1
    echo ""
    do_nas migrate || return 1
}

usage() {
    cat <<'EOF'
用法: ./scripts/sync.sh <命令>

  pull            git → 本地（只快进，分叉时拒绝）
  push            本地 → git（提交 + 变基 + 推送；默认只提交已跟踪文件）
  nas [目标]      本地 → NAS，目标：old | new | vue | announce | migrate |
                  all | db-status | db-promote（默认 old）
  all [目标]      依次 pull → push → nas（默认 old；all 表示 old + new）
  sync-all        依次 pull → push → old → new → migrate（完整同步）
  status          查看本地 / 远程状态
  dev [参数]      本地开发服务，透传给 projects/cono_new/start.sh
                  （start | restart | stop | status | log）
  erp [参数]      cono_erp → 另一台 Windows，参数透传给
                  projects/cono_erp/06_Platform/tools/deploy_push.py
                  常用：erp --dry-run（预览，默认）；erp（真推，会提示输密码）

  不带参数进入交互菜单（执行完一项后返回菜单，选 0 退出）。

环境变量：
  SKIP_MIGRATE=0  nas old/new 时执行数据库迁移（默认 1，只同步代码）
  ALLOW_ALL=1     允许 nas all；默认禁止直接 all，按 old → new → migrate 分步
  PUSH_UNTRACKED=1  push 时连未跟踪文件一起提交
  SYNC_NO_PROXY=1  git 操作忽略代理直连；代理异常时脚本也会自动重试直连
  GIT_LOW_SPEED_LIMIT / GIT_LOW_SPEED_TIME
                  git 低速判定阈值（默认 1 B/s、60 秒）
  DRY_RUN=1       只打印将要从 NAS 删除的文件，不实际删除
  PRUNE=0         不删除 NAS 上的多余文件
  BASE_IMAGE=...  覆盖 API 镜像的基础镜像源
                  （默认 docker.1ms.run/library/python:3.11-slim）
  DB_HOST/DB_PORT 临时覆盖数据库地址（默认读取 projects/cono_new/deploy/db.env）
  DB_ROOT_PASSWORD  db-status / db-promote 需要的 NAS MySQL root 密码
  ERP_HOST         erp 推送的目标机（默认 192.168.1.158）
  ERP_USER         目标机管理员账号（默认 Administrator）
  ERP_PATH         目标路径（默认 D$/cono_erp/06_Platform）
  ERP_MOUNTPOINT   已挂载的共享目录，给了就不自己挂载、也不读密码
  PYTHON           erp 用的解释器（默认 python3）
EOF
}

# 菜单里选中一项后执行的命令；抽出来便于在子 shell 中执行
run_choice() {
    case "$1" in
        1) do_pull ;;
        2) do_push ;;
        3) do_nas_prompt ;;
        4) do_all all ;;
        5) do_status ;;
        6) do_dev start ;;
        7) do_sync_all ;;
        8) do_erp_prompt ;;
    esac
}

menu() {
    local choice rc
    while true; do
        echo "=============================="
        echo "        MyAI 同步工具"
        echo "=============================="
        echo ""
        echo "  1) 从 git 拉取到本地"
        echo "  2) 本地提交并推送到 git"
        echo "  3) 同步到 NAS（old/new/vue/announce/migrate/all）"
        echo "  4) 全套（拉取 → 推送 → 部署 NAS 全部，跳过迁移）"
        echo "  5) 查看状态"
        echo "  6) 启动本地开发服务"
        echo "  7) 同步全部（拉取 → 推送 → old → new → 数据库迁移）"
        echo "  8) 推送 cono_erp 到 Windows（金蝶集成平台）"
        echo "  0) 退出"
        echo ""
        printf "请选择 [0-8]: "
        if ! read -r choice; then
            echo ""
            exit 0
        fi
        echo ""
        case "$choice" in
            0) exit 0 ;;
            1|2|3|4|5|6|7|8)
                # 子 shell 内重新开启 set -e，保留动作内部「失败即停」的语义；
                # 外层临时关闭 set -e，动作失败只回到菜单，不退出脚本。
                set +e
                ( set -e; run_choice "$choice" )
                rc=$?
                set -e
                echo ""
                if [ "${rc:-1}" -eq 0 ]; then
                    echo "完成。"
                else
                    echo "!! 操作未完成（退出码 ${rc:-1}），已回到菜单。"
                fi
                echo ""
                ;;
            *)
                echo "无效选择：${choice}（请输入 0-8）" >&2
                echo ""
                ;;
        esac
    done
}

case "${1:-}" in
    pull)   do_pull ;;
    push)   do_push ;;
    nas)    shift; do_nas "${1:-old}" ;;
    all)    shift; do_all "${1:-old}" ;;
    sync-all|syncall) do_sync_all ;;
    status) do_status ;;
    dev)    shift; do_dev "$@" ;;
    erp)    shift; do_erp "$@" ;;
    help|-h|--help) usage ;;
    "")     menu ;;
    *)      usage; exit 1 ;;
esac
