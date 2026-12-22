"""PointsWindow —— 小组积分管理面板.

六张小组卡片排成网格。先点卡片把它展开，露出 -1 / +1 / +2 / +3 四个按钮，
点按钮即应用对应增减。同一时刻只展开一张卡片，老师始终知道下一击落在哪组。

每次改动都交给 ConfigStore：它会先让原生模块 cmd_native 校验并追加一条
签名事件（Data/ledger.esc），再防抖把缓存写入加密的 config.dat（明文
config.ini 只是查看副本）。分数以事件链重放结果为准，跨重启保留。
每次分数变动还会自动追加一条加密的操作日志，唯一入口是底栏
「小组数量...」旁边的「操作日志」按钮（见 _LogViewerDialog）。
"""

from PySide6.QtCore import Qt, QTimer, Signal, Property, QPropertyAnimation, QEasingCurve
from namepicker.anim import PressScaleButton
from namepicker import genie
from PySide6.QtGui import QAction, QFontDatabase
from PySide6.QtWidgets import (
    QWidget, QFrame, QLabel, QPushButton, QGridLayout, QVBoxLayout,
    QHBoxLayout, QMessageBox, QInputDialog, QSizePolicy, QMenu,
    QScrollArea, QLayout, QDialog, QPlainTextEdit, QCheckBox,
)

from namepicker import i18n, log_store, macos_window, theme
from namepicker.i18n import tr
from namepicker.widgets import ElidedLabel
# V4：组数由预设决定，面板不再需要组数上下限

# 每个操作按钮对应的增减量，按显示顺序。
DELTAS = (-1, 1, 2, 3)
# 键盘快捷键到增减量的映射（讲台上用键盘，不用鼠标找按钮）。
DELTA_KEYS = {Qt.Key_1: -1, Qt.Key_2: 1, Qt.Key_3: 2, Qt.Key_4: 3}

COLUMNS = 3
CARD_HEIGHT = 200

_CARD_QSS = """
QFrame#card {
    background: %(bg)s;
    border: 2px solid %(border)s;
    border-radius: 14px;
}
QFrame#card QLabel { background: transparent; }
QFrame#card QLabel#groupName {
    color: %(name)s;
    font-family: "%(family)s";
    font-size: 17px;
    font-weight: bold;
}
QFrame#card QLabel#score {
    color: %(score)s;
    font-family: "%(family)s";
    font-size: 44px;
    font-weight: bold;
}
QFrame#card QLabel#deltaBadge {
    color: %(badge)s;
    font-family: "%(family)s";
    font-size: 18px;
    font-weight: bold;
}
QFrame#card QLabel#hint {
    color: %(hint)s;
    font-family: "%(family)s";
    font-size: 12px;
}
QFrame#card QPushButton {
    font-family: "%(family)s";
    font-size: 15px;
    font-weight: bold;
    border-radius: 8px;
    padding: 6px 0;
}
QFrame#card QPushButton#minus {
    background: %(minus_bg)s;
    color: %(minus_fg)s;
    border: 1px solid %(minus_border)s;
}
QFrame#card QPushButton#minus:hover { background: %(minus_hover)s; }
QFrame#card QPushButton#plus {
    background: %(plus_bg)s;
    color: %(plus_fg)s;
    border: 1px solid %(plus_border)s;
}
QFrame#card QPushButton#plus:hover { background: %(plus_hover)s; }
QFrame#card QPushButton:pressed {
    background: %(pressed_bg)s;
    color: %(pressed_fg)s;
}
"""


def _score_color(score: int) -> str:
    """分数颜色：正/负/零，跟随主题（深色下用更亮的绿/红保证对比度）。"""
    if score > 0:
        return theme.c("success")
    if score < 0:
        return theme.c("danger")
    return theme.c("text")


