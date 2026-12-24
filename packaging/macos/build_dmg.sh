#!/usr/bin/env bash
# 生成带「拖动到应用程序」背景的 macOS DMG（WorkBuddy 安装盘同款）。
#
# 用法：
#   bash packaging/macos/build_dmg.sh <ClassManageSystem.app> <output.dmg>
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY=""
for cand in "$ROOT/.conda/bin/python" "$ROOT/.venv/bin/python" python3; do
    if [ -x "$cand" ] || command -v "$cand" >/dev/null 2>&1; then PY="$cand"; break; fi
done
[ -n "$PY" ] || { echo "[x] no python" >&2; exit 1; }
"$PY" "$ROOT/packaging/macos/build_dmg.py" "${1:-$ROOT/dist/ClassManageSystem.app}" \
    "${2:-$ROOT/dist/ClassManageSystem-$("$PY" "$ROOT/tools/_version.py").dmg}"
