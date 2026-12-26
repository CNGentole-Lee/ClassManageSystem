"""DrawResultPopup —— 居中弹窗，带滚动动画、关闭按钮和自动关闭。

单抽和连抽共用：连抽时每个名字占一个格子，同时滚动、一起揭晓。
窗口随人数增大，字号随人数缩小。

揭晓后的停留时长按人数分档（AUTO_CLOSE_TIERS）：1~2 人 5s、3~6 人 20s、
7 人以上 60s——老师念长名单要点名+安排，几秒不够。揭晓后显示倒计时，
点 ✕ 可随时手动关闭。滚动动画固定 1.8s，与停留档位无关。
"""

from __future__ import annotations
import random
import time
from PySide2.QtCore import (
    Qt, QTimer,
)
from PySide2.QtGui import (
    QPainter, QColor, QFont, QFontMetrics,
)
from PySide2.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QGridLayout, QPushButton, QHBoxLayout,
    QApplication,
)

from . import macos_window
from . import theme
from .i18n import tr
from .widgets import ElidedLabel
from .config_store import app_name
from .ja_mode import enabled as _ja_enabled
from .ja_name import JaNameCard


class DrawResultPopup(QWidget):
    """居中无边框弹窗，带滚动名字动画。

    约 1.8 秒快速轮换名字，然后定格在最终结果；有关闭按钮，揭晓后按人数
    停留 5s / 20s / 60s（见 AUTO_CLOSE_TIERS），并显示倒计时。
    """

    ROLL_DURATION_MS = 1800       # 名字轮换的总时长
    ROLL_INTERVAL_MS = 60         # 轮换期间名字切换的间隔
    COUNTDOWN_INTERVAL_MS = 250   # 倒计时刷新间隔（够顺滑，又不费 CPU）

    # 揭晓后停留时长按抽数分档：念 1~2 个名字几秒够，3~6 个要记一下，
    # 7 个以上老师要点名+安排，给足一分钟。写死常量，不做设置项。
    AUTO_CLOSE_TIERS = (
        (2, 5_000),               # 1~2 人
        (6, 20_000),              # 3~6 人
        (float("inf"), 60_000),   # 7 人以上
    )

    CELL_WIDTH = 104
    CELL_HEIGHT = 58

    SUBTITLE_QSS = """
        QLabel {
            color: #FFD700;
            font-family: "%s";
            font-size: 16px;
            font-weight: bold;
            background: transparent;
        }
    """

    # win7-legacy：QSS 状态缓存。滚动期间每个 tick 会对每个 label 设样式，
    # 而 setStyleSheet 会触发样式重解析 + 布局重算，是老机器上的 CPU 热点。
    # 样式字符串只依赖 (状态, 字号, 字体族)，缓存后按需取，并配合脏标记
    # 只在状态真正变化时才调用 setStyleSheet。
    _QSS_CACHE: dict = {}

    @classmethod
    def _cached_qss(cls, state: str, size: int) -> str:
        family = theme.font_family()
        key = (state, int(size), family)
        qss = cls._QSS_CACHE.get(key)
        if qss is None:
            color = "#8fc9e8" if state == "rolling" else "white"
            qss = f"""
                QLabel {{
                    color: {color};
                    font-family: "{family}";
                    font-size: {size}px;
                    font-weight: bold;
                    background: transparent;
                }}
            """
            cls._QSS_CACHE[key] = qss
        return qss

    def __init__(self, parent=None):
        super().__init__(parent)
        self._all_names: list[str] = []
        self._result_names: list[str] = []
        self._name_labels: list[QLabel] = []
        self._label_states: dict = {}  # win7-legacy：样式脏标记
        self._roll_timer: QTimer | None = None
        self._roll_count = 0
        self._auto_close_timer: QTimer | None = None
        self._countdown_timer: QTimer | None = None
        self._close_at = 0.0        # 揭晓时刻 + 停留秒数（time.monotonic）
        self._auto_close_ms = 0     # 本次实际采用的停留时长
        self._last_cd_sec = -1      # 上次显示的秒数（脏标记：秒没变就不重绘）
        # 每次抽取重新计算的布局，在 show_results() 里赋值。
        self._columns = 1
        self._font_size = 40
        self._cell_width = self.CELL_WIDTH
        self._cell_height = self.CELL_HEIGHT

        self._init_ui()

    def _init_ui(self) -> None:
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        # win7-legacy：不使用半透明异形窗口（软件合成开销大）。
        # （已移除半透明窗口属性）
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)

        self.setFixedSize(380, 208)

        # --- 顶部栏 + 关闭按钮 ---
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.addStretch()

        self._close_btn = QPushButton("✕")
        self._close_btn.setFixedSize(30, 30)
        # 老师站在教室后排也要一眼看见：常驻半透明白圈 + 白叉，
        # 悬停/按压转红。原来 transparent + 灰 #ccc 在深色弹窗上几乎隐形。
        self._close_btn.setToolTip(
            tr("关闭结果弹窗", "Close the result popup", "結果ポップアップを閉じる")
        )
        self._close_btn.setStyleSheet("""
            QPushButton {
                background: rgba(255, 255, 255, 38);
                color: #ffffff;
                border: 1px solid rgba(255, 255, 255, 105);
                border-radius: 15px;
                font-size: 17px;
                font-weight: bold;
            }
            QPushButton:hover {
                background: rgba(232, 72, 72, 225);
                border-color: rgba(255, 145, 145, 255);
                color: #ffffff;
            }
            QPushButton:pressed {
                background: rgba(198, 48, 48, 255);
                border-color: rgba(255, 120, 120, 255);
            }
        """)
        self._close_btn.clicked.connect(self._on_close)
        top_bar.addWidget(self._close_btn)

        # --- 自动关闭倒计时（揭晓后才显示）---
        self._countdown = QLabel("")
        self._countdown.setAlignment(Qt.AlignCenter)
        self._countdown.setStyleSheet("""
            QLabel {
                color: rgba(190, 200, 215, 200);
                font-family: "%s";
                font-size: 12px;
                background: transparent;
            }
        """ % theme.font_family())
        self._countdown.hide()

        # --- 副标题 ---
        self._subtitle = QLabel(tr("🎉 恭喜!", "🎉 Congratulations!", "🎉 おめでとうございます！"))
        self._subtitle.setAlignment(Qt.AlignCenter)
        self._subtitle.setStyleSheet(self.SUBTITLE_QSS % theme.font_family())

        # --- 名字网格（每次抽取重建）---
        self._name_host = QWidget()
        self._grid = QGridLayout(self._name_host)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(4)

        # --- 底部署名 ---
        self._footer = QLabel(app_name())
        self._footer.setAlignment(Qt.AlignCenter)
        self._footer.setStyleSheet("""
            QLabel {
                color: rgba(255, 255, 255, 80);
                font-family: "%s";
                font-size: 11px;
                background: transparent;
            }
        """ % theme.font_family())

        # --- 布局 ---
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 8, 20, 12)
        main_layout.setSpacing(4)
        main_layout.addLayout(top_bar)
        main_layout.addWidget(self._countdown)
        main_layout.addStretch()
        main_layout.addWidget(self._subtitle)
        main_layout.addSpacing(6)
        main_layout.addWidget(self._name_host, 0, Qt.AlignCenter)
        main_layout.addStretch()
        main_layout.addWidget(self._footer)

    # --- Public API ---

    def set_name_pool(self, names: list[str]) -> None:
        """Provide the full list of names for the rolling animation."""
        self._all_names = list(names)

    def show_result(self, result_name: str) -> None:
        """Start the rolling animation and reveal a single name."""
        self.show_results([result_name])

    def show_results(self, result_names: list[str]) -> None:
        """Start the rolling animation and reveal `result_names` together."""
        self._result_names = [n for n in result_names if n]
        if not self._result_names:
            return

        self._stop_timers()
        # 复用弹窗：新一轮抽取要把上一轮的倒计时清掉，滚动期间不显示
        self._countdown_timer = None
        self._countdown.hide()
        self._countdown.setText("")
        self._last_cd_sec = -1

        columns, font_size = self._grid_shape(len(self._result_names))
        self._columns = columns
        self._font_size = font_size
        self._cell_width, self._cell_height = self._measure_cell(font_size)
        # 长名字（外国人名动辄 30+ 字符）会把格子撑得比屏幕还宽，
        # 先缩字号，仍放不下就把格子截到屏幕内、交给 ElidedLabel 省略。
        self._cell_width, self._cell_height, font_size = self._clamp_to_screen(
            columns, self._cell_width, self._cell_height, font_size
        )
        self._font_size = font_size

        self._build_name_labels(len(self._result_names))
        self._resize_for(len(self._result_names))
        self._center_on_screen()

        # win7-legacy：3 帧关键帧淡入，替代逐帧 opacity 动画。
        self.setWindowOpacity(0.0)
        self.show()
        QTimer.singleShot(0, lambda: self.setWindowOpacity(0.0))
        QTimer.singleShot(125, lambda: self.setWindowOpacity(0.5))
        QTimer.singleShot(250, lambda: self.setWindowOpacity(1.0))

        # Start rolling
        self._roll_count = 0
        self._subtitle.setText(tr("🎉 抽签中...", "🎉 Drawing...", "🎉 抽選中..."))
        self._subtitle.setStyleSheet(self.SUBTITLE_QSS % theme.font_family())
        for label in self._name_labels:
            self._style_rolling(label)

        self._roll_timer = QTimer(self)
        self._roll_timer.timeout.connect(self._on_roll_tick)
        self._roll_timer.start(self.ROLL_INTERVAL_MS)

    # --- Layout ---

    def _grid_shape(self, count: int) -> tuple[int, int]:
        """(列数, 字号) — more names means more columns and smaller text."""
        if count <= 1:
            return 1, 40
        if count <= 3:
            return count, 32
        if count <= 4:
            return 2, 30
        if count <= 6:
            return 3, 26
        if count <= 8:
            return 4, 22
        return 5, 20

    def _clamp_to_screen(self, columns: int, cell_width: int, cell_height: int,
                         font_size: int) -> tuple[int, int, int]:
        """把格子限制在屏幕可用宽度内（必要时缩字号，最后才省略）。"""
        screen = QApplication.primaryScreen()
        if screen is None:
            return cell_width, cell_height, font_size
        available = max(320, screen.availableGeometry().width() - 80)
        max_cell = max(140, available // max(1, columns) - 8)
        if cell_width <= max_cell:
            return cell_width, cell_height, font_size

        scaled = max(14, int(font_size * max_cell / cell_width))
        new_width, new_height = self._measure_cell(scaled)
        if new_width > max_cell:
            new_width = max_cell        # 剩余部分由 ElidedLabel 显示“…”
        return new_width, new_height, scaled

    def _measure_cell(self, font_size: int) -> tuple[int, int]:
        """Cell size wide enough for the longest name (rolling shows pool names)."""
        font = theme.font(font_size, bold=True)
        fm = QFontMetrics(font)
        pool = self._all_names or self._result_names
        widest = max((fm.horizontalAdvance(n) for n in pool), default=0)
        width = max(self.CELL_WIDTH, widest + 28)
        height = max(self.CELL_HEIGHT, fm.height() + 16)
        if _ja_enabled():
            # 三行：roma(0.45x) + ja(1.0x bold) + zh(0.7x)。
            # 1) 高度：2.15x 是理论值，bold 假名行实际字形更高，留到 2.4x；
            # 2) 宽度：假名行字号是中文行的 1.43 倍，长名（りょうてんらく这种）
            #    会横向溢出——按翻译后的假名串重新量一次宽度，取最大者。
            from .ja_name import translate as _ja_translate, jp_family as _jp_family
            ja_font = theme.font(font_size, bold=True)
            ja_font.setFamily(_jp_family())
            ja_fm = QFontMetrics(ja_font)
            for name in pool:
                _roma, kana, _zh = _ja_translate(name)
                if kana:
                    widest = max(widest, ja_fm.horizontalAdvance(kana))
            width = max(self.CELL_WIDTH, widest + 28)
            height = max(height, round(font_size * 2.4) + 16)
        return width, height

    def _build_name_labels(self, count: int) -> None:
        """Tear down the previous grid and create `count` fresh labels."""
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._name_labels = []
        self._label_states = {}

        for index in range(count):
            if _ja_enabled():
                label = JaNameCard(tr("抽", "?", "抽"), self._font_size)
                label.set_rolling(tr("抽", "?", "抽"))
            else:
                label = ElidedLabel(tr("抽", "?", "抽"))
            label.setFixedSize(self._cell_width, self._cell_height)
            label.setProperty("base_font_size", self._font_size)
            self._grid.addWidget(
                label, index // self._columns, index % self._columns
            )
            self._name_labels.append(label)

    def _resize_for(self, count: int) -> None:
        rows = (count + self._columns - 1) // self._columns
        width = max(380, self._columns * self._cell_width + 56)
        screen = QApplication.primaryScreen()
        if screen is not None:
            width = min(width, max(380, screen.availableGeometry().width() - 40))
        height = 104 + rows * self._cell_height + 44
        self.setFixedSize(width, height)

    def _center_on_screen(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geom = screen.availableGeometry()
        x = geom.center().x() - self.width() // 2
        y = geom.center().y() - self.height() // 2
        self.move(x, y)

    def _apply_label_style(self, label: QLabel, state: str, size: int) -> None:
        """win7-legacy：仅当状态变化时才 setStyleSheet（脏标记 + QSS 缓存）。"""
        if self._label_states.get(label) == state:
            return
        label.setStyleSheet(self._cached_qss(state, size))
        self._label_states[label] = state

    def _style_rolling(self, label: QLabel) -> None:
        if isinstance(label, JaNameCard):
            return  # 三行卡自带样式，别用单行的 QSS 覆盖
        size = label.property("base_font_size") or 36
        self._apply_label_style(label, "rolling", size)

    def _style_final(self, label: QLabel) -> None:
        if isinstance(label, JaNameCard):
            return
        size = (label.property("base_font_size") or 36) + 2
        self._apply_label_style(label, "final", size)

    # --- Internal ---

    def _on_roll_tick(self) -> None:
        self._roll_count += 1
        elapsed = self._roll_count * self.ROLL_INTERVAL_MS

        if elapsed >= self.ROLL_DURATION_MS:
            # Stop rolling — reveal result
            self._stop_timers()
            self._reveal_result()
            return

        # Show a random set of names — distinct within a single frame, so a
        # 连抽 looks like it is rolling real candidates.
        if self._all_names and self._name_labels:
            sample_size = min(len(self._name_labels), len(self._all_names))
            sample = random.sample(self._all_names, sample_size)
            for label, name in zip(self._name_labels, sample):
                if isinstance(label, JaNameCard):
                    label.set_rolling(name)
                else:
                    label.setText(name)

    def _reveal_result(self) -> None:
        """Brief pause with the last random names, then reveal."""
        QTimer.singleShot(100, self._show_final)

    def _show_final(self) -> None:
        for label, name in zip(self._name_labels, self._result_names):
            if isinstance(label, JaNameCard):
                label.set_name(name)
            else:
                label.setText(name)
                self._style_final(label)

        self._subtitle.setText(tr("🎉 恭喜!", "🎉 Congratulations!", "🎉 おめでとうございます！"))
        self._subtitle.setStyleSheet(self.SUBTITLE_QSS % theme.font_family())

        # 揭晓后按人数停留：1~2 人 5s / 3~6 人 20s / 7+ 60s。
        self._auto_close_ms = self._auto_close_ms_for(len(self._result_names))
        self._auto_close_timer = QTimer(self)
        self._auto_close_timer.setSingleShot(True)
        self._auto_close_timer.timeout.connect(self._fade_out)
        self._auto_close_timer.start(self._auto_close_ms)

        # 倒计时：用 monotonic 时钟算剩余，不受定时器抖动影响
        self._close_at = time.monotonic() + self._auto_close_ms / 1000.0
        self._update_countdown()
        self._countdown.show()
        self._countdown_timer = QTimer(self)
        self._countdown_timer.timeout.connect(self._update_countdown)
        self._countdown_timer.start(self.COUNTDOWN_INTERVAL_MS)

    @classmethod
    def _auto_close_ms_for(cls, count: int) -> int:
        """按揭晓人数选停留时长（档位取自 AUTO_CLOSE_TIERS）。"""
        for upper, ms in cls.AUTO_CLOSE_TIERS:
            if count <= upper:
                return ms
        return cls.AUTO_CLOSE_TIERS[-1][1]

    def _update_countdown(self) -> None:
        """刷新「剩余 N 秒」；到点或已关闭就清空。"""
        remaining = self._close_at - time.monotonic()
        if remaining <= 0:
            self._countdown.setText("")
            return
        secs = max(1, int(remaining + 0.999))   # 向上取整，避免一上来就显示 59
        if secs == self._last_cd_sec:
            return                              # 这一秒已经刷过，跳过
        self._last_cd_sec = secs
        self._countdown.setText(tr(
            "将在 {n} 秒后自动关闭 · 点 ✕ 可立即关闭",
            "Auto-closes in {n}s · click ✕ to close now",
            "あと {n} 秒で自動的に閉じます · ✕ ですぐ閉じられます",
            n=secs,
        ))

    def _fade_out(self) -> None:
        """win7-legacy：3 帧关键帧淡出后关闭，替代逐帧动画。"""
        self._stop_timers()
        self._countdown.setText("")
        QTimer.singleShot(0, lambda: self.setWindowOpacity(0.5))
        QTimer.singleShot(200, lambda: self.setWindowOpacity(0.0))
        QTimer.singleShot(400, self._on_close)

    def showEvent(self, event) -> None:
        """显示时套用 macOS 浮层属性。

        结果弹窗也要盖在全屏 PPT 之上，否则老师点完抽选什么也看不到。
        非 macOS 上是空操作。
        """
        super().showEvent(event)
        macos_window.make_overlay(self)

    def _on_close(self) -> None:
        self._stop_timers()
        self._countdown.hide()
        self._countdown.setText("")
        self.hide()

    def _stop_timers(self) -> None:
        for t in (self._roll_timer, self._auto_close_timer, self._countdown_timer):
            if t is not None:
                t.stop()
        self._roll_timer = None
        self._auto_close_timer = None
        self._countdown_timer = None

    # --- Painting ---

    def paintEvent(self, event) -> None:
        # win7-legacy：纯方角 + 不透明纯色填充。老机器上 QPainterPath 圆角
        # + alpha 混合是软件渲染热点，改为一次 fillRect（最省 CPU）。
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(25, 25, 35))
        painter.end()
