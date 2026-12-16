"""Dock Genie 吸入动画 —— 面板收起时"被悬浮球吸进去"。

视觉规格（对齐 glyph-cache-design.md 的 Apple 动效 token）：
  * 吸入 380ms（加速吸入 ease-in），吐出 340ms（OutCubic）；
  * 逐条竖带（20 条）按与球的距离错相位收敛 —— 近球侧先走，
    远球侧跟随，形成"漏斗/吸管"变形，而不是生硬的整块缩放；
  * 抵达时悬浮球 pressScale 0.85→1.0 OutBack 180ms 回弹脉冲（与按钮松手同款）；
  * 悬浮球隐藏/缺失时优雅降级：不做动画，直接隐藏/显示。

实现要点：
  * QTimer 16ms 插值（与 anim.py 同款，纯 Python，零 C++ 动画对象析构陷阱）；
  * 动画载体是一个无边框透明覆盖窗（WindowTransparentForInput，点击穿透），
    内容为面板 grab() 的位图 —— 真窗口立即隐藏，不挡交互；
  * PySide6 注意事项（见 dev-notes §15）：不用 __class__ 替换、不用
    QPropertyAnimation 驱动动态 Property。
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QWidget

#: 球引用（main.set_ball 时注册；模块级单例足够 —— 全程序只有一个悬浮球）
_ball = None

#: 活动中的覆盖窗。无父 widget 不持 Python 引用会被 GC 回收（动画瞬间消失），
#: 必须在模块级持有，动画结束/销毁时移除。
_overlays: list = []

STRIPS = 20          # （v1 遗留，v2 已改逐列 warp，未再使用）
SUCK_MS = 480        # 吸入时长：留出弧线甩鞭 + 过冲回落的完整节奏
SPIT_MS = 340
PULSE_MS = 180       # 抵达时球的回弹（= 按钮松手 OutBack 180ms）


def register_ball(ball) -> None:
    """main_window.set_ball 时注册悬浮球引用。传 None 清除。"""
    global _ball
    _ball = ball


def _ball_target():
    """球可见时返回 (中心点, 球边长)，否则 None。"""
    if _ball is None or not _ball.isVisible():
        return None
    g = _ball.frameGeometry()
    return g.center(), max(1, g.width())


def _ease_in_power(t: float) -> float:
    """吸入全局缓动：smoothstep（起手缓 → 中段流 → 落球减速软着陆）。

    v1 的 t^1.6 起手即加速 + 近球列零速直接全速 = 用户说的"突然先抽一下"。
    smoothstep 两端导数为 0，配合逐列 smoothstep，动线丝滑无顿挫。
    """
    return t * t * (3.0 - 2.0 * t)


def _ease_out_cubic(t: float) -> float:
    return 1.0 - (1.0 - t) ** 3


def _ease_out_back(t: float) -> float:
    """与 anim.py 同款回弹。"""
    c1, c3 = 1.70158, 1.70158 + 1.0
    x = t - 1.0
    return 1.0 + c3 * x ** 3 + c1 * x ** 2


def _content_rect(widget: QWidget):
    """窗口内容区的全局矩形（排除原生标题栏）。"""
    from PySide6.QtCore import QRect
    geo = widget.geometry()
    return QRect(widget.mapToGlobal(geo.topLeft()), geo.size())


def _pulse_ball() -> None:
    """球到达脉冲：0.85 → 1.0 OutBack（直接驱动公开的 pressScale Property）。"""
    ball = _ball
    if ball is None:
        return
    t0 = time.monotonic()
    timer = QTimer(ball)               # 以球为 parent：球销毁时一起销毁，无悬挂
    timer.setInterval(16)

    def tick() -> None:
        t = min(1.0, (time.monotonic() - t0) * 1000.0 / PULSE_MS)
        # 接收式：先被"砸"到 1.14 弹开，OutBack 回稳 1.0（Dock 图标接住窗口的手感）
        ball.pressScale = 1.14 + (1.0 - 1.14) * _ease_out_back(t)
        if t >= 1.0:
            timer.stop()

    timer.timeout.connect(tick)
    timer.start()


class _GenieOverlay(QWidget):
    """无边框透明覆盖窗：绘制面板位图的竖带变形。点击穿透。"""

    def __init__(self, pixmap, src_rect, direction: str, on_done) -> None:
        super().__init__(None,
                         Qt.FramelessWindowHint | Qt.Tool |
                         Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self._pix = pixmap
        self._src = src_rect
        self._direction = direction          # "in" | "out"
        self._on_done = on_done
        self._t0 = time.monotonic()
        self._duration = SUCK_MS if direction == "in" else SPIT_MS

        target = _ball_target()
        self._ball_center = target[0]
        self._ball_size = target[1]

        # 覆盖窗覆盖 窗口∪球 的范围（留 20px 余量）
        union = src_rect.adjusted(-20, -20, 20, 20).united(
            self._ball_center_to_rect())
        self._origin = union.topLeft()
        self.setGeometry(union)

    def _ball_center_to_rect(self):
        s = self._ball_size
        c = self._ball_center
        from PySide6.QtCore import QRect
        return QRect(c.x() - s // 2, c.y() - s // 2, s, s)

    # --- 局部坐标换算（覆盖窗内） ---
    def _local(self, pt):
        return pt - self._origin

    def start(self) -> None:
        self.show()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._tick()

    def _tick(self) -> None:
        t = min(1.0, (time.monotonic() - self._t0) * 1000.0 / self._duration)
        self._t = t
        self.update()
        if t >= 1.0:
            self._timer.stop()
            self.close()
            self._on_done()

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        pix = self._pix
        # grab() 的位图带 devicePixelRatio（Retina=2）：QRectF 源坐标是逻辑像素，
        # 必须除以 dpr —— 否则首帧只画到左上 1/4 内容（真机突跳的第二真凶）。
        dpr = pix.devicePixelRatio() or 1.0
        pw, ph = pix.width() / dpr, pix.height() / dpr
        src = self._src
        bc = self._local(self._ball_center)
        bs = self._ball_size

        if self._direction == "in":
            prog = _ease_in_power(self._t)              # smoothstep（丝滑）
        else:
            prog = 1.0 - _ease_in_power(self._t)        # spit 反放：同样两端零速

        win_w = float(src.width())
        win_h = float(src.height())
        lx = float(self._local(src.topLeft()).x())
        ly = float(self._local(src.topLeft()).y())

        # ── 逐列连续 warp（真 Dock Genie 的关键：相位场连续，无条块边界）──
        # 每列的相位由"到球心水平距离"的钟形函数决定：球正上方列 φ 领先，
        # 两侧连续滞后 → 图像像液体一样先从球位"开口"倒入，形成连续漏斗颈。
        # 列宽 1-2px（自适应 ≤400 列），相邻列 φ 差 <0.02 → 肉眼完全连续。
        stride = max(1.0, win_w / 400.0)
        ub = (bc.x() - lx) / max(1.0, win_w)          # 球心在窗口内的归一化 x
        ub = min(1.2, max(-0.2, ub))
        for sx in range(0, int(pw), int(stride)):
            sw_in = min(stride, pw - sx)
            u = (sx + sw_in / 2.0) / pw               # 本列归一化 x
            bell = pow(2.718281828, -((u - ub) ** 2) / (2 * 0.45 ** 2))
            # 相位：近球列领先，滞后量小（0.32）+ 钟形放宽（σ=0.45）
            # → 整块更"整体地流动"，而不是右缘单独猛抽
            phi = (prog - 0.32 * (1.0 - bell)) / (1.0 - 0.32 * (1.0 - bell))
            phi = min(1.0, max(0.0, phi))
            # 位置用 OutBack：过冲越过球 ~10% 再回落（甩鞭感），全局 smoothstep
            # 保证合成初速仍为 0（不复活"起手抽一下"）
            e_pos = _ease_out_back(phi)
            e_sz = min(1.0, e_pos)          # 压缩量不允许过冲（否则高度变负）

            # 二次贝塞尔弧线：P0 列位 → P1 中点下垂 → P2 球心
            # （动线带弧度，像被"甩"进球，而不是沿直线匀速平移）
            col_cx = lx + sx + sw_in / 2.0
            col_cy = ly + win_h / 2.0
            mx = col_cx + (bc.x() - col_cx) * 0.5
            my = col_cy + (bc.y() - col_cy) * 0.5
            sag = (bc.y() - col_cy) * 0.0 + 0.16 * abs(bc.x() - col_cx)  # 下垂弧度
            q0x, q0y, q1x, q1y, q2x, q2y = col_cx, col_cy, mx, my + sag, bc.x(), bc.y()
            i_e = 1.0 - e_pos
            dx = i_e * i_e * q0x + 2 * i_e * e_pos * q1x + e_pos * e_pos * q2x
            dy = i_e * i_e * q0y + 2 * i_e * e_pos * q1y + e_pos * e_pos * q2y

            # 源列（等宽 → 相邻列内容连续）
            srect = QRectF(sx, 0, sw_in, ph)
            dw = max(0.6, sw_in * (1.0 - e_sz) + 0.8 * e_sz)
            top = dy - (win_h * (1.0 - e_sz) + 2.0 * e_sz) / 2.0
            h = win_h * (1.0 - e_sz) + 2.0 * e_sz
            p.drawPixmap(QRectF(dx - dw / 2.0, top, dw, h), pix, srect)

        # 全局末段淡出：直接作用于整窗（比逐列 painter 透明度快得多）
        fade = 1.0 - max(0.0, (prog - 0.72) / 0.28) * 0.92
        self.setWindowOpacity(max(0.05, fade))
        p.end()


def _track(ov: "_GenieOverlay") -> None:
    """模块级持引用防 GC；结束/销毁时自动移除。"""
    _overlays.append(ov)
    ov.destroyed.connect(lambda: _overlays.remove(ov) if ov in _overlays else None)


def suck_in(widget: QWidget, on_done=None) -> bool:
    """面板收起：变形后被球吸进去。成功返回 True（调用方随后 hide()）。"""
    if _ball_target() is None or not widget.isVisible():
        return False
    # 内容区矩形（非 frameGeometry）：frameGeometry 含标题栏，而 grab() 只捕获
    # 内容区 —— 用 frame 做目标矩形会让首帧垂直错位（突跳的真凶之一）。
    rect = _content_rect(widget)
    pix = widget.grab()
    widget.hide()

    def done() -> None:
        _pulse_ball()
        if on_done:
            on_done()

    ov = _GenieOverlay(pix, rect, "in", done)
    _track(ov)
    ov.start()
    return True


def spit_out(widget: QWidget, on_done=None) -> bool:
    """面板打开：从球里吐出来（结束时显示真窗口）。"""
    target = _ball_target()
    if target is None or widget.isVisible():
        return False
    # 从未显示过的窗口 frameGeometry 不可信（可能停在 (0,0) 默认位）→ 跳过
    if not widget.testAttribute(Qt.WA_WState_ExplicitShowHide):
        return False
    rect = _content_rect(widget)
    pix = widget.grab()
    if pix.isNull():
        return False

    def done() -> None:
        widget.show()
        widget.raise_()
        widget.activateWindow()
        _pulse_ball()
        if on_done:
            on_done()

    ov = _GenieOverlay(pix, rect, "out", done)
    _track(ov)
    ov.start()
    return True
