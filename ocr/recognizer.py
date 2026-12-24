"""RapidOCR 封装 —— 识别图片里的文字行，返回 GroupLine 列表。

依赖随程序内置（requirements.txt / 打包 spec 都包含 rapidocr + onnxruntime）：
开箱即用，用户无需单独选装。仍保留延迟导入，避免启动时加载 ONNX 运行时。

选型与许可见 .workbuddy/dev-notes/ocr-grouping-plan.md：
RapidOCR 3.x，Apache-2.0（代码与随包 PP-OCRv6 模型均是）。

多图：recognize_many() 一次加载模型、逐张识别，并按页给 y 加固定偏移，
这样直接交给 parse_lines() 就能按「页序 → 页内行序」合并成同一套分组。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from .grouping import GroupLine

if TYPE_CHECKING:
    pass

#: 每张图的 y 坐标偏移量；远大于任何一页的像素高度，保证页间不交错。
_PAGE_GAP = 1_000_000.0

_engine = None


class OcrUnavailable(RuntimeError):
    """OCR 依赖缺失或识别失败。"""


def available() -> bool:
    """当前环境能否使用 OCR（内置的 rapidocr + onnxruntime 是否完整）。"""
    try:
        import rapidocr  # noqa: F401
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return True


def _get_engine():
    """延迟创建并复用引擎：多图识别时只加载一次 ONNX 模型。"""
    global _engine
    if _engine is None:
        try:
            from rapidocr import RapidOCR
        except ImportError as exc:
            raise OcrUnavailable(
                "OCR 组件缺失（rapidocr / onnxruntime）。请重新安装程序；"
                "从源码运行请执行 pip install -r requirements.txt（Python 3.11+）。") from exc
        try:
            _engine = RapidOCR()
        except Exception as exc:                          # noqa: BLE001
            raise OcrUnavailable(f"OCR 初始化失败: {exc}") from exc
    return _engine


def _recognize_one(engine, image_path: str) -> list[GroupLine]:
    if not image_path or not os.path.isfile(image_path):
        raise OcrUnavailable(f"图片不存在: {image_path}")
    try:
        result = engine(image_path)
    except Exception as exc:                              # noqa: BLE001
        raise OcrUnavailable(f"OCR 识别失败: {exc}") from exc
    lines: list[GroupLine] = []
    # RapidOCR 的 scores/boxes 是 numpy 数组，不能用 `or []`（数组真值有歧义），
    # 必须显式判 None。
    txts = getattr(result, "txts", None)
    scores = getattr(result, "scores", None)
    boxes = getattr(result, "boxes", None)
    txts = list(txts) if txts is not None else []
    for i, text in enumerate(txts):
        box = boxes[i] if boxes is not None and i < len(boxes) else None
        x = y = 0.0
        if box is not None and len(box):
            try:
                x = min(float(p[0]) for p in box)
                y = min(float(p[1]) for p in box)
            except (TypeError, ValueError, IndexError):
                pass
        score = float(scores[i]) if scores is not None and i < len(scores) else 0.0
        lines.append(GroupLine(text=str(text), x=x, y=y, score=score))
    return lines


def recognize(image_path: str) -> list[GroupLine]:
    """识别一张图片，返回带坐标的文字行（按 OCR 原始顺序，排序交给 parse_lines）。"""
    return _recognize_one(_get_engine(), image_path)


def recognize_many(image_paths: list[str]) -> list[GroupLine]:
    """按顺序识别多张图片，合并为一套带页偏移的文字行。

    第二张照片往往从「⑤」或重新编号的「①」开始；页偏移只保证行序，
    组号仍由 parse_lines() 按组头出现顺序连续分配（1..N）。
    """
    paths = [p for p in (image_paths or []) if p]
    if not paths:
        raise OcrUnavailable("没有选择图片")
    engine = _get_engine()
    merged: list[GroupLine] = []
    for page, path in enumerate(paths):
        for ln in _recognize_one(engine, path):
            merged.append(GroupLine(ln.text, y=ln.y + page * _PAGE_GAP,
                                    x=ln.x, score=ln.score))
    return merged


def recognize_pages(image_paths: list[str]) -> list[list[list[GroupLine]]]:
    """多图 × 多 pass 识别：返回 pages[页][pass] = GroupLine 列表。

    C++ 图像前端（ocr_native/bin/ocr_prep）生成去横线 / 自适应二值化 / 保真
    增强三份图；二进制缺失时退化为只识别原图。所有 pass 共用同一个模型实例。
    """
    from . import preprocess
    import shutil
    import tempfile

    paths = [p for p in (image_paths or []) if p]
    if not paths:
        raise OcrUnavailable("没有选择图片")
    engine = _get_engine()
    pages: list[list[list[GroupLine]]] = []
    for page, path in enumerate(paths):
        work = tempfile.mkdtemp(prefix="cm_ocr_pages_")
        try:
            enhanced = preprocess.prepare(path, work)
            passes = [path] + enhanced
            page_out = []
            for img in passes:
                lines = _recognize_one(engine, img)
                page_out.append([
                    GroupLine(ln.text, y=ln.y + page * _PAGE_GAP,
                              x=ln.x, score=ln.score)
                    for ln in lines
                ])
            pages.append(page_out)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    return pages
