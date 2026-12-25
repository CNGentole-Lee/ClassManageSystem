#!/usr/bin/env bash
# 本地用 Zig 交叉编译 Windows x64 的 ocr_mnn_cli.exe（CI 不编 C++，只校验预编译二进制）。
#
# 用法：
#   ZIG=/path/to/zig MNN_WIN_ROOT=/path/to/mnn-windows JPEG_SRC=/path/to/libjpeg-turbo-3.1.0 \
#       ./build_win_zig.sh
#
# 产物：ocr_mnn/bin/ocr_mnn_cli.exe（静态链接 libjpeg；MNN.dll 随包分发）
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
zig="${ZIG:-zig}"
mnn="${MNN_WIN_ROOT:-}"
jpeg="${JPEG_SRC:-}"
if [ -z "$mnn" ] || [ -z "$jpeg" ]; then
  echo "set MNN_WIN_ROOT (Windows MNN include+lib) and JPEG_SRC (libjpeg-turbo source dir)" >&2
  exit 2
fi
mkdir -p "$root/bin" "$root/build_zig"
work="$root/build_zig"

# 1) 生成 libjpeg-turbo 的 jconfig.h / jconfigint.h（无 SIMD，纯 C 可移植）
cat > "$work/jconfig.h" <<'EOF'
#define JPEG_LIB_VERSION 80
#define LIBJPEG_TURBO_VERSION 3.1.0
#define LIBJPEG_TURBO_VERSION_NUMBER 3001000
#define C_ARITH_CODING_SUPPORTED 1
#define D_ARITH_CODING_SUPPORTED 1
#define MEM_SRCDST_SUPPORTED 1
#ifndef BITS_IN_JSAMPLE
#define BITS_IN_JSAMPLE 8
#endif
#ifdef _WIN32
#undef RIGHT_SHIFT_IS_UNSIGNED
#ifndef __RPCNDR_H__
typedef unsigned char boolean;
#endif
#define HAVE_BOOLEAN
#if !(defined(_BASETSD_H_) || defined(_BASETSD_H))
typedef short INT16;
typedef signed int INT32;
#endif
#define XMD_H
#endif
EOF
cat > "$work/jconfigint.h" <<'EOF'
#define BUILD "local"
#define HIDDEN __attribute__((visibility("hidden")))
#undef inline
#define INLINE inline
#define THREAD_LOCAL _Thread_local
#define PACKAGE_NAME "libjpeg-turbo"
#define VERSION "3.1.0"
#define SIZEOF_SIZE_T 8
#define HAVE_BUILTIN_CTZL 1
#if defined(__has_attribute)
#if __has_attribute(fallthrough)
#define FALLTHROUGH __attribute__((fallthrough));
#else
#define FALLTHROUGH
#endif
#else
#define FALLTHROUGH
#endif
#ifndef BITS_IN_JSAMPLE
#define BITS_IN_JSAMPLE 8
#endif
#undef C_ARITH_CODING_SUPPORTED
#undef D_ARITH_CODING_SUPPORTED
#undef WITH_SIMD
#define C_ARITH_CODING_SUPPORTED 1
#define D_ARITH_CODING_SUPPORTED 1
EOF
sed 's/@COPYRIGHT_YEAR@/2024/' "$jpeg/src/jversion.h.in" > "$work/jversion.h"

# 2) 交叉编译 libjpeg-turbo 静态库（排除 CLI 工具与 SIMD 汇编，加 jsimd_none.c 兜底）
CC="$zig cc -target x86_64-windows-gnu -O2 -I$work -I$jpeg/src"
SRCS=$(ls "$jpeg"/src/*.c | grep -vE "cjpeg\.c|djpeg\.c|jpegtran\.c|rdjpgcom|wrjpgcom|example\.c|turbojpeg|md5|tjbench|/jsimd_[a-z]" \
  | grep -vE "jccolext\.c|jdcolext\.c|jdcol565\.c|jdmrgext\.c|jdmrg565\.c|jstdhuff\.c")
if [ -f "$jpeg/src/jsimd_none.c" ]; then SRCS="$SRCS $jpeg/src/jsimd_none.c"; fi
objs=()
for s in $SRCS; do
  o="$work/$(basename "${s%.c}").o"
  $CC -c "$s" -o "$o"
  objs+=("$o")
done

# 12/16-bit 精度变体（libjpeg-turbo 3.x 需要；清单与上游 CMakeLists 一致）
JPEG16_SOURCES="jcapistd.c jccolor.c jcdiffct.c jclossls.c jcmainct.c jcprepct.c \
jcsample.c jdapistd.c jdcolor.c jddiffct.c jdlossls.c jdmainct.c jdpostct.c \
jdsample.c jutils.c"
JPEG12_SOURCES="$JPEG16_SOURCES jccoefct.c jcdctmgr.c jdcoefct.c jddctmgr.c \
jdmerge.c jfdctfst.c jfdctint.c jidctflt.c jidctfst.c jidctint.c jidctred.c \
jquant1.c jquant2.c"
for s in $JPEG16_SOURCES; do
  $CC -DBITS_IN_JSAMPLE=16 -c "$jpeg/src/$s" -o "$work/j16_$s"
  objs+=("$work/j16_$s")
done
for s in $JPEG12_SOURCES; do
  $CC -DBITS_IN_JSAMPLE=12 -c "$jpeg/src/$s" -o "$work/j12_$s"
  objs+=("$work/j12_$s")
done
"$zig" ar rcs "$work/libjpeg.a" "${objs[@]}"

# 3) 生成 GNU→MSVC 桥接导入库（llvm-dlltool；def 里左边= DLL 导出名/导入名）
"$zig" dlltool -m i386:x86-64 -d "$root/mnn_bridge.def" -l "$work/libMNN_bridge.a" -D MNN.dll

# 4) 交叉编译 ocr_mnn 源码并链接桥接导入库 + libjpeg.a
"$zig" c++ -target x86_64-windows-gnu -std=c++17 -O2 \
  -I"$mnn/include" -I"$work" -I"$jpeg/src" -I"$root" \
  "$root/main.cpp" "$root/pipeline.cpp" "$root/mnn_rec.cpp" \
  "$root/names_file.cpp" "$root/image_decode_fast.cpp" "$root/image_decode_win.cpp" \
  "$work/libjpeg.a" "$work/libMNN_bridge.a" -lole32 -luuid \
  -o "$root/bin/ocr_mnn_cli.exe"
shasum -a 256 "$root/bin/ocr_mnn_cli.exe"
# 随包分发 MNN.dll（Dynamic/MD 构建；运行时需系统已装 VC++ 2015-2022 Redistributable）
dll="$mnn/lib/x64/Release/Dynamic/MD/MNN.dll"
if [ -f "$dll" ]; then
  mkdir -p "$root/lib"
  cp "$dll" "$root/lib/MNN.dll"
  echo "bundled: $root/lib/MNN.dll"
fi
echo "built: $root/bin/ocr_mnn_cli.exe"
