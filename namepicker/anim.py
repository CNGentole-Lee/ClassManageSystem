"""Apple 按压缩放微交互（pressed scale(0.95)，松开 OutBack 回弹）—— QPushButton 通用实现。

Qt Widgets 的 QPushButton 没有原生几何 transform、QSS 也不支持 transform。
这里用「render 自身 → 缩放贴回」：
  * 静止态（scale=1.0）走原生绘制，零额外开销；
  * 按压动画期间把按钮渲染进透明 pixmap，再用 painter transform 缩放贴回；
  * 动画结束即恢复原生绘制。

用法（不改创建点，动态升级既有按钮）::

    from .anim import apple_press_scale
    btn = QPushButton(tr("积分管理", "Points", "ポイント管理"))
    apple_press_scale(btn)
"""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QPushButton, QStyleOptionButton, QStyle


def _ease_out_cubic(t: float) -> float:
    return 1.0 - (1.0 - t) ** 3


def _ease_out_back(t: float) -> float:
    """Apple 松手回弹（CSS ease-out-back 同款：c1=1.70158）。"""
    c1, c3 = 1.70158, 1.70158 + 1.0
    x = t - 1.0
    return 1.0 + c3 * x ** 3 + c1 * x ** 2


class PressScaleButton(QPushButton):
    """带按压缩放的按钮。paintEvent 在缩放态走「render+贴回」，静止态原生。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._press_scale = 1.0
        # QTimer 插值（16ms tick）：不用 QPropertyAnimation —— 对 __class__ 升级的
        # 按钮，动态 Property 的 C++ 动画驱动在对象析构时会段错误（实测 exit 139）。
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._on_anim_tick)

    # --- 按压缩放动画（QTimer 插值，纯 Python 无 C++ 动画对象）---
    def _start_press_anim(self, target: float, ms: int, ease_fn) -> None:
        self._anim_timer.stop()
        self._anim_from = self._press_scale
        self._anim_to = target
        self._anim_ms = max(1, ms)
        self._anim_t0 = time.monotonic()
        self._anim_ease = ease_fn
        self._anim_timer.start()

    def _on_anim_tick(self) -> None:
        t = min(1.0, (time.monotonic() - self._anim_t0) * 1000.0 / self._anim_ms)
        self._press_scale = self._anim_from + (self._anim_to - self._anim_from) * self._anim_ease(t)
        self.update()
        if t >= 1.0:
            self._press_scale = self._anim_to
            self._anim_timer.stop()



    def paintEvent(self, event) -> None:
        """QStyle 自绘 + painter transform（QSS 样式由 style() 包装层照常应用）。"""
        p = QPainter(self)
        if self._press_scale < 0.999:
            cx, cy = self.width() / 2.0, self.height() / 2.0
            p.translate(cx, cy)
            p.scale(self._press_scale, self._press_scale)
            p.translate(-cx, -cy)
        opt = QStyleOptionButton()
        self.initStyleOption(opt)
        self.style().drawControl(QStyle.ControlElement.CE_PushButton, opt, p, self)
        p.end()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._start_press_anim(0.95, 110, _ease_out_cubic)
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._press_scale < 0.999:
            self._start_press_anim(1.0, 180, _ease_out_back)
        super().mouseReleaseEvent(event)
