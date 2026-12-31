"""轻量 C++ OCR 后端：PP-OCRv4 rec(int8) + 自研切行/滑窗 + 名单 CTC + 版面分组。

运行时只调用随程序打包的原生 CLI，不 import rapidocr / onnxruntime / numpy / cv2；
识别进程峰值 RSS 约 30 MiB，不加载检测模型。

分组由原生 CLI 按版面行间距给出 1..N 组，再经名单约束转为 GroupedResult，
公示流程完全复用 ocr.review_dialog.ReviewDialog。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from .grouping import GroupedResult

_ROOT = Path(__file__).resolve().parent.parent / "ocr_mnn"
_CLI_NAME = "ocr_mnn_cli.exe" if sys.platform == "win32" else "ocr_mnn_cli"
_BIN = _ROOT / "bin" / _CLI_NAME
_MODEL = _ROOT / "model" / "rec_w8a.mnn"
_DICT = _ROOT / "model" / "ppocr_keys_v1.txt"


class OcrUnavailable(RuntimeError):
    """原生 OCR 组件缺失或运行失败。"""


def _candidate_roots() -> list[Path]:
    roots = [_ROOT]
    if getattr(sys, "frozen", False):
        # PyInstaller 把可执行程序与 dylib 放进 Contents/Frameworks，
        # 模型/字典等 datas 放进 Contents/Resources。
        exe = Path(sys.executable)
        roots += [exe.parent.parent / "Frameworks" / "ocr_mnn",
                  exe.parent.parent / "Resources" / "ocr_mnn"]
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            roots.append(Path(meipass) / "ocr_mnn")
    return roots


def _find(rel: str, default: Path) -> Path:
    for root in _candidate_roots():
        candidate = root / rel
        if candidate.is_file():
            return candidate
    return default


def _paths():
    # Windows 必须命中 .exe：同目录的 macOS Mach-O "ocr_mnn_cli" 会导致 WinError 193。
    cli = Path(os.environ["OCR_MNN_BIN"]) if "OCR_MNN_BIN" in os.environ else _find("bin/" + _CLI_NAME, _BIN)
    model = Path(os.environ["OCR_MNN_MODEL"]) if "OCR_MNN_MODEL" in os.environ else _find("model/rec_w8a.mnn", _MODEL)
    dictionary = Path(os.environ["OCR_MNN_DICT"]) if "OCR_MNN_DICT" in os.environ else _find("model/ppocr_keys_v1.txt", _DICT)
    return cli, model, dictionary


def _child_env() -> dict[str, str]:
    """Windows 子进程 DLL 搜索路径：把 ocr_mnn/lib 与 bin 临时加入 PATH。

    Windows 的 DLL 搜索只看 exe 同目录与 PATH（不会向上找同级 lib）。
    macOS 用 @rpath，不需要这一步。
    """
    env = os.environ.copy()
    if sys.platform == "win32":
        cli, _, _ = _paths()
        for lib in (cli.parent.parent / "lib", cli.parent):
            if lib.is_dir():
                env["PATH"] = str(lib) + os.pathsep + env.get("PATH", "")
    return env


def available() -> bool:
    """原生 CLI、int8 模型与字典是否齐全。"""
    cli, model, dictionary = _paths()
    return cli.is_file() and model.is_file() and dictionary.is_file()


def recognize_groups(image_paths: list[str], names: list[str]) -> GroupedResult:
    """识别多张手写分组照，返回与 names 下标一一对应的分组结果。

    只认名单内姓名；每人只进一组；未识别或落在组带外的人交公示列表。
    """
    cli, model, dictionary = _paths()
    if not names:
        return GroupedResult()
    if not available():
        raise OcrUnavailable("轻量 OCR 组件缺失（ocr_mnn 可执行程序 / 模型 / 字典）。")
    paths = [p for p in (image_paths or []) if p]
    if not paths:
        raise OcrUnavailable("没有选择图片")

    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8", delete=False) as tf:
        for name in names:
            tf.write(name + "\n")
        names_file = tf.name
    try:
        cmd = [str(cli), "--names-file", names_file,
               "--model", str(model), "--dict", str(dictionary)]
        for p in paths:
            cmd += ["--image", p]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=180,
                                  encoding="utf-8", errors="replace",
                                  env=_child_env())
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise OcrUnavailable(f"OCR 调用失败: {exc}") from exc
    finally:
        try:
            os.unlink(names_file)
        except OSError:
            pass
    if proc.returncode != 0:
        raise OcrUnavailable(f"OCR 运行失败: {(proc.stderr or '').strip()[:300]}")
    try:
        data = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise OcrUnavailable(f"OCR 输出解析失败: {exc}") from exc

    name_to_idx = {n: i for i, n in enumerate(names)}
    result = GroupedResult()
    result.raw_lines = [h["name"] for h in data.get("hits", [])]
    for g, group_names in enumerate(data.get("groups", []), start=1):
        for n in group_names:
            idx = name_to_idx.get(n)
            if idx is not None:
                result.groups.setdefault(g, []).append(idx)
    result.unmatched = [n for n in data.get("rejected", []) if n in name_to_idx]
    return result