class GroupCard(QFrame):
    """一张可选中展开的小组卡片，收起时只显名称和分数，展开后露出按钮。"""

    delta_requested = Signal(int, int)   # (group_index, delta)
    selected = Signal(int)               # (group_index)
    rename_requested = Signal(int)
    reset_requested = Signal(int)

    BADGE_MS = 1200

    @property
    def index(self) -> int:
        """小组序号（1 起）。"""
        return self._index

    def __init__(self, index: int, group_name: str, score: int, parent=None):
        super().__init__(parent)
        self._index = index
        self._score = score
        self._selected = False
        self._buttons: list[QPushButton] = []
        self._style_key: tuple | None = None
        self._badge_color: str = ""
        self._badge_timer: QTimer | None = None

        self.setObjectName("card")
        self.setFixedHeight(CARD_HEIGHT)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

        self._build_ui(group_name)

        # 徽标定时器只建一次、永久复用。每次点击都重建 QTimer（且带 Python
        # lambda 连接）会让旧的定时器对象在 C++ 侧和 Python 侧失配，是常见的崩溃来源。
        self._badge_timer = QTimer(self)
        self._badge_timer.setSingleShot(True)
        self._badge_timer.timeout.connect(self._clear_badge)

        self._shown = 0.0          # CountUp 当前显示值（动画起点）
        self.set_score(score)
        self.set_selected(False)

    # --- 构建界面 ---

    def _build_ui(self, group_name: str) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(2)

        self._name_label = ElidedLabel(group_name)
        self._name_label.setObjectName("groupName")
        layout.addWidget(self._name_label)

        # 分数行：大数字 + 短暂闪现的 "+2" 徽标
        score_row = QHBoxLayout()
        score_row.setSpacing(4)
        score_row.addStretch()

        # 左镜像占位：与右侧 38px 徽标区对称 —— 分数数字严格居中，
        # 且徽标出现/消失时数字不左右跳动（否则每次加分数字会横跳 21px）。
        self._badge_spacer = QLabel("")
        self._badge_spacer.setFixedWidth(38)
        score_row.addWidget(self._badge_spacer)

        self._score_label = QLabel("0")
        self._score_label.setObjectName("score")
        self._score_label.setAlignment(Qt.AlignCenter)
        score_row.addWidget(self._score_label)

        self._badge_label = QLabel("")
        self._badge_label.setObjectName("deltaBadge")
        self._badge_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._badge_label.setFixedWidth(38)
        score_row.addWidget(self._badge_label)

        score_row.addStretch()
        layout.addLayout(score_row)

        layout.addStretch()

        # 操作按钮 —— 卡片展开前隐藏
        self._ops = QWidget()
        ops_layout = QGridLayout(self._ops)
        ops_layout.setContentsMargins(0, 0, 0, 0)
        ops_layout.setSpacing(6)
        for i, delta in enumerate(DELTAS):
            btn = PressScaleButton("-1" if delta < 0 else f"+{delta}")
            btn.setObjectName("minus" if delta < 0 else "plus")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.clicked.connect(
                lambda _checked=False, d=delta: self._on_delta(d)
            )
            ops_layout.addWidget(btn, i // 2, i % 2)
            self._buttons.append(btn)
        self._ops.hide()
        layout.addWidget(self._ops)

        self._hint_label = QLabel(tr("点击展开操作", "Click to expand", "クリックして操作を展開"))
        self._hint_label.setObjectName("hint")
        self._hint_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._hint_label)

    # --- 公共接口 ---

    def group_index(self) -> int:
        return self._index

    def set_group_name(self, name: str) -> None:
        self._name_label.setText(name)

    def set_score(self, score: int) -> None:
        self._score = score
        # CountUp：从当前显示值滚动到新值（OutCubic ~350ms，Apple 手感）。
        # 连续点击时从动画当前值续走，不跳变；无变化则直接落值。
        if not hasattr(self, "_count_anim"):
            self._count_anim = QPropertyAnimation(self, b"shownScore")
            self._count_anim.setDuration(350)
            self._count_anim.setEasingCurve(QEasingCurve.OutCubic)
        self._count_anim.stop()
        if int(round(self._shown)) == int(score):
            self._shown = float(score)
            self._score_label.setText(str(score))
        else:
            self._count_anim.setStartValue(float(self._shown))
            self._count_anim.setEndValue(float(score))
            self._count_anim.start()
        self._apply_style()

    @Property(float)
    def shownScore(self) -> float:
        """CountUp 动画驱动的"当前显示分数"。"""
        return self._shown

    @shownScore.setter
    def shownScore(self, v: float) -> None:
        self._shown = v
        self._score_label.setText(str(int(round(v))))

    def score(self) -> int:
        return self._score

    def flash(self, delta: int) -> None:
        """在分数旁短暂显示刚应用的增减量。"""
        self._badge_label.setText(f"{delta:+d}")
        color = theme.c("success") if delta > 0 else theme.c("danger")
        if color != self._badge_color:
            self._badge_color = color
            self._badge_label.setStyleSheet(f"color: {color};")
        self._badge_timer.start(self.BADGE_MS)

    def _clear_badge(self) -> None:
        self._badge_label.setText("")

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        self._ops.setVisible(selected)
        self._hint_label.setVisible(not selected)
        self._apply_style()

    def is_selected(self) -> bool:
        return self._selected

    # --- 事件 ---

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.selected.emit(self._index)
            event.accept()
            return
        if event.button() == Qt.RightButton:
            self._show_context_menu(event.globalPos())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.rename_requested.emit(self._index)
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def _on_delta(self, delta: int) -> None:
        # 按钮只在卡片选中时可见，所以这里重发 selected 是多余的，而且会让
        # 六张卡片在每次点击时全部重新套样式，连续加分时给样式引擎造成高频
        # 重刷。只有确实处于未选中态（键盘焦点边界情况）才补发。
        if not self._selected:
            self.selected.emit(self._index)
        self.delta_requested.emit(self._index, delta)

    def _show_context_menu(self, pos) -> None:
        menu = QMenu(self)
        rename_action = QAction(tr("重命名此组...", "Rename group...", "このグループの名前を変更..."), self)
        rename_action.triggered.connect(lambda: self.rename_requested.emit(self._index))
        menu.addAction(rename_action)

        zero_action = QAction(tr("清零此组积分", "Clear this group", "このグループのスコアをゼロにする"), self)
        zero_action.triggered.connect(lambda: self.reset_requested.emit(self._index))
        menu.addAction(zero_action)

        menu.exec(pos)

    # --- 样式 ---

    def _apply_style(self) -> None:
        # 只有可见状态真正变化时才重套样式。每次点击都对六张卡片各调一次
        # setStyleSheet 会造成高频重刷，连续加分时可能让 Qt 崩溃；分数数字会变，
        # 但颜色只在正负号切换时变，所以按 (选中态, 颜色) 做缓存。
        key = (self._selected, _score_color(self._score))
        if key == self._style_key:
            return
        self._style_key = key
        self.setStyleSheet(_CARD_QSS % {
            "bg": theme.c("card_selected") if self._selected else theme.c("card"),
            "border": (theme.c("card_border_selected") if self._selected
                       else theme.c("card_border")),
            "name": theme.c("text_strong"),
            "score": _score_color(self._score),
            "badge": theme.c("success"),
            "hint": theme.c("hint"),
            "family": theme.font_family(),
            "minus_bg": theme.c("minus_bg"),
            "minus_fg": theme.c("minus_fg"),
            "minus_border": theme.c("minus_border"),
            "minus_hover": theme.c("minus_hover"),
            "plus_bg": theme.c("plus_bg"),
            "plus_fg": theme.c("plus_fg"),
            "plus_border": theme.c("plus_border"),
            "plus_hover": theme.c("plus_hover"),
            "pressed_bg": theme.c("pressed_bg"),
            "pressed_fg": theme.c("pressed_fg"),
        })


