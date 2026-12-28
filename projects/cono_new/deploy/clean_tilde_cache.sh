#!/bin/bash
# 删除项目跟踪表下所有以 ~ 开头的缓存文件（递归，仅普通文件）。
# Office / 同步临时文件常见形式：~~xxx、~$xxx.docx、~WRL0001.tmp。
# 默认只预演；加 --yes 才实际删除。
# 需要同时清理 project_document 索引时，用：
#   python manage.py clean_project_temp_files --apply
set -euo pipefail

ROOT="/volume1/CompanyFiles/项目跟踪表"
APPLY=0

for arg in "$@"; do
  case "$arg" in
    --yes|-y) APPLY=1 ;;
    -h|--help)
      cat <<EOF
用法: $0 [--yes] [目录]
  默认目录: $ROOT
  不加 --yes 只列出将删除的文件。
EOF
      exit 0
      ;;
    -*) echo "未知参数: $arg" >&2; exit 2 ;;
    *) ROOT="$arg" ;;
  esac
done

[ -d "$ROOT" ] || { echo "目录不存在: $ROOT" >&2; exit 1; }

files=()
while IFS= read -r -d '' f; do
  files+=("$f")
done < <(find "$ROOT" -type f -name '~*' -print0)

if [ "${#files[@]}" -eq 0 ]; then
  echo "没有找到以 ~ 开头的缓存文件。"
  exit 0
fi

echo "找到 ${#files[@]} 个以 ~ 开头的文件："
printf '  %s\n' "${files[@]}"

if [ "$APPLY" -ne 1 ]; then
  echo
  echo "预演模式，未删除。确认后执行：$0 --yes"
  exit 0
fi

printf '%s\0' "${files[@]}" | xargs -0 rm -f --
echo "已删除 ${#files[@]} 个文件。"
