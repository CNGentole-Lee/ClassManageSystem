#!/usr/bin/env bash
# 准备 ocr_mnn 随包资产：PP-OCRv4 rec 字典、int8 权重量化模型、MNN/libjpeg 动态库。
# 均来自公开仓库（Apache-2.0 / libjpeg-turbo），不含任何名单或学生数据。
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$root/model" "$root/lib"
BASE='https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.10.0'

if [ ! -f "$root/model/ppocr_keys_v1.txt" ]; then
  curl --http1.1 -sSL --fail -o "$root/model/ppocr_keys_v1.txt" \
    "$BASE/paddle/PP-OCRv4/rec/ch_PP-OCRv4_rec_mobile/ppocr_keys_v1.txt"
fi
if [ ! -f "$root/model/rec_fp32.mnn" ]; then
  curl --http1.1 -sSL --fail -o "$root/model/rec_fp32.mnn" \
    "$BASE/mnn/PP-OCRv4/rec/ch_PP-OCRv4_rec_mobile.mnn"
fi
if [ ! -f "$root/model/rec_w8a.mnn" ]; then
  PY="${PYTHON:-python3}"
  "$PY" - "$root/model/rec_fp32.mnn" "$root/model/rec_w8a.mnn" <<'PY'
import sys, os
try:
    import MNN, _tools
except ImportError as exc:
    raise SystemExit("需要安装 MNN Python 包（含 _tools.mnnconvert）: pip install MNN==3.6.0") from exc
_tools.mnnconvert(["mnnconvert", "-f", "MNN", "--modelFile", sys.argv[1],
                   "--MNNModel", sys.argv[2], "--bizCode", "MNN",
                   "--weightQuantBits", "8", "--weightQuantAsymmetric"])
print("quantized:", os.path.getsize(sys.argv[2]), "bytes")
PY
fi
echo "assets ready in $root/model"