class PointsWindow(QWidget):
    """独立的顶层窗口，容纳全部小组卡片。"""

    SAVE_DEBOUNCE_MS = 400
    MAX_UNDO = 200

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self._store = store
        self._cards: list[GroupCard] = []
        self._selected_index = 0
        self._undo_stack: list[tuple[int, int]] = []   # (group_index, delta)
        self._save_timer: QTimer | None = None
        self._closing = False

        self._init_ui()
        self._load_from_store()

    # --- 构建界面 ---

    def _init_ui(self) -> None:
        self.setWindowTitle(tr("积分管理 — 小组加减分", "Points — group scores", "ポイント管理 — グループの加点・減点"))
        self.setMinimumSize(760, 560)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        # 顶栏
        header = QHBoxLayout()
        self._title_label = QLabel(tr("小组积分", "Group points", "グループポイント"))
        self._title_label.setFont(theme.font(15, bold=True))
        header.addWidget(self._title_label)
        header.addStretch()
        self._hint_top = QLabel(tr(
            "单击小组展开操作 · 双击组名可重命名 · 快捷键 1/2/3/4 = -1/+1/+2/+3",
            "Click a group to expand · double-click the name to rename · keys 1/2/3/4 = -1/+1/+2/+3", "グループをクリックで操作を展開 · 名前をダブルクリックで変更 · ショートカット 1/2/3/4 = -1/+1/+2/+3"))
        self._hint_top.setStyleSheet(f"color: {theme.c('muted')}; font-size: 12px;")
        header.addWidget(self._hint_top)
        layout.addLayout(header)

        # 卡片网格放在滚动区域内。小组数量可配置到 MAX_GROUP_COUNT，
        # 那么多卡片（8 行 × 200px）比任何窗口都高，必须能滚动。
        grid_host = QWidget()
        self._grid = QGridLayout(grid_host)
        self._grid.setSpacing(12)
        self._grid.setContentsMargins(0, 0, 0, 0)
        # SetMinimumSize 让布局把真实最小高度施加到 grid_host 上。不加的话，
        # 子控件布局不会阻止滚动区域把它压扁到视口高度，多出来的行会被直接
        # 裁掉 —— 没有滚动条，卡片看不到。
        self._grid.setSizeConstraint(QLayout.SetMinimumSize)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setWidget(grid_host)
        layout.addWidget(scroll, 1)

        # 底栏
        footer = QHBoxLayout()
        self._undo_btn = PressScaleButton(tr("撤销 (Ctrl+Z)", "Undo (Ctrl+Z)", "元に戻す (Ctrl+Z)"))
        self._undo_btn.setEnabled(False)
        self._undo_btn.clicked.connect(self.undo)
        footer.addWidget(self._undo_btn)

        self._reset_all_btn = PressScaleButton(tr("全部清零", "Clear all", "すべてゼロにする"))
        self._reset_all_btn.clicked.connect(self._on_reset_all)
        footer.addWidget(self._reset_all_btn)

        # 「小组数量...」已删除：V4 起组数只能由「预设」决定。
        # 面板上一个改组数的入口就是一条绕过预设的后门，删掉它才不会出现
        # "预设 4 组、面板 6 张卡"这种自相矛盾的状态。

        # 操作日志的唯一入口：紧挨着「小组数量...」。除此之外程序里没有任何
        # 地方能读到日志（磁盘上只有密文，也没有明文副本）。
        self._log_btn = PressScaleButton(tr("操作日志", "Log", "操作ログ"))
        self._log_btn.setToolTip(tr("查看小组积分变动记录（加密存储，只读，可自动回档）",
                                    "View score changes (encrypted, read-only, auto-restored)", "グループスコアの変動履歴を表示（暗号化保存・読み取り専用・自動復元可）"))
        self._log_btn.clicked.connect(self.show_log_viewer)
        footer.addWidget(self._log_btn)

        footer.addStretch()

        self._status_label = QLabel("")
        self._status_label.setStyleSheet(f"color: {theme.c('muted')}; font-size: 12px;")
        footer.addWidget(self._status_label)

        self._config_label = QLabel("")
        self._config_label.setStyleSheet(f"color: {theme.c('faint')}; font-size: 11px;")
        self._config_label.setToolTip(tr("积分数据保存在此文件中", "Scores are stored in this file", "スコアデータはこのファイルに保存されます"))
        footer.addWidget(self._config_label)

        layout.addLayout(footer)

    # --- 语言热切换（惰性求值 + 脏标记）-----------------------------
    def mark_translate_dirty(self) -> None:
        """语言变了：可见就立即刷，隐藏只打标记（showEvent 时补刷）。"""
        self._translate_dirty = True
        if self.isVisible():
            self.retranslate()

    def retranslate(self) -> None:
        """重新求值静态文案。动态数据（组名/分数/状态）由数据刷新路径负责。"""
        self._translate_dirty = False
        self.setWindowTitle(tr("积分管理 — 小组加减分", "Points — group scores", "ポイント管理 — グループの加点・減点"))
        self._title_label.setText(tr("小组积分", "Group points", "グループポイント"))
        self._hint_top.setText(tr(
            "单击小组展开操作 · 双击组名可重命名 · 快捷键 1/2/3/4 = -1/+1/+2/+3",
            "Click a group to expand · double-click the name to rename · keys 1/2/3/4 = -1/+1/+2/+3",
            "グループをクリックで操作を展開 · 名前をダブルクリックで変更 · ショートカット 1/2/3/4 = -1/+1/+2/+3"))
        self._undo_btn.setText(tr("撤销 (Ctrl+Z)", "Undo (Ctrl+Z)", "元に戻す (Ctrl+Z)"))
        self._log_btn.setText(tr("操作日志", "Log", "操作ログ"))
        self._reset_all_btn.setText(tr("全部清零", "Clear all", "すべてゼロにする"))
        self._log_btn.setToolTip(tr(
            "查看小组积分变动记录（加密存储，只读，可自动回档）",
            "View score changes (encrypted, read-only, auto-restored)",
            "グループスコアの変動履歴を表示（暗号化保存・読み取り専用・自動復元可）"))
        self._config_label.setToolTip(tr(
            "积分数据保存在此文件中", "Scores are stored in this file", "スコアデータはこのファイルに保存されます"))
        self._config_label.setText(tr("配置: {p}", "Config: {p}", "設定: {p}", p=self._store.path))
        # 卡片里有静态标签（清零 / 重命名按钮等），重建它们
        self._build_cards()
        self._select_card(self._selected_index if hasattr(self, "_selected_index") else 1)

    def _load_from_store(self) -> None:
        """按当前配置值创建卡片。"""
        self._build_cards()
        self._config_label.setText(tr("配置: {p}", "Config: {p}", "設定: {p}", p=self._store.path))
        self._set_status(tr("已就绪", "Ready", "準備完了"), ok=True)
        self._select_card(1)

    def _build_cards(self) -> None:
        """为每个小组建一张卡片并连好信号。"""
        for i in range(1, self._store.group_count + 1):
            card = GroupCard(i, self._store.get_group_name(i), self._store.get_score(i))
            card.selected.connect(self._on_card_selected)
            card.delta_requested.connect(self.apply_delta)
            card.rename_requested.connect(self._on_rename)
            card.reset_requested.connect(self._on_reset_one)
            self._grid.addWidget(card, (i - 1) // COLUMNS, (i - 1) % COLUMNS)
            self._cards.append(card)

    def _rebuild_cards(self) -> None:
        """销毁旧卡片、重建一套（小组数量变化后调用）。

        撤销栈一并清空：它存的是 (组下标, 增量)，重建后这些下标不再指向同一批小组。
        """
        for card in self._cards:
            # 先 hide()。可见控件一旦解除父级，就会变成顶层窗口 —— 不加这句，
            # 每张旧卡片都会在新卡片构建期间在屏幕上闪成一个独立小窗。
            card.hide()
            self._grid.removeWidget(card)
            card.setParent(None)
            card.deleteLater()
        self._cards.clear()
        self._undo_stack.clear()
        self._undo_btn.setEnabled(False)
        self._selected_index = 0
        self._build_cards()
        self._select_card(1)

    # --- Public API ---

    def show_and_activate(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()

    def showEvent(self, event) -> None:
        """显示时套用 macOS 浮层属性：课堂中打开面板加分时，PPT 可能还在全屏。"""
        super().showEvent(event)
        macos_window.make_overlay(self)
        # 隐藏时切过语言 → 现在补刷（惰性求值）
        if getattr(self, "_translate_dirty", False):
            self.retranslate()

    def reload_from_store(self, ok: bool = True) -> None:
        """从 store 重新读取组名、分数和小组数量。

        用重建而非原地修补：彻底重置会把小组数量打回出厂默认值，卡片数可能变化。
        """
        self._rebuild_cards()
        self._set_status(tr("已重置", "Reset", "リセットしました") if ok
                         else tr("重置未生效", "Reset did not apply", "リセットが反映されませんでした"), ok=ok)

    def apply_delta(self, index: int, delta: int) -> None:
        """给小组 index（1 起）加分 delta 并落盘。"""
        card = self._card(index)
        if card is None:
            return

        new_score = card.score() + delta
        self._store.set_score(index, new_score, reason=f"{delta:+d}")
        # 以 store（也就是 C++ 的状态）为准：规则可能夹紧或拒绝
        card.set_score(self._store.get_score(index))
        card.flash(delta)

        self._undo_stack.append((index, delta))
        if len(self._undo_stack) > self.MAX_UNDO:
            self._undo_stack.pop(0)
        self._undo_btn.setEnabled(True)

        self._schedule_save()

    def undo(self) -> None:
        """撤销最近一次操作。"""
        if not self._undo_stack:
            return
        index, delta = self._undo_stack.pop()
        card = self._card(index)
        if card is None:
            return

        new_score = card.score() - delta
        self._store.set_score(index, new_score,
                                  reason=i18n.both("撤销 {d:+d}", "undo {d:+d}", d=delta))
        card.set_score(self._store.get_score(index))
        card.flash(-delta)

        self._undo_btn.setEnabled(bool(self._undo_stack))
        self._schedule_save()

    def save_now(self) -> bool:
        """立即把未落盘的改动写入 config.ini。

        不碰界面：这同时也是 closeEvent 的路径，窗口正在关闭时对控件重套样式
        （setStyleSheet）在快速输入下是 Qt 的崩溃风险。
        """
        if self._save_timer is not None:
            self._save_timer.stop()
        return self._write(update_status=False)

    # --- 内部实现 ---

    def _card(self, index: int) -> GroupCard | None:
        if 1 <= index <= len(self._cards):
            return self._cards[index - 1]
        return None

    def _select_card(self, index: int) -> None:
        if self._card(index) is None:
            return
        self._selected_index = index
        for card in self._cards:
            card.set_selected(card.group_index() == index)

    def _on_card_selected(self, index: int) -> None:
        self._select_card(index)

    def _on_rename(self, index: int) -> None:
        card = self._card(index)
        if card is None:
            return
        current = self._store.get_group_name(index)
        name, ok = QInputDialog.getText(
            self, tr("重命名小组", "Rename group", "グループ名を変更"), tr("新的小组名称:", "New group name:", "新しいグループ名:"),
            text=current
        )
        if not ok:
            return
        name = name.strip()
        if not name or name == current:
            return
        self._store.set_group_name(index, name)
        card.set_group_name(self._store.get_group_name(index))
        self._schedule_save()

    def _on_reset_one(self, index: int) -> None:
        card = self._card(index)
        if card is None:
            return
        name = self._store.get_group_name(index)
        reply = QMessageBox.question(
            self, tr("确认", "Confirm", "適用"),
            tr("确定要把「{n}」的积分清零吗？", "Clear the score of \"{n}\"?", "「{n}」のスコアをゼロにしますか？", n=name),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self._store.set_score(index, 0,
                                  reason=i18n.both("清零此组", "clear group"))
        card.set_score(self._store.get_score(index))
        self._schedule_save()

    def _on_reset_all(self) -> None:
        reply = QMessageBox.question(
            self, tr("确认", "Confirm", "適用"),
            tr("确定要把所有小组的积分清零吗？此操作不可撤销。",
               "Clear all group scores? This cannot be undone.", "すべてのグループのスコアをゼロにしますか？この操作は取り消せません。"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return
        self._store.reset_scores(reason=i18n.both("全部清零", "clear all"))
        for card in self._cards:
            card.set_score(self._store.get_score(card.index))
        self._undo_stack.clear()
        self._undo_btn.setEnabled(False)
        self._schedule_save()

    def apply_profile(self, profile: dict | None) -> bool:
        """跟随预设：组数、组名、分数全都从当前预设重新读。

        返回 False 表示当前预设没启用小组制（组数 0），调用方应当拒绝打开面板。

        关键：**每次切换都要重建卡片**，不只是组数变化的时候。分数的读取
        发生在 _build_cards() 里（get_group_name / get_score 现在都按当前预设
        取）。以前只在组数不同才重建，于是两个组数相同的预设互相切换时，
        卡片还显示上一个预设的分数 —— 数据层其实已经独立了，只是界面没刷新，
        看起来就像「积分没有随预设独立」。重建会一并清掉撤销栈：旧的
        (组下标, 增量) 指向的是另一门课，撤销它会改错分数。
        """
        count = int(profile.get("group_count", 0)) if profile else 0
        if count <= 0:
            return False
        # 切换前取消上一预设未决的防抖保存，避免定时器在新预设上写旧状态。
        if self._save_timer is not None:
            self._save_timer.stop()
        self._rebuild_cards()                 # 读当前预设的组数/组名/分数
        self._set_profile_label(profile)
        self._set_status(tr("已就绪", "Ready", "準備完了"), ok=True)
        return True

    def _set_profile_label(self, profile: dict | None) -> None:
        name = (profile or {}).get("name", "")
        self._config_label.setText(
            tr("预设: {n}", "Profile: {n}", "プリセット: {n}", n=name) if name else "")

    def _schedule_save(self) -> None:
        """把快速连点合并成一次写入。"""
        self._set_status(tr("保存中...", "Saving...", "保存中..."), ok=True)
        if self._save_timer is None:
            # 只建一次、永久复用 —— 不要每次点击都重建 QTimer。
            self._save_timer = QTimer(self)
            self._save_timer.setSingleShot(True)
            self._save_timer.timeout.connect(self._on_save_timeout)
        self._save_timer.start(self.SAVE_DEBOUNCE_MS)

    def _on_save_timeout(self) -> None:
        if self._closing:
            return  # 窗口正在关闭，save_now() 已经写过数据
        self._write(update_status=True)

    def _write(self, update_status: bool = True) -> bool:
        ok = self._store.save()
        if update_status and not self._closing:
            if ok:
                self._set_status(tr("已保存", "Saved", "保存しました"), ok=True)
            else:
                self._set_status(tr("保存失败: {e}", "Save failed: {e}", "保存失敗: {e}", e=self._store.last_error()), ok=False)
        return ok

    def _set_status(self, text: str, ok: bool = True) -> None:
        self._status_label.setText(text)
        self._status_label.setStyleSheet(
            f"color: {theme.c('muted')}; font-size: 12px;" if ok
            else f"color: {theme.c('danger')}; font-size: 12px; font-weight: bold;"
        )

    # --- 事件 ---

    def keyPressEvent(self, event) -> None:
        if event.modifiers() & Qt.ControlModifier and event.key() == Qt.Key_Z:
            self.undo()
            event.accept()
            return
        delta = DELTA_KEYS.get(event.key())
        if delta is not None and self._selected_index:
            self.apply_delta(self._selected_index, delta)
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:
        # 落盘未保存的分数改动，不做界面操作（见 save_now）。
        self._closing = True
        self.save_now()
        # Dock Genie：面板变形后被悬浮球吸进去（球隐藏/缺失时内部自动跳过）。
        genie.suck_in(self)
        event.accept()

    # --- 操作日志（唯一查看入口）---

    def show_log_viewer(self) -> None:
        """打开只读的操作日志查看器。

        这是全程序读取操作日志的唯一入口：日志只有密文落盘（没有明文副本），
        也不出现在托盘菜单或管理面板里。
        """
        profile = self._store.active_profile()
        dialog = _LogViewerDialog(self._store.path, self,
                                  profile_name=str((profile or {}).get("name", "")))
        dialog.exec()


class _LogViewerDialog(QDialog):
    """操作日志查看器：只读，最新记录在最上面。"""

    def __init__(self, config_path: str, parent=None, profile_name: str = ""):
        super().__init__(parent)
        self._profile_name = profile_name
        self._entries: list[tuple] = []
        self.setWindowTitle(tr("操作日志 — 只读", "Operation log — read-only", "操作ログ — 読み取り専用"))
        self.setMinimumSize(660, 460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(8)

        view = log_store.load(config_path)
        entries = list(reversed(view.entries))   # 最新的排在最前面

        if view.entries:
            title_text = tr("共 {n} 条记录", "{n} entries", "計 {n} 件", n=len(view.entries))
            if view.seq > len(view.entries):
                title_text += tr(
                    "（历史累计 {s} 条，只保留最近 {n} 条）",
                    " ({s} total, showing the latest {n})", "（累計 {s} 件、最新 {n} 件のみ表示）",
                    s=view.seq, n=len(view.entries))
        else:
            title_text = tr("暂无记录", "No entries yet", "記録がありません")
        title = QLabel(title_text)
        title.setFont(theme.font(12, bold=True))
        layout.addWidget(title)

        # V4：默认只看当前预设。一门课一个预设，混在一起看等于没有重点；
        # 要对账（"这节课的都在这儿吗"）时再勾上"显示全部"。
        self._show_all_box = QCheckBox(tr("显示全部预设", "Show all profiles", "すべてのプリセットを表示"))
        self._show_all_box.setChecked(not profile_name)
        self._show_all_box.setEnabled(bool(profile_name))
        self._show_all_box.toggled.connect(self._render)
        layout.addWidget(self._show_all_box)

        # 数据来源与自动回档提示
        source_names = {
            "main": tr("加密主文件", "encrypted main file", "暗号化メインファイル"),
            "bak": tr("同目录加密备份", "encrypted .bak", "同一フォルダ内の暗号化バックアップ"),
            "hidden": tr("系统级隐蔽备份", "system-level hidden backup", "システムレベルの隠しバックアップ"),
            "empty": tr("无", "none", "なし"),
        }
        info = QLabel(
            tr("加密保存于 {p}", "Encrypted at {p}", "{p} に暗号化保存",
               p=log_store.log_path_for(config_path))
            + tr("（另有同目录 .bak 与系统级隐蔽备份，可自动回档）",
                " (plus a .bak and a system-level hidden backup for auto-restore)", "（同じフォルダの .bak とシステムレベルの隠しバックアップもあり、自動復元可能）")
            + "\n" + tr("本次读取自：{s}", "Read from: {s}", "今回の読み出し元: {s}",
                          s=source_names.get(view.source, view.source))
        )
        if view.source in ("bak", "hidden"):
            info.setText(info.text() + "\n" + tr(
                "⚠ 主日志被篡改、丢失或回滚过，已自动从更新的一份副本恢复。",
                "⚠ The main log was tampered with, lost or rolled back; restored from a newer copy.", "⚠ メインログが改ざん・消失・ロールバックされたため、新しいコピーから自動復元しました。"))
        info.setStyleSheet(f"color: {theme.c('muted')}; font-size: 12px;")
        info.setWordWrap(True)
        layout.addWidget(info)

        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        # 深色模式下必须同时设 color，否则 QPlainTextEdit 会继承系统浅色文字，
        # 落在浅色背景上几乎看不见（这就是「深色模式字体观感差」最严重的一处）。
        text.setStyleSheet(
            f"background: {theme.c('log_bg')}; color: {theme.c('text')};"
            f" border: 1px solid {theme.c('view_border')};"
        )
        self._text = text
        self._entries = list(entries)
        self._render()
        layout.addWidget(text, 1)

        tip = QLabel(tr(
            "日志只增不减：修改或删除都会被下一份副本修回来，「彻底重置」也不会清空它。",
            "The log is append-only: edits or deletions are repaired from a copy, and even a full reset keeps it.", "ログは追加のみ: 変更や削除は次のコピーで修復され、「完全リセット」でも消去されません。"))
        tip.setStyleSheet(f"color: {theme.c('faint')}; font-size: 11px;")
        tip.setWordWrap(True)
        layout.addWidget(tip)

        buttons = QHBoxLayout()
        buttons.addStretch()
        close_btn = PressScaleButton(tr("关闭", "Close", "閉じる"))
        close_btn.setDefault(True)
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

    def _render(self) -> None:
        """按「显示全部」勾选状态重绘正文。"""
        if not hasattr(self, "_text"):
            return
        show_all = not self._profile_name or self._show_all_box.isChecked()
        marker = f"[{self._profile_name}] " if self._profile_name else ""
        shown = [
            item for item in self._entries
            if show_all or (marker and str(item[1]).startswith(marker))
        ]
        if not shown:
            if self._entries and not show_all:
                self._text.setPlainText(tr(
                    "当前预设「{n}」还没有任何记录。\n勾选上方「显示全部预设」可以看到其他课。",
                    "No entries for the current profile \"{n}\" yet.\n"
                    "Tick \"Show all profiles\" above to see the others.", "現在のプリセット「{n}」にはまだ記録がありません。\n上の「すべてのプリセットを表示」をチェックすると他の授業が見られます。",
                    n=self._profile_name))
            else:
                self._text.setPlainText(tr(
                    "还没有任何积分变动记录。\n每次加分 / 减分 / 撤销 / 清零 / 改组数都会自动记一条。",
                    "No score changes yet.\n"
                    "Every add / subtract / undo / clear / group-count change is logged.", "スコア変動の記録がまだありません。\n加点 / 減点 / 元に戻す / ゼロ化 / グループ数変更のたびに自動記録されます。"))
            return
        lines = []
        for stamp, zh, en in shown:
            # 双语条目：中文一行，英文紧跟在下一行；老记录只有一段文本
            lines.append(f"[{stamp}] {zh}")
            if en and en != zh:
                lines.append(f"           {en}")
        self._text.setPlainText("\n".join(lines))
