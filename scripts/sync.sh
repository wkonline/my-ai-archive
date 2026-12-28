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
#
# 不带参数运行时进入交互菜单，供 Sync.command 双击使用；执行完一项后返回菜单，选 0 退出。
# 完整说明见 ./scripts/sync.sh help
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAS_SYNC="$ROOT/projects/cono_new/deploy/sync.sh"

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

fetch_remote() {
    local remote_url low_speed_limit low_speed_time
    remote_url=$(git_ remote get-url origin 2>/dev/null || true)
    low_speed_limit="${GIT_LOW_SPEED_LIMIT:-1}"
    low_speed_time="${GIT_LOW_SPEED_TIME:-120}"

    # SSH 认证/主机指纹确认在后台脚本里会表现为“卡住”，这里改成快速失败。
    if [ -z "${GIT_SSH_COMMAND:-}" ] && printf '%s' "$remote_url" | grep -qE '^(ssh://|git@)'; then
        export GIT_SSH_COMMAND="ssh -o BatchMode=yes -o ConnectTimeout=10"
    fi

    echo "    连接远程仓库 ..."
    # 有些仓库只配置了 main 的 fetch refspec；显式抓全部分支，
    # 否则 origin/feature 不存在，pull 会误报“远程没有分支”。
    # 慢速网络下不要把 lowSpeedLimit 设得过高，否则会触发 curl 28；
    # 强制 HTTP/1.1 可规避部分代理导致的 “expected flush after ref listing”。
    if ! GIT_TERMINAL_PROMPT=0 git_ \
        -c http.version=HTTP/1.1 \
        -c http.lowSpeedLimit="$low_speed_limit" \
        -c http.lowSpeedTime="$low_speed_time" \
        fetch origin --prune --progress \
        '+refs/heads/*:refs/remotes/origin/*'; then
        echo "!! 拉取远程失败：请检查网络、代理或 Git 凭据。" >&2
        echo "   远程：${remote_url:-未配置}" >&2
        echo "   可尝试调低速度阈值后重试：GIT_LOW_SPEED_LIMIT=0 GIT_LOW_SPEED_TIME=600 ./scripts/sync.sh pull" >&2
        return 1
    fi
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

  不带参数进入交互菜单（执行完一项后返回菜单，选 0 退出）。

环境变量：
  SKIP_MIGRATE=0  nas old/new 时执行数据库迁移（默认 1，只同步代码）
  ALLOW_ALL=1     允许 nas all；默认禁止直接 all，按 old → new → migrate 分步
  PUSH_UNTRACKED=1  push 时连未跟踪文件一起提交
  DRY_RUN=1       只打印将要从 NAS 删除的文件，不实际删除
  PRUNE=0         不删除 NAS 上的多余文件
  BASE_IMAGE=...  覆盖 API 镜像的基础镜像源
                  （默认 docker.1ms.run/library/python:3.11-slim）
  DB_HOST/DB_PORT 临时覆盖数据库地址（默认读取 projects/cono_new/deploy/db.env）
  DB_ROOT_PASSWORD  db-status / db-promote 需要的 NAS MySQL root 密码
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
        echo "  0) 退出"
        echo ""
        printf "请选择 [0-7]: "
        if ! read -r choice; then
            echo ""
            exit 0
        fi
        echo ""
        case "$choice" in
            0) exit 0 ;;
            1|2|3|4|5|6|7)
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
                echo "无效选择：${choice}（请输入 0-7）" >&2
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
    help|-h|--help) usage ;;
    "")     menu ;;
    *)      usage; exit 1 ;;
esac
