"""手写分组图的文本解析 + 名单约束匹配（纯逻辑，不依赖 OCR 库）。

为什么单独放一层
    OCR 引擎是可替换的（RapidOCR / 系统 Vision / 未来的云端），但「怎么把识别出的
    文本行变成组、怎么对应到名单」是稳定的业务规则。把这部分做成纯函数，
    可以用合成文本直接单测，不必依赖真实的 OCR 模型或图片。

匹配策略（见 dev-notes/ocr-grouping-plan.md）
    1. 文本行按 y 排序，识别组头（① / ② / ④名字(组长) 等）与组员行。
    2. 每行拆出候选人名片段（去「组长/组员」、括号人数、标点；对粘连长串补滑窗）。
    3. 只在给定名单里找对应：字符相似 + 姓/尾字锚定 + 同音加分（复用内置 pypinyin）。
    4. 两阶段全局唯一分配：先锁定组长，再按分数降序分配组员；一人只进一组。
    5. 结果里明确列出「未匹配的人」，由公示弹窗告知老师。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

#: 组头标记：① ~ ⑳，或行首的 1/2/3 加「组」字
_CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"
_MARK_RE = re.compile(r"^\s*(?:([①-⑳])|(\d{1,2}))\s*(?:组|组[:，,]|[.、])")
# 手写图里「组长」「组员」常被识别成「组水/组米/组衣/组为」等，统一当标签剥掉
_GROUP_HEAD_RE = re.compile(r"组[长员水米光炎衣为兄元木人关兄]?")
_BRACKET_RE = re.compile(r"[（(][^）)]*[）)]")
_SPLIT_RE = re.compile(r"[\s，,。.、;；:：/\\|]+")

#: 匹配阈值：低于此分不认。降低阈值 + 姓/拼音加权，救回手写错字与粘连，
#: 仍由「全局唯一分配 + 公示弹窗人工核对」兜底，不会静默串组。
MIN_SCORE = 0.64

_pinyin_fn = None
_pinyin_tried = False


def _pinyin_pair(name: str, sub: str) -> tuple[list[str], list[str]] | None:
    """取等长两个片段的无声调拼音；内置 pypinyin 不可用时安静降级。"""
    global _pinyin_fn, _pinyin_tried
    if not _pinyin_tried:
        _pinyin_tried = True
        try:
            from ui.ja_name import _get_pinyin
            got = _get_pinyin()
            if got:
                _pinyin_fn, _style = got
        except Exception:                                  # noqa: BLE001
            pass
    if _pinyin_fn is None or len(name) != len(sub) or len(name) < 2:
        return None
    try:
        from pypinyin import Style
        return (_pinyin_fn(name, style=Style.NORMAL),
                _pinyin_fn(sub, style=Style.NORMAL))
    except Exception:                                      # noqa: BLE001
        return None


def _pinyin_bonus(name: str, sub: str) -> float:
    pair = _pinyin_pair(name, sub)
    if pair is None:
        return 0.0
    same = sum(1 for a, b in zip(*pair) if a == b)
    return 0.10 * same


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
    #: 手写表格里「(6人)」标注的每组人数，用于公示时提示老师哪组还缺人
    expected: dict[int, int] = field(default_factory=dict)
    #: 跨组得票打平、主动放弃自动归组的人名（交公示人工确认，禁止 CTC 补救抢组）
    ambiguous: list[str] = field(default_factory=list)

    def group_of(self, index: int) -> int:
        for g, members in self.groups.items():
            if index in members:
                return g
        return 0


def _head_circled(text: str) -> tuple[bool, int | None]:
    """判断一行是不是组头，并返回圈号对应的组号（无圈号为 None）。"""
    circled = re.match(r"^\s*([①-⑳])", text)
    head = (bool(circled)
            or bool(_MARK_RE.match(text))
            or bool(re.search(r"[（(]\s*组[长水米光炎衣为兄元木人关]\s*[）)]", text)))
    return head, ((_CIRCLED.index(circled.group(1)) + 1) if circled else None)


def group_bands(lines: list[GroupLine]) -> dict[int, tuple[float, float]]:
    """给出每个组在本页的 y 区间 `[head_y, next_head_y)`，供图像级补救定位。"""
    rows = sorted(lines, key=lambda ln: (round(ln.y / 24), ln.x))
    heads: list[tuple[float, int | None, bool]] = []
    seen: set[int] = set()
    for ln in rows:
        text = (ln.text or "").strip()
        if not text or re.match(r"^(Meme|Date|Mo\s|Tu\s|We\s|Th\s|Fr\s|Sa\s|Su)", text, re.I):
            continue
        if "小组" in text and len(text) <= 8:
            continue
        head, circled = _head_circled(text)
        if head:
            gi = circled if (circled is not None and circled not in seen) else None
            heads.append((ln.y, gi, head))
            if gi is not None:
                seen.add(gi)
    bands: dict[int, tuple[float, float]] = {}
    for i, (y, gi, _h) in enumerate(heads):
        lo = y - 30.0
        # 相邻组头之间的边界落在中点偏移处，避免区间重叠导致图像证据串组
        nxt = heads[i + 1][0] - 30.0 if i + 1 < len(heads) else float("inf")
        key = gi if gi is not None else (max(bands, default=0) + 1)
        if key in bands:
            key = max(bands, default=0) + 1
        bands[key] = (lo, nxt)
    return bands


def parse_numbered_groups(lines: list[GroupLine]) -> dict[int, list[str]]:
    """切组并用圈号（①-⑳）做组号；多 pass / 多图对齐时不受漏检错位影响。

    没有圈号或圈号重复时，按出现顺序分配下一个可用组号。
    组头之前的内容（如「化学小组：」、日期水印）忽略。
    """
    rows = sorted(lines, key=lambda ln: (round(ln.y / 24), ln.x))
    groups: dict[int, list[str]] = {}
    current: int | None = None
    for ln in rows:
        text = (ln.text or "").strip()
        if not text:
            continue
        # 明显的页眉/水印，不是分组内容
        if re.match(r"^(Meme|Date|Mo\s|Tu\s|We\s|Th\s|Fr\s|Sa\s|Su)", text, re.I):
            continue
        if "小组" in text and len(text) <= 8:
            continue
        # 圈号（①-⑳）出现在行首一律是组头，不管后面跟"组长"还是直接跟名字
        # （样图里「⑤陶文.（组水）」的"组长"就被 OCR 误成"组水"）。
        head, circled = _head_circled(text)
        if head:
            gi = circled
            if gi is None or gi in groups:
                gi = max(groups, default=0) + 1
            groups[gi] = [text]
            current = gi
        elif current is not None:
            groups[current].append(text)
    return groups


def parse_lines(lines: list[GroupLine]) -> list[list[str]]:
    """把 OCR 文本行切成若干组；每组是一个原始文本行列表（按出现顺序）。"""
    return list(parse_numbered_groups(lines).values())


def _candidates(text: str) -> list[str]:
    """从一行里拆出人名候选片段。"""
    s = text
    # 去组头标记（① 2组长 等）；圈号要逐个删，行首和行中都可能残留
    s = _MARK_RE.sub("", s)
    s = "".join(ch for ch in s if ch not in _CIRCLED)
    # 手写「组员」常被 OCR 认成任意两字乱码；分组表每行冒号前都是标签而非姓名，
    # 整段剥掉比枚举误识别字更可靠（名单姓名不会带冒号）。
    if ":" in s or "：" in s:
        label, rest = re.split(r"[:：]", s, maxsplit=1)
        if len(label.strip()) <= 6:
            s = rest
    s = _GROUP_HEAD_RE.sub("", s)
    s = _BRACKET_RE.sub("", s)
    parts = [p.strip() for p in _SPLIT_RE.split(s) if len(p.strip()) >= 2]
    # 手写常有「张三李四」两个名字连写、中间没标点；补 2/3 字滑窗片段，
    # 让等长拼音与相似度都能命中其中的人名。
    extra: list[str] = []
    for p in parts:
        if len(p) >= 5 and re.fullmatch(r"[\u4e00-\u9fff]+", p):
            for size in (2, 3):
                extra.extend(p[i:i + size] for i in range(len(p) - size + 1))
    return parts + extra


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
            # 手写识别常见错 1~2 字：姓氏与尾字锚定 + 同音加分把真名拉回阈值之上
            if sub[0] == name[0]:
                score += 0.08
            if sub[-1] == name[-1]:
                score += 0.06
            score += _pinyin_bonus(name, sub)
            # 片段与姓名长度差越大，偶然撞分的概率越高
            score -= 0.04 * abs(len(sub) - len(name))
            if name in candidate:
                score = max(score, 1.05)
            best = max(best, score)
    return best


def match_groups(groups: list[list[str]], names: list[str]) -> GroupedResult:
    """按名单约束匹配；返回分组结果与未匹配名单。

    全局唯一分配：两阶段（组长优先 → 组员按分数降序），一人只分配一次；
    分数低于 MIN_SCORE 的候选直接丢弃。
    """
    result = GroupedResult(raw_lines=[t for g in groups for t in g])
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
    for gi, lines in enumerate(groups, start=1):
        m = re.search(r"[（(]\s*(\d{1,2})\s*人\s*[）)]", " ".join(lines))
        if m:
            result.expected[gi] = int(m.group(1))
    for gi in result.groups:
        result.groups[gi].sort()
    result.unmatched = [name for idx, name in enumerate(names) if idx not in used]
    return result
