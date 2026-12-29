"""Windows OCR 原生组件真实回归测试（捕获 139 / 缺 DLL / 缺资产 / ABI 崩溃）。

为什么要它
    ocr_mnn_check.py 只喂假 CLI，根本不会加载 MNN.dll 与模型，
    所以 Windows 上 ocr_mnn_cli.exe 的 139 / 访问违规 / 缺 DLL 全部逃过 CI。
    本脚本直接运行随仓库提交的预编译 Windows 可执行程序做一次真实推理，
    找不到资产或进程非 0 退出立即判红。

用法：
    python tools/ocr_mnn_win_smoke.py                       # 源码树
    python tools/ocr_mnn_win_smoke.py --root dist/ClassManageSystem/_internal --packaged
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)

#: 纯合成 JPEG（白底 + 三行黑色方块笔画），不含任何真实姓名或照片
SMOKE_JPEG_B64 = (
    "/9j/4AAQSkZJRgABAQAASABIAAD/4QCARXhpZgAATU0AKgAAAAgABAEaAAUAAAABAAAAPgEbAAUAAAABAAAARgEoAAMAAAAB"
    "AAIAAIdpAAQAAAABAAAATgAAAAAAAABIAAAAAQAAAEgAAAABAAOgAQADAAAAAQABAACgAgAEAAAAAQAAAMigAwAEAAAAAQAA"
    "AEsAAAAA/+0AOFBob3Rvc2hvcCAzLjAAOEJJTQQEAAAAAAAAOEJJTQQlAAAAAAAQ1B2M2Y8AsgTpgAmY7PhCfv/AABEIAEsA"
    "yAMBIgACEQEDEQH/xAAfAAABBQEBAQEBAQAAAAAAAAAAAQIDBAUGBwgJCgv/xAC1EAACAQMDAgQDBQUEBAAAAX0BAgMABBEF"
    "EiExQQYTUWEHInEUMoGRoQgjQrHBFVLR8CQzYnKCCQoWFxgZGiUmJygpKjQ1Njc4OTpDREVGR0hJSlNUVVZXWFlaY2RlZmdo"
    "aWpzdHV2d3h5eoOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4eLj5OXm5+jp"
    "6vHy8/T19vf4+fr/xAAfAQADAQEBAQEBAQEBAAAAAAAAAQIDBAUGBwgJCgv/xAC1EQACAQIEBAMEBwUEBAABAncAAQIDEQQF"
    "ITEGEkFRB2FxEyIygQgUQpGhscEJIzNS8BVictEKFiQ04SXxFxgZGiYnKCkqNTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZn"
    "aGlqc3R1dnd4eXqCg4SFhoeIiYqSk5SVlpeYmZqio6Slpqeoqaqys7S1tre4ubrCw8TFxsfIycrS09TV1tfY2dri4+Tl5ufo"
    "6ery8/T19vf4+fr/2wBDAAwMDAwMDBQMDBQdFBQUHScdHR0dJzEnJycnJzE7MTExMTExOzs7Ozs7OztHR0dHR0dTU1NTU11d"
    "XV1dXV1dXV3/2wBDAQ4PDxgWGCgWFihhQjZCYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFhYWFh"
    "YWFhYWH/3QAEAA3/2gAMAwEAAhEDEQA/APKqKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAoo"
    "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"
)

ASSETS = [
    "ocr_mnn/lib/MNN.dll",
    "ocr_mnn/model/rec_w8a.mnn",
    "ocr_mnn/model/ppocr_keys_v1.txt",
]

failures = []


def check(label, ok, detail=""):
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def _manifest_hashes():
    path = os.path.join(_ROOT, "data", "ocr_mnn_manifest.py")
    if not os.path.isfile(path):
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        text = fh.read()
    return dict(re.findall(r'"([^"]+)":\s*\("([0-9a-f]{64})"', text))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=_ROOT, help="资产根目录（默认仓库根）")
    ap.add_argument("--packaged", action="store_true",
                    help="检查 PyInstaller 打包目录（MNN.dll 必须在 bin 旁）")
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    required = list(ASSETS)
    if args.packaged:
        required += ["ocr_mnn/bin/MNN.dll", "ocr_mnn/bin/jpeg62.dll"]
    assets = {}
    for rel in required:
        p = os.path.join(root, *rel.split("/"))
        assets[rel] = p
        check(f"asset present: {rel}", os.path.isfile(p), p if not os.path.isfile(p) else "")
    if failures:
        print("\n" + "FAILED: missing OCR assets (build/packaging regression)")
        return 1

    if not args.packaged:
        # ocr_mnn_cli.exe 由 Windows CI 用 MSVC 编译，不入库、不固定哈希
        check("MSVC-built ocr_mnn_cli.exe present",
              os.path.isfile(os.path.join(root, "ocr_mnn", "bin", "ocr_mnn_cli.exe")),
              "run the MSVC build step first")
        check("jpeg62.dll bundled", os.path.isfile(os.path.join(root, "ocr_mnn", "lib", "jpeg62.dll")))
        pinned = _manifest_hashes()
        for rel, want in pinned.items():
            if not rel.startswith("ocr_mnn/"):
                continue
            p = os.path.join(_ROOT, *rel.split("/"))
            if not os.path.isfile(p):
                check(f"manifest asset present: {rel}", False)
                continue
            got = hashlib.sha256(open(p, "rb").read()).hexdigest()
            check(f"manifest hash: {rel}", got == want, f"{got[:12]} vs {want[:12]}")

    if sys.platform != "win32":
        print("[SKIP] real CLI execution (Windows-only; asset checks above still ran)")
        print("\n" + ("ALL PASSED" if not failures else f"FAILED: {failures}"))
        return 1 if failures else 0

    exe = os.path.join(root, "ocr_mnn", "bin", "ocr_mnn_cli.exe")
    model = assets["ocr_mnn/model/rec_w8a.mnn"]
    dictionary = assets["ocr_mnn/model/ppocr_keys_v1.txt"]

    with tempfile.TemporaryDirectory(prefix="ocr_smoke_") as tmp:
        image = os.path.join(tmp, "smoke.jpg")
        with open(image, "wb") as fh:
            fh.write(base64.b64decode(SMOKE_JPEG_B64))
        names_file = os.path.join(tmp, "names.txt")
        with open(names_file, "w", encoding="utf-8") as fh:
            for n in ("测试甲", "测试乙", "测试丙", "测试丁", "测试戊"):
                fh.write(n + "\n")

        env = os.environ.copy()
        env["OCR_MNN_DEBUG"] = "1"  # main.cpp 打印 engine.init 阶段，便于定位 139
        if not args.packaged:
            # 与 ocr/mnn_backend._child_env() 一致：源码树把 lib 加进 PATH
            lib = os.path.join(root, "ocr_mnn", "lib")
            env["PATH"] = lib + os.pathsep + env.get("PATH", "")

        cmd = [exe, "--names-file", names_file, "--model", model,
               "--dict", dictionary, "--image", image]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120,
                                  encoding="utf-8", errors="replace", env=env)
        except (OSError, subprocess.TimeoutExpired) as exc:
            check("real ocr_mnn_cli.exe executes", False, repr(exc))
            print("\nFAILED: Windows OCR native CLI did not run")
            return 1

        code = proc.returncode
        # Windows 访问违规常见于 -1073741819 / 3221225477；Git Bash 映射为 139
        hint = " (access violation / SIGSEGV 139?)" if code in (-1073741819, 3221225477, 139) else ""
        check("real ocr_mnn_cli.exe exits 0", code == 0,
              f"exit={code}{hint}; stderr={(proc.stderr or '').strip()[:500]}")
        if (proc.stderr or "").strip():
            print("    CLI stderr:", (proc.stderr or "").strip()[:500])
        if code != 0:
            print("\nFAILED: Windows OCR native regression")
            return 1

        try:
            payload = json.loads(proc.stdout.strip().splitlines()[-1])
            ok = all(k in payload for k in ("windows", "rss_mb", "groups", "hits", "rejected"))
            check("real CLI emits valid JSON", ok)
            check("real inference stayed lightweight", int(payload.get("rss_mb", 999)) < 200,
                  f"rss_mb={payload.get('rss_mb')}")
        except (ValueError, IndexError) as exc:
            check("real CLI emits valid JSON", False, repr(exc))

    print("\n" + ("ALL PASSED" if not failures else f"FAILED: {failures}"))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
