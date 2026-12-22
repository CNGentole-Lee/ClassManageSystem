"""RapidOCR 封装 —— 识别图片里的文字行，返回 GroupLine 列表。

依赖随程序内置（requirements.txt / 打包 spec 都包含 rapidocr + onnxruntime）：
开箱即用，用户无需单独选装。仍保留延迟导入，避免启动时加载 ONNX 运行时。

选型与许可见 .workbuddy/dev-notes/ocr-grouping-plan.md：
RapidOCR 3.x，Apache-2.0（代码与随包 PP-OCRv6 模型均是）。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from .grouping import GroupLine

if TYPE_CHECKING:
    pass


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


def recognize(image_path: str) -> list[GroupLine]:
    """识别一张图片，返回带坐标的文字行（按 OCR 原始顺序，排序交给 parse_lines）。"""
    if not image_path or not os.path.isfile(image_path):
        raise OcrUnavailable(f"图片不存在: {image_path}")
    try:
        from rapidocr import RapidOCR
    except ImportError as exc:
        raise OcrUnavailable(
            "OCR 组件缺失（rapidocr / onnxruntime）。请重新安装程序；"
            "从源码运行请执行 pip install -r requirements.txt（Python 3.11+）。") from exc
    try:
        engine = RapidOCR()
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
