#!/usr/bin/env bash
# 编译 ocr_prep（macOS / Linux，无需 CMake 与第三方库）
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$root/bin"
c++ -std=c++17 -O2 -Wall -Wextra "$root/src/ocr_prep.cpp" -o "$root/bin/ocr_prep"
echo "built: $root/bin/ocr_prep"
