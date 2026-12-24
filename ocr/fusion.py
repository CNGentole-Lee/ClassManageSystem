"""多 pass 识别结果的名单约束投票融合（纯逻辑，可单测）。

C++ 图像前端产出多份增强图（去横线 / 二值化 / 保真增强），RapidOCR 逐 pass
识别后，每一 pass 都独立走「行解析 → 名单约束匹配」。手写错字在不同增强
下往往不同，但正确姓名会在多数 pass 里反复出现：按 (组号, 名单下标) 计票，
一人只进一组，得票最高者胜；组人数标注（如「(6人)」）作为上限约束。
"""

from __future__ import annotations

from collections import Counter, defaultdict

from .grouping import GroupLine, GroupedResult, match_groups, parse_numbered_groups


def match_groups_fused(pages: list[list[list[GroupLine]]], names: list[str]) -> GroupedResult:
    """pages: 每页 -> 每个 pass -> GroupLine 列表。"""
    results = []
    for page_passes in pages or []:
        for lines in page_passes or []:
            numbered = parse_numbered_groups(lines)
            if not numbered:
                continue
            # match_groups 把传入列表从 1 顺序编号，需映回跨页全局圈号（①-⑥）。
            keys = sorted(numbered)
            remap = {i + 1: k for i, k in enumerate(keys)}
            r = match_groups([numbered[k] for k in keys], names)
            r.groups = {remap.get(gi, gi): idxs for gi, idxs in r.groups.items()}
            r.expected = {remap.get(gi, gi): cnt for gi, cnt in r.expected.items()}
            results.append(r)
    if not results:
        return GroupedResult(unmatched=list(names))
    if len(results) == 1:
        return results[0]

    # 跨页的组号本就不同，主干取「在至少 2 个 pass 出现的组号」的并集；
    # 只出现在单个 pass 的孤立组（圈号误读）由票数阈值自然滤掉。
    support: Counter[int] = Counter()
    for r in results:
        support.update(set(r.expected) | set(r.groups))
    valid = {gi for gi, cnt in support.items() if cnt >= 2} or set(support)
    votes: Counter[tuple[int, int]] = Counter()
    exp_votes: dict[int, Counter] = defaultdict(Counter)
    raw_lines: list[str] = []
    for r in results:
        raw_lines.extend(r.raw_lines)
        for gi, idxs in r.groups.items():
            if gi in valid:
                for idx in idxs:
                    votes[(gi, idx)] += 1
        for gi, cnt in r.expected.items():
            if gi in valid:
                exp_votes[gi][cnt] += 1
    expected = {gi: c.most_common(1)[0][0] for gi, c in exp_votes.items()}

    out = GroupedResult(raw_lines=raw_lines, expected=dict(expected))
    used: set[int] = set()
    # 至少 2 票才采纳：只在一份增强图里碰巧撞上的名字大多是一次性误识别
    order = sorted(((k, v) for k, v in votes.items() if v >= 2),
                   key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))
    for (gi, idx), _v in order:
        if idx in used:
            continue
        limit = expected.get(gi)
        if limit and len(out.groups.get(gi, [])) >= limit:
            continue
        used.add(idx)
        out.groups.setdefault(gi, []).append(idx)
    for gi in out.groups:
        out.groups[gi].sort()
    adopted = used
    out.unmatched = [name for idx, name in enumerate(names) if idx not in adopted]
    return out
