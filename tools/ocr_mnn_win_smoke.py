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
    "AAIAAIdpAAQAAAABAAAATgAAAAAAAABIAAAAAQAAAEgAAAABAAOgAQADAAAAAQABAACgAgAEAAAAAQAAAUCgAwAEAAAAAQAA"
    "AGAAAAAA/+0AOFBob3Rvc2hvcCAzLjAAOEJJTQQEAAAAAAAAOEJJTQQlAAAAAAAQ1B2M2Y8AsgTpgAmY7PhCfv/AABEIAGAB"
    "QAMBIgACEQEDEQH/xAAfAAABBQEBAQEBAQAAAAAAAAAAAQIDBAUGBwgJCgv/xAC1EAACAQMDAgQDBQUEBAAAAX0BAgMABBEF"
    "EiExQQYTUWEHInEUMoGRoQgjQrHBFVLR8CQzYnKCCQoWFxgZGiUmJygpKjQ1Njc4OTpDREVGR0hJSlNUVVZXWFlaY2RlZmdo"
    "aWpzdHV2d3h5eoOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4eLj5OXm5+jp"
    "6vHy8/T19vf4+fr/xAAfAQADAQEBAQEBAQEBAAAAAAAAAQIDBAUGBwgJCgv/xAC1EQACAQIEBAMEBwUEBAABAncAAQIDEQQF"
    "ITEGEkFRB2FxEyIygQgUQpGhscEJIzNS8BVictEKFiQ04SXxFxgZGiYnKCkqNTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZn"
    "aGlqc3R1dnd4eXqCg4SFhoeIiYqSk5SVlpeYmZqio6Slpqeoqaqys7S1tre4ubrCw8TFxsfIycrS09TV1tfY2dri4+Tl5ufo"
    "6ery8/T19vf4+fr/2wBDAAYGBgYGBgoGBgoOCgoKDhIODg4OEhcSEhISEhccFxcXFxcXHBwcHBwcHBwiIiIiIiInJycnJyws"
    "LCwsLCwsLCz/2wBDAQcHBwsKCxMKChMuHxofLi4uLi4uLi4uLi4uLi4uLi4uLi4uLi4uLi4uLi4uLi4uLi4uLi4uLi4uLi4u"
    "Li4uLi7/3QAEABT/2gAMAwEAAhEDEQA/APlWiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKK"
    "KKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooA//0PlWiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKK"
    "KKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooA//0flWiiigAooooAKKKKACiiigAooooAKK"
    "KKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooA//0vlWiiigAooooAKK"
    "KKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooAKKKKACiiigAooooA//"
    "0/qmiivI/jR4n1zwn4Th1Pw/cfZrh7yOIvsR8oySEjDqw6qO2aunTc3Zdm/uVxNnrlFfAH/C7fif/wBBf/yXt/8A41X1T8HP"
    "Eut+KvCB1TX7j7Tci6kj37ET5VCkDCKo7ntWbdrGkKbkpNdFf8Uv1PVqKKKZAUUUUAFFFFABRRRQAUUUUAFFFfAH/C7fif8A"
    "9Bf/AMl7f/41QB9/0V8ufBf4jeMvFniybTPEF/8AabdLOSUJ5USYdXjAOURT0Y98V9R1EKik5JdHb8E/1HYKKKKsQUUUUAFF"
    "FFABRRRQAUUUUAFFfK3xj+JHjTwr4vGl6Bf/AGa2NrHJs8mF/mYsCcujHsO9eU/8Lt+J/wD0F/8AyXt//jVNqxFOopq67tfc"
    "7H3/AEUUUiwooooAKKKKACiiigAooooA/9T6pooooAKKKKACiiigAooooAKKKKACiiigAooooAK5X/hBPBH/AEAdN/8AASH/"
    "AOIrqqKAMTTvDPhzR5zdaRplnZzFShkggjiYqSCRlVBxkDj2rboopWAKKKKYBRRRQAUUUUAFFFFABRRRQBh6j4Y8Navcfa9W"
    "0uzvJtoXzJ4I5H2joNzKTgZ6VR/4QTwR/wBAHTf/AAEh/wDiK6qigSVtgooooGFFFFABRRRQAUUUUAFFFFAH/9k="
)

