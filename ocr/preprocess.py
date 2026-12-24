"""调用 ocr_native 的 C++ 图像前端，生成多 pass 增强图。

二进制只处理灰度字节（PGM），图片编解码交给已内置的 opencv-python-headless；
这样 C++ 侧零第三方库、跨平台、易开源（Apache-2.0），也不会因环境缺库而崩。
二进制缺失或执行失败时安静返回空列表，调用方直接用原图，功能不中断。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

TIMEOUT = 30


def binary_path() -> str | None:
    """定位 ocr_prep 可执行文件或返回 None。"""
    env = os.environ.get("OCR_PREP_BIN")
    if env and os.path.isfile(env):
        return env
    name = "ocr_prep.exe" if os.name == "nt" else "ocr_prep"
    roots = []
    if getattr(sys, "frozen", False):
        roots.append(getattr(sys, "_MEIPASS", ""))
        roots.append(os.path.dirname(sys.executable))
    from infra.paths import repo_root
    roots.append(repo_root())
    for root in roots:
        if not root:
            continue
        for rel in (os.path.join("ocr_native", "bin", name), name,
                    os.path.join("bin", name)):
            cand = os.path.join(root, rel)
            if os.path.isfile(cand):
                return cand
    found = shutil.which(name)
    return found or None


def available() -> bool:
    return binary_path() is not None


def _read_gray(path: str):
    import cv2
    img = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise OSError("cannot decode image")
    return img


def _write_pgm(path: str, img) -> None:
    h, w = img.shape
    with open(path, "wb") as fh:
        fh.write(f"P5\n{w} {h}\n255\n".encode("ascii"))
        fh.write(img.tobytes())


def _read_pgm(path: str, out_png: str) -> bool:
    import cv2
    with open(path, "rb") as fh:
        magic = fh.readline().strip()
        if magic != b"P5":
            return False
        while True:
            line = fh.readline()
            if line.startswith(b"#"):
                continue
            w, h = map(int, line.split())
            break
        maxval = int(fh.readline().strip())
        if maxval != 255:
            return False
        data = fh.read(w * h)
    if len(data) != w * h:
        return False
    import numpy as np
    img = np.frombuffer(data, dtype=np.uint8).reshape((h, w))
    return bool(cv2.imwrite(out_png, img))


def prepare(image_path: str, work_dir: str) -> list[str]:
    """返回多份增强图的 png 路径（含 pass0/pass1/pass2）；失败返回 []。

    work_dir 由调用方管理，等所有 pass 都识别完再清理，避免返回失效路径。
    """
    exe = binary_path()
    if not exe or not image_path or not os.path.isfile(image_path):
        return []
    try:
        os.makedirs(work_dir, exist_ok=True)
        img = _read_gray(image_path)
        pgm = os.path.join(work_dir, "in.pgm")
        prefix = os.path.join(work_dir, "pass")
        _write_pgm(pgm, img)
        proc = subprocess.run([exe, pgm, prefix], capture_output=True,
                              text=True, timeout=TIMEOUT, check=True)
        info = json.loads(proc.stdout.strip().splitlines()[-1])
        outs = []
        for idx, src in enumerate(info.get("passes", [])):
            png = os.path.join(work_dir, f"enhanced_{idx}.png")
            if _read_pgm(src, png):
                outs.append(png)
        return outs
    except Exception:                                      # noqa: BLE001
        return []
