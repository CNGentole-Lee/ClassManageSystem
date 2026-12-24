"""名单约束 CTC 解码：对「贪心 OCR 漏掉的人」做有门控的图像级补救。

原理
    不换模型、不重新训练：直接取 RapidOCR 已加载的 PP-OCRv6 rec ONNX 输出
    `(T, vocab)` 概率，用当前名单里每个姓名的字符序列做 CTC 前向对齐打分，
    得到 `log P(姓名 | 图像窗口)`。贪心解码把潦草字读成乱码时，名单约束仍能在
    正确的窗口上给出显著高于其他候选姓名的高分。

边界（保证「错配率≈0」）
    - 只补救基线结果里 **未匹配** 的人，绝不改动已匹配的归属；
    - 只投进手写标注人数 **有缺口** 的组；
    - 需跨 ≥2 个增强 pass 稳定命中、且 top1-top2 间隔与窗口宽度都达标；
    - 组归属有并列争议时放弃，留给公示弹窗人工确认。
"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median

import numpy as np

#: CTC 前向的对数概率下限（避免 log(0)）
NEG = -1e9

#: 补救门控：分数、与次优姓名的间隔、支持的 pass 数、窗口宽度容差
MIN_LOGP = -25.0
MIN_MARGIN = 4.0
MIN_PASSES = 2
WIDTH_TOL = 1.0


def logsumexp(*xs: np.ndarray) -> np.ndarray:
    """数值稳定的多数组 log-sum-exp（支持广播）。"""
    m = np.maximum.reduce(xs)
    return m + np.log(np.sum([np.exp(np.clip(x - m, -60.0, 0.0)) for x in xs], axis=0))


def ctc_logp(log_probs: np.ndarray, name_ids: list[np.ndarray]) -> np.ndarray:
    """计算每个窗口对每个姓名的 CTC 对数似然。

    log_probs: (W, T, V)，已取对数；name_ids: 每个姓名的 token id 序列。
    返回 (W, N)，列序与 name_ids 一致。
    """
    w_len, t_len, _v = log_probs.shape
    n_names = len(name_ids)
    out = np.full((w_len, n_names), NEG, dtype=np.float32)
    by_len: dict[int, list[tuple[int, np.ndarray]]] = {}
    for ni, ids in enumerate(name_ids):
        by_len.setdefault(len(ids), []).append((ni, np.asarray(ids, dtype=np.int32)))
    for length, group in by_len.items():
        batch = len(group)
        idxs = np.array([ni for ni, _ in group], dtype=np.int32)
        ids = np.stack([ids for _, ids in group])            # (B, L)
        states = 2 * length + 1
        ext = np.zeros((batch, states), dtype=np.int32)      # 偶数=blank，奇数=标签
        ext[:, 1::2] = ids
        # 仅当相邻两个标签不同，才允许从 s-2 跨过 blank 跳到下一个标签
        allow2 = np.zeros((batch, states), dtype=bool)
        for k in range(1, length):
            allow2[:, 2 * k + 1] = ids[:, k - 1] != ids[:, k]
        alpha = np.full((w_len, batch, states), NEG, dtype=np.float32)
        alpha[:, :, 0] = log_probs[:, 0, 0][:, None]
        alpha[:, :, 1] = log_probs[:, 0][:, ext[:, 1]]
        for t in range(1, t_len):
            emit = log_probs[:, t][:, ext]                   # (W, B, S)
            p1 = np.concatenate(
                [np.full((w_len, batch, 1), NEG, dtype=np.float32), alpha[:, :, :-1]], axis=2)
            p2 = np.concatenate(
                [np.full((w_len, batch, 2), NEG, dtype=np.float32), alpha[:, :, :-2]], axis=2)
            p2 = np.where(allow2[None, :, :], p2, NEG)
            alpha = logsumexp(alpha, p1, p2) + emit
        out[:, idxs] = logsumexp(alpha[:, :, 2 * length], alpha[:, :, 2 * length - 1])
    return out


def scores_from_logits(logits: np.ndarray, name_ids: list[np.ndarray]) -> np.ndarray:
    """ONNX 概率输出 (W, T, V) → (W, N) log 似然矩阵。"""
    probs = np.clip(np.asarray(logits, dtype=np.float32), 1e-20, 1.0)
    return ctc_logp(np.log(probs), name_ids)


@dataclass
class CtcHit:
    """一次滑窗对某个名单姓名的约束解码证据。"""

    name_idx: int
    score: float
    margin: float
    group: int
    page: int
    pass_idx: int
    y: float
    width_ratio: float = 0.0


def _qualifies(hit: CtcHit, name_len: int) -> bool:
    if hit.score < MIN_LOGP or hit.margin < MIN_MARGIN:
        return False
    if abs(hit.width_ratio - name_len) > WIDTH_TOL:
        return False
    return True


def rescue_unmatched(
    hits: list[CtcHit],
    unmatched: list[int],
    expected: dict[int, int],
    groups: dict[int, list[int]],
    names: list[str],
    *,
    min_passes: int = MIN_PASSES,
    min_margin: float = MIN_MARGIN,
    min_logp: float = MIN_LOGP,
    width_tol: float = WIDTH_TOL,
) -> dict[int, int]:
    """在严格门控下，为未匹配姓名补充「组号 -> 名单下标」。

    返回新增的 `{name_idx: group}`；调用方负责合并进 GroupedResult。
    只对有缺口的组、且只对该姓名投出明确胜者的情况生效。
    """
    deficits = {gi: expected[gi] - len(groups.get(gi, []))
                for gi in expected if expected[gi] > len(groups.get(gi, []))}
    if not deficits or not unmatched or not hits:
        return {}
    rescued: dict[int, int] = {}
    for idx in unmatched:
        if idx < 0 or idx >= len(names):
            continue
        name_len = len(names[idx])
        per_group: dict[int, list[CtcHit]] = {}
        for h in hits:
            if h.name_idx != idx or h.group not in deficits:
                continue
            if h.score < min_logp or h.margin < min_margin:
                continue
            if abs(h.width_ratio - name_len) > width_tol:
                continue
            per_group.setdefault(h.group, []).append(h)
        ranked = []
        for gi, gh in per_group.items():
            passes = {(h.page, h.pass_idx) for h in gh}
            if len(passes) < min_passes:
                continue
            scores = [h.score for h in gh]
            margins = [h.margin for h in gh]
            # 中位数防止单个异常窗口拉高得分；支持 pass 数优先，其次得分
            ranked.append((len(passes), float(median(scores)), float(median(margins)), gi))
        if not ranked:
            continue
        ranked.sort(reverse=True)
        # 组归属必须明确：支持 pass 数严格多于次优组，或同数但中位得分优势 ≥3
        if len(ranked) > 1:
            a, b = ranked[0], ranked[1]
            if a[0] == b[0] and a[1] - b[1] < 3.0:
                continue
        rescued[idx] = ranked[0][3]
    return rescued


def disambiguate_with_ctc(
    hits: list[CtcHit],
    ambiguous: list[int],
    expected: dict[int, int],
    groups: dict[int, list[int]],
    names: list[str],
    *,
    min_passes: int = MIN_PASSES,
    min_margin: float = MIN_MARGIN,
    min_logp: float = MIN_LOGP,
    width_tol: float = WIDTH_TOL,
) -> dict[int, int]:
    """用 CTC 证据打破「跨组票数打平」：仅当唯一一个组有稳定强证据时才定组。"""
    if not hits or not ambiguous:
        return {}
    settled: dict[int, int] = {}
    for idx in ambiguous:
        if idx < 0 or idx >= len(names):
            continue
        name_len = len(names[idx])
        per_group: dict[int, list[CtcHit]] = {}
        for h in hits:
            if h.name_idx != idx:
                continue
            if h.score < min_logp or h.margin < min_margin:
                continue
            if abs(h.width_ratio - name_len) > width_tol:
                continue
            per_group.setdefault(h.group, []).append(h)
        winners = []
        for gi, gh in per_group.items():
            if len({(h.page, h.pass_idx) for h in gh}) >= min_passes:
                winners.append((gi, float(median(h.score for h in gh))))
        if len(winners) != 1:
            continue
        gi = winners[0][0]
        limit = expected.get(gi)
        if limit and len(groups.get(gi, [])) >= limit:
            continue
        settled[idx] = gi
    return settled
