#!/usr/bin/env bash
# 编译轻量 MNN 识别 CLI（macOS）。
# 用法：MNN_ROOT=/path/to/mnn ./build_macos.sh
# 期望 $MNN_ROOT/include/MNN/*.hpp 与 $MNN_ROOT/lib/libMNN.dylib
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
mnn="${MNN_ROOT:-}"
if [ -z "$mnn" ]; then
  echo "set MNN_ROOT to a directory containing include/MNN and lib/libMNN.dylib" >&2
  exit 2
fi
mkdir -p "$root/bin"
jpeg="${JPEG_ROOT:-$(brew --prefix jpeg-turbo 2>/dev/null || brew --prefix 2>/dev/null || echo /opt/homebrew)}"
CXX="${CXX:-clang++}"
"$CXX" -std=c++17 -O2 -Wall -Wextra \
    -I"$mnn/include" -I"$jpeg/include" -I"$root" \
    "$root/main.cpp" "$root/pipeline.cpp" "$root/mnn_rec.cpp" \
    "$root/image_decode_fast.cpp" "$root/names_file.cpp" \
    "$root/image_decode_macos.mm" \
    "$mnn/lib/libMNN.dylib" -L"$jpeg/lib" -ljpeg \
    -Wl,-rpath,@loader_path/../lib \
    -framework Foundation -framework ImageIO -framework CoreGraphics \
    -o "$root/bin/ocr_mnn_cli"
# 把运行时 dylib 随包放入 ocr_mnn/lib，并改成相对 @rpath（打包进 .app 后可独立运行）
mkdir -p "$root/lib"
cp "$mnn/lib/libMNN.dylib" "$root/lib/libMNN.dylib"
[ -f "$jpeg/lib/libjpeg.8.dylib" ] && cp "$jpeg/lib/libjpeg.8.dylib" "$root/lib/libjpeg.8.dylib" || true
install_name_tool -id @rpath/libMNN.dylib "$root/lib/libMNN.dylib" 2>/dev/null || true
if [ -f "$root/lib/libjpeg.8.dylib" ]; then
  install_name_tool -id @rpath/libjpeg.8.dylib "$root/lib/libjpeg.8.dylib" 2>/dev/null || true
  install_name_tool -change "$jpeg/opt/jpeg-turbo/lib/libjpeg.8.dylib" @rpath/libjpeg.8.dylib "$root/bin/ocr_mnn_cli" 2>/dev/null || true
  install_name_tool -change /opt/homebrew/opt/jpeg-turbo/lib/libjpeg.8.dylib @rpath/libjpeg.8.dylib "$root/bin/ocr_mnn_cli" 2>/dev/null || true
fi
# install_name_tool 会使 Apple Silicon 的 ad-hoc 签名失效，需重签
codesign -f -s - "$root/lib/libMNN.dylib" 2>/dev/null || true
[ -f "$root/lib/libjpeg.8.dylib" ] && codesign -f -s - "$root/lib/libjpeg.8.dylib" 2>/dev/null || true
codesign -f -s - "$root/bin/ocr_mnn_cli" 2>/dev/null || true
echo "built: $root/bin/ocr_mnn_cli"
