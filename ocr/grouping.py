"""手写分组图的文本解析 + 名单约束匹配（纯逻辑，不依赖 OCR 库）。

为什么单独放一层
    OCR 引擎是可替换的（RapidOCR / 系统 Vision / 未来的云端），但「怎么把识别出的
    文本行变成组、怎么对应到名单」是稳定的业务规则。把这部分做成纯函数，
    可以用合成文本直接单测，不必依赖真实的 OCR 模型或图片。

匹配策略（见 dev-notes/ocr-grouping-plan.md）
    1. 文本行按 y 排序，识别组头（① / ② / ④名字(组长) 等）与组员行。
    2. 每行拆出候选人名片段（去「组长/组员」、括号人数、标点）。
    3. 只在给定名单里找对应：子串/编辑距离/字符重合的综合分。
    4. 全局唯一分配：按分数从高到低，一人只进一组；低分候选不强行归组。
    5. 结果里明确列出「未匹配的人」，由公示弹窗告知老师。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

#: 组头标记：① ~ ⑳，或行首的 1/2/3 加「组」字
_CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
_MARK_RE = re.compile(r"^\s*(?:([①-⑳])|(\d{1,2}))\s*(?:组|组[:，,]|[.、])")
_GROUP_HEAD_RE = re.compile(r"(组长|组员|组关|组水|组衣|组炎|组光|组为|组米)")
_BRACKET_RE = re.compile(r"[（(][^）)]*[）)]")
_SPLIT_RE = re.compile(r"[\s，,。.、;；:：/\\|]+")

#: 匹配阈值：低于此分不认。实测正确候选 0.91~1.04、次优 0.52，取中间值。
MIN_SCORE = 0.72


@dataclass
class GroupLine:
    """OCR 输出的一行（含坐标，用于排序）。"""

    text: str
    y: float = 0.0
    x: float = 0.0
    score: float = 0.0


@dataclass
class GroupedResult:
    """分组结果。groups: 组号 -> [名单下标]；unmatched: 没匹配上的人名。"""

    groups: dict[int, list[int]] = field(default_factory=dict)
    unmatched: list[str] = field(default_factory=list)
    raw_lines: list[str] = field(default_factory=list)

    def group_of(self, index: int) -> int:
        for g, members in self.groups.items():
            if index in members:
                return g
        return 0


def parse_lines(lines: list[GroupLine]) -> list[list[str]]:
    """把 OCR 文本行切成若干组；每组是一个原始文本行列表。

    组头判定：行首是圈号/数字组号，或含「(组长)」「（组长）」等标记。
    组头之前的内容（如「化学小组：」、日期水印）忽略。
    """
    rows = sorted(lines, key=lambda ln: (round(ln.y / 24), ln.x))
    groups: list[list[str]] = []
    current: list[str] | None = None
    for ln in rows:
        text = (ln.text or "").strip()
        if not text:
            continue
        # 明显的页眉/水印，不是分组内容
        if re.match(r"^(Meme|Date|Mo\s|Tu\s|We\s|Th\s|Fr\s|Sa\s|Su\s)", text, re.I):
            continue
        if "小组" in text and len(text) <= 8:
            continue
        # 圈号（①-⑳）出现在行首一律是组头，不管后面跟"组长"还是直接跟名字
        # （样图里「⑤陶文.（组水）」的"组长"就被 OCR 误成"组水"）。
        head = (bool(re.match(r"^\s*[①-⑳]", text))
                or bool(_MARK_RE.match(text))
                or bool(re.search(r"[（(]\s*组[长水米光炎衣为]\s*[）)]", text)))
        if head:
            if current is not None:
                groups.append(current)
            current = [text]
        elif current is not None:
            current.append(text)
    if current is not None:
        groups.append(current)
    return groups


def _candidates(text: str) -> list[str]:
    """从一行里拆出人名候选片段。"""
    s = text
    # 去组头标记（① 2组长 等）；圈号要逐个删，行首和行中都可能残留
    s = _MARK_RE.sub("", s)
    s = "".join(ch for ch in s if ch not in _CIRCLED)
    s = _GROUP_HEAD_RE.sub("", s)
    s = _BRACKET_RE.sub("", s)
    return [p.strip() for p in _SPLIT_RE.split(s) if len(p.strip()) >= 2]


def _similarity(name: str, candidate: str) -> float:
    """名字与候选片段的相似度（已用样图 10 个错字验证区分度）。"""
    best = 0.0
    lengths = {len(name), len(name) - 1, len(name) + 1, 3, 2}
    for length in sorted(lengths):
        if length < 2:
            continue
        for i in range(0, max(0, len(candidate) - length) + 1):
            sub = candidate[i:i + length]
            ratio = SequenceMatcher(None, name, sub).ratio()
            overlap = len(set(name) & set(sub))
            score = ratio + 0.12 * overlap
            if name in candidate:
                score = max(score, 1.05)
            best = max(best, score)
    return best


def match_groups(groups: list[list[str]], names: list[str]) -> GroupedResult:
    """按名单约束匹配；返回分组结果与未匹配名单。

    全局唯一分配：收集所有 (分数, 组号, 名单下标) 候选，按分数降序处理，
    一个人只分配一次；分数低于 MIN_SCORE 的候选直接丢弃。
    """
    result = GroupedResult(raw_lines=[t for g in groups for t in g])
    # 两阶段分配：先锁定组头（组长），再分配组员。
    # 原因：样图里「1组长：程怀远」会被第5组粘连片段「程明轩林玄让」里的
    # 「程明轩」抢走（一字之差），导致组长跑错组。组头一次次优先级最高。
    used: set[int] = set()
    for gi, lines in enumerate(groups, start=1):
        if not lines:
            continue
        head_chunks = _candidates(lines[0])
        best = (-1.0, -1)
        for idx, name in enumerate(names):
            score = max((_similarity(name, c) for c in head_chunks), default=0.0)
            if score > best[0]:
                best = (score, idx)
        if best[0] >= MIN_SCORE and best[1] not in used:
            used.add(best[1])
            result.groups.setdefault(gi, []).append(best[1])

    candidates: list[tuple[float, int, int]] = []
    for gi, lines in enumerate(groups, start=1):
        chunks = [c for line in lines for c in _candidates(line)]
        for idx, name in enumerate(names):
            if idx in used:
                continue
            score = max((_similarity(name, c) for c in chunks), default=0.0)
            if score >= MIN_SCORE:
                candidates.append((score, gi, idx))
    candidates.sort(key=lambda x: (-x[0], x[1], x[2]))
    for _score, gi, idx in candidates:
        if idx in used:
            continue
        used.add(idx)
        result.groups.setdefault(gi, []).append(idx)
    for gi in result.groups:
        result.groups[gi].sort()
    result.unmatched = [name for idx, name in enumerate(names) if idx not in used]
    return result
