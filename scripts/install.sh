#!/bin/bash
# 安装 Web Bookmarks Plus Alfred workflow。
# 默认先构建，再交给 Alfred 导入 .alfredworkflow 包。
# 导入后：输入 bm 或按 ⌥⌘B → 搜索书签 → 按 Enter 或修饰键直接用对应浏览器打开。
set -euo pipefail

usage() {
  cat <<'EOF'
用法: bash scripts/install.sh [选项]

选项:
  --no-build     不重新构建，直接导入已有的 dist/Web-Bookmarks-Plus.alfredworkflow
  --print-only   只构建/输出安装包路径，不调用 open 交给 Alfred
  -h, --help     显示本帮助
EOF
}

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
PACKAGE="$ROOT_DIR/dist/Web-Bookmarks-Plus.alfredworkflow"

BUILD=1
PRINT_ONLY=0
for arg in "$@"; do
  case "$arg" in
    -h|--help)
      usage
      exit 0
      ;;
    --no-build)
      BUILD=0
      ;;
    --print-only)
      PRINT_ONLY=1
      ;;
    *)
      echo "未知参数：$arg" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ "$BUILD" == "1" ]]; then
  /usr/bin/python3 "$SCRIPT_DIR/build_workflow.py"
fi

if [[ ! -f "$PACKAGE" ]]; then
  echo "找不到安装包：$PACKAGE" >&2
  echo "请先运行：python3 scripts/build_workflow.py" >&2
  exit 1
fi

if [[ "$PRINT_ONLY" == "1" ]]; then
  echo "$PACKAGE"
  exit 0
fi

if [[ ! -d "/Applications/Alfred 5.app" && ! -d "/Applications/Alfred 4.app" && ! -d "$HOME/Applications/Alfred 5.app" ]]; then
  echo "未在 /Applications 找到 Alfred 5，但仍尝试交给系统打开：$PACKAGE"
fi

open "$PACKAGE"
echo "已交给 Alfred 导入：$PACKAGE"
echo "如果 Alfred 弹出确认窗口，请点击 Install；随后在 Alfred 里输入 bm 或按 ⌥⌘B，在书签结果上按 Enter 或 ⌥/⌃/⌘/⇧/fn 即可用对应浏览器直接打开。"
