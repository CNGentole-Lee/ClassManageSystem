"""RapidOCR 封装 —— 识别图片里的文字行，返回 GroupLine 列表。

依赖随程序内置（requirements.txt / 打包 spec 都包含 rapidocr + onnxruntime）：
开箱即用，用户无需单独选装。仍保留延迟导入，避免启动时加载 ONNX 运行时。

选型与许可见 .workbuddy/dev-notes/ocr-grouping-plan.md：
RapidOCR 3.x，Apache-2.0（代码与随包 PP-OCRv6 模型均是）。

多图：recognize_many() 一次加载模型、逐张识别，并按页给 y 加固定偏移，
这样直接交给 parse_lines() 就能按「页序 → 页内行序」合并成同一套分组。

recognize_pages_ex() 在常规贪心识别之外，复用同一 ONNX rec 会话的原始 logits，
对名单做约束 CTC 打分，为贪心漏掉的人提供图像级补救证据（不换模型）。
"""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from .grouping import GroupLine, group_bands

if TYPE_CHECKING:
    from .ctc_lexicon import CtcHit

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


def _recognize_one_raw(engine, image):
    """识别一张图（路径或 ndarray），返回 (GroupLine 列表, 原图 BGR, 检测框)。"""
    if isinstance(image, str) and (not image or not os.path.isfile(image)):
        raise OcrUnavailable(f"图片不存在: {image}")
    try:
        result = engine(image)
    except Exception as exc:                              # noqa: BLE001
        raise OcrUnavailable(f"OCR 识别失败: {exc}") from exc
    txts = getattr(result, "txts", None)
    scores = getattr(result, "scores", None)
    boxes = getattr(result, "boxes", None)
    txts = list(txts) if txts is not None else []
    lines: list[GroupLine] = []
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
    return lines, getattr(result, "img", None), boxes


def _recognize_one(engine, image_path: str) -> list[GroupLine]:
    return _recognize_one_raw(engine, image_path)[0]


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


def _ctc_hits_for_pass(
    rec,
    img_bgr,
    boxes,
    lines: list[GroupLine],
    target_bands: dict[int, tuple[float, float]],
    name_ids: list,
    unmatched: list[int],
    page: int,
    pass_idx: int,
) -> list["CtcHit"]:
    """只在有缺口的组区间内，对每个检测框做滑窗名单约束 CTC 打分。"""
    import numpy as np
    from .ctc_lexicon import CtcHit, MIN_LOGP, scores_from_logits

    if img_bgr is None or boxes is None or not target_bands or not unmatched:
        return []
    unmatched_set = set(unmatched)
    page_h, page_w = img_bgr.shape[:2]
    rec_h = rec.rec_image_shape[1]
    base_ratio = rec.rec_image_shape[2] / rec_h
    windows: list[tuple[object, int, int, float, float, int]] = []
    for box, ln in zip(boxes, lines):
        xs = [float(p[0]) for p in box]
        ys = [float(p[1]) for p in box]
        x0, x1 = int(max(0, min(xs) - 4)), int(min(page_w, max(xs) + 4))
        y0, y1 = int(max(0, min(ys) - 4)), int(min(page_h, max(ys) + 4))
        if y1 <= y0 or x1 <= x0:
            continue
        band_group = None
        for gi, (lo, hi) in target_bands.items():
            if lo <= ln.y < hi:
                band_group = gi
                break
        if band_group is None:
            continue
        roi = img_bgr[y0:y1, x0:x1]
        roi_h, roi_w = roi.shape[:2]
        box_h = max(8.0, max(ys) - min(ys))
        stride = max(4, int(box_h * 0.45))
        widths = [round(box_h * k) for k in (2.0, 2.4, 2.8, 3.2)]
        seen: set[tuple[int, int]] = set()
        for ww in widths:
            for wx in range(0, max(1, roi_w - ww + 1), stride):
                wx1 = min(roi_w, wx + ww)
                if wx1 - wx < max(8, int(box_h * 1.4)) or (wx, wx1) in seen:
                    continue
                seen.add((wx, wx1))
                windows.append((roi, wx, wx1, (y0 + y1) / 2.0,
                                (wx1 - wx) / box_h, band_group))
    if not windows:
        return []
    norms = [rec.resize_norm_img(roi[:, wx:wx1],
                                 max(base_ratio, (wx1 - wx) / float(roi.shape[0])))
             for roi, wx, wx1, _yc, _wr, _g in windows]
    max_w = max(n.shape[2] for n in norms)
    batch = np.zeros((len(norms), 3, rec_h, max_w), dtype=np.float32)
    for i, n in enumerate(norms):
        batch[i, :, :, :n.shape[2]] = n
    try:
        logits = rec.session(batch)
    except Exception:                                      # noqa: BLE001
        return []
    lp = scores_from_logits(logits, name_ids)              # (W, N)
    hits: list[CtcHit] = []
    for i, (_roi, _wx, _wx1, yc, wr, gi) in enumerate(windows):
        winner = int(np.argmax(lp[i]))
        s = float(lp[i, winner])
        others = np.delete(lp[i], winner)
        margin = s - float(np.max(others)) if others.size else 0.0
        if winner in unmatched_set and s >= MIN_LOGP and margin > 0:
            hits.append(CtcHit(name_idx=winner, score=s, margin=margin, group=gi,
                               page=page, pass_idx=pass_idx, y=yc, width_ratio=wr))
    return hits


