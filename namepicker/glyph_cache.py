"""文本 → 预渲染位图 的 O(1) 查表缓存（PySide2/PySide6 通用）。

思想：把「每次刷新都 setStyleSheet + setText + FreeType shaping」换成
「首次渲染成 QPixmap 缓存，之后 O(1) 取图」。滚动期间反复显示同一批字，
命中率极高 —— 每帧成本从字型解析降到一次 blit。

设计要点：
  * **整串缓存**（不是逐字）：一行文本一个 key。理由：Qt 的 shaping 对假名/汉字
    有组合规则（连字、浊点），逐字 blit 会丢字距；且名字行 <20 字，整串位图可控，
    查表次数从 N 字降到 1 行。
  * 缓存键含全部渲染参数（文本/family/px/bold/color/dpr）—— 任一变化自动失效重建。
  * LRU + 内存上限：legacy 限量（省内存），main 放宽（高清）。
  * 首次 miss 用 QPainter.drawText 渲染一次（走一次 FreeType），存入缓存。

本模块不 import PySide —— QPixmap/QColor/QFont 由调用方传入类型，避免绑定耦合；
这样 PySide2 与 PySide6 都能用同一份代码。
"""

from __future__ import annotations

from collections import OrderedDict


class GlyphCache:
    """文本位图缓存。线程不安全（GUI 主线程专用）。"""

    def __init__(self, limit: int = 64, *, stats_enabled: bool = False):
        self.limit = max(1, int(limit))
        self._cache: OrderedDict = OrderedDict()
        self._stats_enabled = stats_enabled
        self._hits = 0
        self._misses = 0

    @staticmethod
    def key(text: str, *, family: str, px: int, bold: bool,
            color: str, dpr: float = 1.0) -> tuple:
        return (text, family, int(px), bool(bold), color, float(dpr))

    def get_or_render(self, k: tuple, render_fn):
        """命中返回缓存位图；未命中调 render_fn() 渲染一次并缓存。

        render_fn: 无参可调用，返回 QPixmap。延迟传入避免缓存命中时创建字体对象。
        """
        hit = self._cache.get(k)
        if hit is not None:
            self._cache.move_to_end(k)
            if self._stats_enabled:
                self._hits += 1
            return hit
        if self._stats_enabled:
            self._misses += 1
        pm = render_fn()
        self._cache[k] = pm
        if len(self._cache) > self.limit:
            self._cache.popitem(last=False)     # 淘汰最久未用
        return pm

    def clear(self) -> None:
        self._cache.clear()

    def stats(self) -> dict:
        total = self._hits + self._misses
        return {
            "entries": len(self._cache),
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": (self._hits / total) if total else 0.0,
            "limit": self.limit,
        }