ASSETS = [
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
                    help="检查 PyInstaller 打包目录（MNN 已静态链入 CLI）")
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    required = list(ASSETS)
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
        if sys.platform == "win32":
            check("MSVC-built ocr_mnn_cli.exe present",
                  os.path.isfile(os.path.join(root, "ocr_mnn", "bin", "ocr_mnn_cli.exe")),
                  "run the MSVC build step first")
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
               "--dict", dictionary, "--image", image, "--width", "200"]
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, env=env)
            try:
                out, err = proc.communicate(timeout=45)
                code = proc.returncode
            except subprocess.TimeoutExpired:
                proc.kill()
                out, err = proc.communicate()
                print("    CLI stderr before timeout:", (err or b"").decode("utf-8", "replace")[-1500:])
                check("real ocr_mnn_cli.exe exits 0", False, "timeout after 45s")
                print("\nFAILED: Windows OCR native CLI hung")
                return 1
        except OSError as exc:
            check("real ocr_mnn_cli.exe executes", False, repr(exc))
            print("\nFAILED: Windows OCR native CLI did not run")
            return 1

        stderr = (err or b"").decode("utf-8", "replace")
        stdout = (out or b"").decode("utf-8", "replace")
        # Windows 访问违规常见于 -1073741819 / 3221225477；Git Bash 映射为 139
        hint = " (access violation / SIGSEGV 139?)" if code in (-1073741819, 3221225477, 139) else ""
        check("real ocr_mnn_cli.exe exits 0", code == 0,
              f"exit={code}{hint}; stderr={stderr.strip()[:500]}")
        if stderr.strip():
            print("    CLI stderr:", stderr.strip()[:500])
        if code != 0:
            print("\nFAILED: Windows OCR native regression")
            return 1

        try:
            payload = json.loads(stdout.strip().splitlines()[-1])
            ok = all(k in payload for k in ("windows", "rss_mb", "groups", "hits", "rejected"))
            check("real CLI emits valid JSON", ok)
            check("real inference stayed lightweight", int(payload.get("rss_mb", 999)) < 200,
                  f"rss_mb={payload.get('rss_mb')}")
        except (ValueError, IndexError) as exc:
            check("real CLI emits valid JSON", False, repr(exc))

        # 关键：走一遍 Python 后端的真实调用链（mnn_backend._paths + subprocess）。
        # 直接执行 .exe 通过但 Python 选错文件（如误选 macOS Mach-O 的
        # ocr_mnn/bin/ocr_mnn_cli → WinError 193）正是 5.2.1 班级机的故障。
        if args.packaged:
            check("no macOS Mach-O CLI in packaged dir",
                  not os.path.isfile(os.path.join(root, "ocr_mnn", "bin", "ocr_mnn_cli")))
        os.environ["OCR_MNN_BIN"] = exe
        os.environ["OCR_MNN_MODEL"] = model
        os.environ["OCR_MNN_DICT"] = dictionary
        if _ROOT not in sys.path:
            sys.path.insert(0, _ROOT)
        try:
            from ocr import mnn_backend
            cli_path, _, _ = mnn_backend._paths()
            check("python backend selects .exe", cli_path.name == "ocr_mnn_cli.exe", str(cli_path))
            check("python backend available()", mnn_backend.available())
            res = mnn_backend.recognize_groups([image], ["测试甲", "测试乙", "测试丙", "测试丁", "测试戊"])
            check("python backend recognize_groups runs", res is not None)
        except Exception as exc:                       # noqa: BLE001
            check("python backend recognize_groups runs", False, repr(exc))

    print("\n" + ("ALL PASSED" if not failures else f"FAILED: {failures}"))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