def _ctc_evidence(engine, pages, raw_per_page, names) -> list["CtcHit"]:
    from .fusion import match_groups_fused
    from .ctc_lexicon import CtcHit
    import numpy as np

    baseline = match_groups_fused(pages, names)
    deficits = {gi: expected - len(baseline.groups.get(gi, []))
                for gi, expected in baseline.expected.items()
                if expected > len(baseline.groups.get(gi, []))}
    name_to_idx = {n: i for i, n in enumerate(names)}
    # 未匹配与跨组打平的人都需要 CTC 证据：前者用于补救，后者用于打破平票
    unmatched = [name_to_idx[n] for n in
                 list(baseline.unmatched) + list(baseline.ambiguous)
                 if n in name_to_idx]
    if not deficits or not unmatched:
        return []
    rec = getattr(engine, "text_rec", None)
    if rec is None:
        return []
    char_dict = rec.postprocess_op.dict
    blank = char_dict.get("blank", 0)
    name_ids = [np.asarray([char_dict.get(c, blank) for c in n], dtype=np.int32)
                for n in names]
    hits: list[CtcHit] = []
    for page, raw_passes in enumerate(raw_per_page):
        all_bands: dict[int, tuple[float, float]] = {}
        for lines, _bgr, _boxes in raw_passes:
            for gi, band in group_bands(lines).items():
                if gi in deficits:
                    all_bands.setdefault(gi, band)
        if not all_bands:
            continue
        for pass_idx, (lines, bgr, boxes) in enumerate(raw_passes):
            hits.extend(_ctc_hits_for_pass(
                rec, bgr, boxes, lines, all_bands, name_ids, unmatched, page, pass_idx))
    return hits


def recognize_pages_ex(
    image_paths: list[str],
    names: list[str] | None = None,
) -> tuple[list[list[list[GroupLine]]], list["CtcHit"]]:
    """多图 × 多 pass 识别，可选返回名单约束 CTC 补救证据。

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
    raw_per_page: list[list[tuple[list[GroupLine], object, object]]] = []
    for page, path in enumerate(paths):
        work = tempfile.mkdtemp(prefix="cm_ocr_pages_")
        try:
            enhanced = preprocess.prepare(path, work)
            passes = [path] + enhanced
            page_out: list[list[GroupLine]] = []
            raw_passes = []
            for img in passes:
                lines, bgr, boxes = _recognize_one_raw(engine, img)
                raw_passes.append((lines, bgr, boxes))
                page_out.append([
                    GroupLine(ln.text, y=ln.y + page * _PAGE_GAP,
                              x=ln.x, score=ln.score)
                    for ln in lines
                ])
            pages.append(page_out)
            raw_per_page.append(raw_passes)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    if not names:
        return pages, []
    try:
        return pages, _ctc_evidence(engine, pages, raw_per_page, names)
    except Exception:                                      # noqa: BLE001
        # 约束解码仅为增强证据，任何异常都不能让常规 OCR 中断
        return pages, []


def recognize_pages(image_paths: list[str]) -> list[list[list[GroupLine]]]:
    """多图 × 多 pass 识别，返回 pages[页][pass] = GroupLine 列表。"""
    return recognize_pages_ex(image_paths)[0]
