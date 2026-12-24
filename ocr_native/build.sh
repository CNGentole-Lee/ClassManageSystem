#!/usr/bin/env bash
# 编译 ocr_prep 并运行 C++ 单元测试（macOS / Linux，无需 CMake 与第三方库）
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$root/bin"
CXX="${CXX:-c++}"
flags=(-std=c++17 -O2 -Wall -Wextra -I"$root/include")
"$CXX" "${flags[@]}" \
    "$root/src/image.cpp" "$root/src/integral.cpp" \
    "$root/src/filters.cpp" "$root/src/geometry.cpp" \
    "$root/src/pipeline.cpp" "$root/src/main.cpp" \
    -o "$root/bin/ocr_prep"
echo "built: $root/bin/ocr_prep"
"$CXX" "${flags[@]}" \
    "$root/src/image.cpp" "$root/src/integral.cpp" \
    "$root/src/filters.cpp" "$root/src/geometry.cpp" \
    "$root/src/pipeline.cpp" "$root/tests/test_ocr_prep.cpp" \
    -o "$root/bin/ocr_prep_test"
"$root/bin/ocr_prep_test"
