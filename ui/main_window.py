"""MainWindow — Configuration and management window for the name picker."""

import os
import sys

try:  # 注册表模块只在 Windows 上存在；macOS/Linux 下没有它
    import winreg
except ImportError:  # pragma: no cover - 取决于运行平台
    winreg = None

from PySide6.QtCore import Qt, QSettings, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QBrush
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QFileDialog,
    QListWidget, QListWidgetItem, QTableView,
    QSpinBox, QGroupBox, QSplitter, QHeaderView,
    QSystemTrayIcon, QMenu, QMessageBox, QInputDialog,
    QApplication, QAbstractItemView, QCheckBox, QComboBox,
)

from namepicker.history_model import HistoryModel

from namepicker import about_dialog, dialogs, i18n, theme, wipe_dialog
from namepicker.config_store import app_name
from namepicker.i18n import tr
from namepicker.anim import PressScaleButton
from namepicker import genie

#: 开机自启动时附带的参数：只出悬浮球，不弹管理面板。
#: 老师开机是为了上课，不是改配置；面板要用时点悬浮球右键。
SILENT_FLAG = "--silent"


class MainWindow(QMainWindow):
    """Main management window for loading names, viewing history, settings."""

    REFRESH_INTERVAL_MS = 2000  # refresh cooldown display every 2s
    REG_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
    REG_VALUE_NAME = "RandomNamePicker"
    # macOS 用 LaunchAgent 实现同一功能（winreg 在 macOS 上不存在）
    AUTOSTART_LABEL = "com.namepicker.randomnamepicker"
    MACOS_AGENT_DIR = os.path.join(os.path.expanduser("~"), "Library", "LaunchAgents")

    #: 用户选择「立即重启」时发出；由 main.py 负责真正拉起新进程
    restart_requested = Signal()
    #: 语言选择变化（持久化到 config.dat，QSettings 之外的第二份保险）
    language_saved = Signal(str)
    #: 请求语言热切换（main.py 调度所有窗口刷新；无需重启）
    retranslate_requested = Signal(str)

    def __init__(self, engine, app_path: str = "", parent=None):
        super().__init__(parent)
        self._engine = engine
        self._ball = None
        self._points_window = None
        self._wipe_handler = None
        self._profile_handler = None
        self._tray_icon: QSystemTrayIcon | None = None
        self._settings = QSettings("NamePicker", "Config")
        self._name_items: dict[str, QListWidgetItem] = {}  # name → item mapping
        self._app_path = app_path  # path to main.py for auto-start

        self._init_ui()
        self._init_tray()
        self._restore_settings()

        # Periodic refresh for per-name cooldown display
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._refresh_cooldown_display)
        self._refresh_timer.start(self.REFRESH_INTERVAL_MS)

    def set_ball(self, ball) -> None:
        self._ball = ball
        genie.register_ball(ball)

    def set_points_window(self, window) -> None:
        self._points_window = window

    def set_wipe_handler(self, handler) -> None:
        """Called after the user confirms 彻底重置 (main.py owns the stores)."""
        self._wipe_handler = handler

    def set_profile_handler(self, handler) -> None:
        """打开「预设」管理窗口的回调（main.py 持有 ProfileDialog）。"""
        self._profile_handler = handler

    # --- UI Construction ---

    def _init_ui(self) -> None:
        self.setWindowTitle(f"{app_name()} — " + tr("管理面板", "Management", "管理パネル"))
        self.setMinimumSize(700, 500)

        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(8)
        main_layout.setContentsMargins(12, 12, 12, 12)

        # --- Source section ---
        self._source_group = QGroupBox(tr("名单来源", "Name source", "名簿の出所"))
        source_layout = QVBoxLayout(self._source_group)
        source_layout.setSpacing(6)

        # Row 1: File browse
        file_row = QHBoxLayout()
        self._file_path_edit = QLineEdit()
        self._file_path_edit.setReadOnly(True)
        self._file_path_edit.setPlaceholderText(tr("导入名单 (.txt/.csv/.xlsx/.xls)...", "Import a name list (.txt/.csv/.xlsx/.xls)...", "名簿をインポート (.txt/.csv/.xlsx/.xls)..."))

        self._browse_btn = PressScaleButton(tr("浏览...", "Browse...", "参照..."))
        self._browse_btn.clicked.connect(self._browse_file)

        # 存引用，否则 retranslate 够不到（语言切换残留）
        self._file_label = QLabel(tr("文件:", "File:", "ファイル:"))
        file_row.addWidget(self._file_label)
        file_row.addWidget(self._file_path_edit, 1)
        file_row.addWidget(self._browse_btn)
        source_layout.addLayout(file_row)

        # Row 2: Number range
        range_row = QHBoxLayout()
        self._range_label_from = QLabel(tr("人数范围: 从", "Range: from", "人数の範囲: "))
        range_row.addWidget(self._range_label_from)
        self._range_start = QSpinBox()
        self._range_start.setRange(1, 9999)
        self._range_start.setValue(1)
        self._range_start.setFixedWidth(80)
        range_row.addWidget(self._range_start)

        self._range_label_to = QLabel(tr("到", "to", "～"))
        range_row.addWidget(self._range_label_to)
        self._range_end = QSpinBox()
        self._range_end.setRange(1, 9999)
        self._range_end.setValue(99)
        self._range_end.setFixedWidth(80)
        range_row.addWidget(self._range_end)

        self._gen_range_btn = PressScaleButton(tr("确认", "Apply", "適用"))
        self._gen_range_btn.setToolTip(tr("按数字范围生成名单（覆盖当前名单）", "Generate a numeric name list (replaces the current list)", "数値範囲で名簿を生成（現在の名簿を上書き）"))
        self._gen_range_btn.clicked.connect(self._on_generate_range)
        range_row.addWidget(self._gen_range_btn)

        self._reset_btn = PressScaleButton(tr("重置为学号", "Reset to IDs", "学籍番号にリセット"))
        self._reset_btn.setToolTip(tr("重置为默认 1-99 数字学号名单", "Reset to the default 1-99 numeric list", "既定の 1～99 の学籍番号名簿にリセット"))
        self._reset_btn.clicked.connect(self._on_reset_to_numbers)
        range_row.addWidget(self._reset_btn)
        range_row.addStretch()
        source_layout.addLayout(range_row)

        # Row 3: 已记住的名单 —— 导入过的名单都留着，一键切换不用重新导入
        saved_row = QHBoxLayout()
        self._saved_label = QLabel(tr("已存名单:", "Saved lists:", "保存済み名簿:"))
        saved_row.addWidget(self._saved_label)
        self._saved_combo = QComboBox()
        self._saved_combo.setMinimumWidth(180)
        self._saved_combo.currentIndexChanged.connect(self._on_saved_source_changed)
        saved_row.addWidget(self._saved_combo, 1)
        self._saved_combo.setToolTip(
            tr("导入过的名单都会按名称持久保存（names.ini），原文件移动后也能一键切回。",
               "Imported lists are kept by name in names.ini; they still work even if "
               "the original file is moved.",
               "インポート済みの名簿は names.ini に名前付きで保存され、元ファイルが移動しても切り替えられます。"))
        source_layout.addLayout(saved_row)

        main_layout.addWidget(self._source_group)

        # --- Status ---
        status_layout = QHBoxLayout()
        self._status_label = QLabel(tr("未加载名单", "No list loaded", "名簿が読み込まれていません"))
        self._status_label.setStyleSheet(f"color: {theme.c('muted')};")
        self._cooldown_hint = QLabel("")
        self._cooldown_hint.setStyleSheet(
            f"color: {theme.c('faint')}; font-size: 11px;")
        status_layout.addWidget(self._status_label)
        status_layout.addStretch()
        status_layout.addWidget(self._cooldown_hint)
        main_layout.addLayout(status_layout)

        # --- Splitter: name list | history ---
        splitter = QSplitter(Qt.Horizontal)

        # Name list (with per-name cooldown shown)
        self._name_group = QGroupBox(tr("名单列表（灰色=冷却中）", "Names (grey = cooling down)", "名簿一覧（灰色 = クールダウン中）"))
        name_layout = QVBoxLayout(self._name_group)
        self._name_list_widget = QListWidget()
        self._name_list_widget.setFont(theme.font(11))
        self._name_list_widget.setAlternatingRowColors(True)
        name_layout.addWidget(self._name_list_widget)
        splitter.addWidget(self._name_group)

        # History
        self._hist_group = QGroupBox(tr("抽取历史", "Draw history", "抽選履歴"))
        hist_layout = QVBoxLayout(self._hist_group)
        self._history_table = QTableView()
        # Model/View：数据留在 engine._history（零拷贝），视图只渲染可见行；
        # 几千条也和几十条一样快，且不裁上限。
        self._history_model = HistoryModel(self._engine._history)
        self._history_model.set_headers([tr("时间", "Time", "日時"), tr("名字", "Name", "名前")])
        self._history_table.setModel(self._history_model)
        # 关键：ResizeToContents 默认会**遍历所有行**量列宽（把 Model/View 的
        # 虚拟化废掉，几千条时又变 O(N)）。限制只量前 20 行，宽度足够稳定。
        self._history_table.horizontalHeader().setResizeContentsPrecision(20)
        self._history_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeToContents
        )
        self._history_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.Stretch
        )
        self._history_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._history_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._history_table.setAlternatingRowColors(True)
        self._history_table.verticalHeader().setVisible(False)
        hist_layout.addWidget(self._history_table)
        splitter.addWidget(self._hist_group)

        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        main_layout.addWidget(splitter, 1)

        # --- Bottom controls ---
        bottom_layout = QHBoxLayout()
        bottom_layout.setSpacing(12)

        self._cooldown_label = QLabel(tr("每人冷却:", "Cooldown:", "クールダウン:"))
        bottom_layout.addWidget(self._cooldown_label)
        self._cooldown_spin = QSpinBox()
        self._cooldown_spin.setRange(1, 60)
        self._cooldown_spin.setValue(10)
        self._cooldown_spin.setSuffix(tr(" 分钟", " min", " 分"))
        self._cooldown_spin.setFixedWidth(100)
        self._cooldown_spin.valueChanged.connect(self._on_cooldown_changed)
        bottom_layout.addWidget(self._cooldown_spin)

        bottom_layout.addSpacing(16)

        # Auto-start checkbox
        self._autostart_checkbox = QCheckBox(tr("开机自启动", "Start at login", "ログイン時に自動起動"))
        self._autostart_checkbox.setToolTip(tr("勾选后程序将在 Windows 启动时自动运行", "Launch the app automatically when Windows starts", "チェックすると Windows 起動時に自動実行されます"))
        self._autostart_checkbox.toggled.connect(self._on_autostart_toggled)
        bottom_layout.addWidget(self._autostart_checkbox)

        bottom_layout.addStretch()

        self._points_btn = PressScaleButton(tr("积分管理", "Points", "ポイント管理"))
        self._points_btn.setToolTip(tr("打开小组积分面板（也可右键悬浮球 → 积分管理）", "Open the points panel (or right-click the ball → Points)", "グループポイント画面を開く（フローティングボールを右クリック → ポイント管理 でも可）"))
        self._points_btn.clicked.connect(self._on_open_points)
        bottom_layout.addWidget(self._points_btn)

        self._ball_toggle_btn = PressScaleButton(tr("隐藏悬浮球", "Hide ball", "フローティングボールを隠す"))
        self._ball_toggle_btn.setCheckable(True)
        self._ball_toggle_btn.setChecked(True)
        self._ball_toggle_btn.toggled.connect(self._on_toggle_ball)
        bottom_layout.addWidget(self._ball_toggle_btn)

        # 界面语言切换（立即热切换，由 main.py 调度；选中项在 retranslate 里也会同步）
        self._lang_combo = QComboBox()
        for code, label in i18n.SUPPORTED.items():
            self._lang_combo.addItem(label, code)
        index = self._lang_combo.findData(i18n.language())
        if index >= 0:
            self._lang_combo.setCurrentIndex(index)
        self._lang_combo.setToolTip(tr("切换界面语言（立即生效）",
                                      "Switch UI language (takes effect immediately)", "表示言語を切り替える（即座に反映）"))
        self._lang_combo.currentIndexChanged.connect(self._on_language_changed)
        bottom_layout.addWidget(self._lang_combo)

        self._about_btn = PressScaleButton(tr("关于", "About", "バージョン情報"))
        self._about_btn.setToolTip(tr("版本、版权与许可证（Apache-2.0）",
                                "Version, copyright and license (Apache-2.0)", "バージョン・著作権・ライセンス (Apache-2.0)"))
        self._about_btn.clicked.connect(self._on_about)
        bottom_layout.addWidget(self._about_btn)

        self._export_btn = PressScaleButton(tr("导出", "Export", "エクスポート"))
        self._export_btn.setToolTip(tr("把当前组名与分数存成 JSON 文件（可手工查看）",
                                 "Save current group names and scores as a JSON file", "現在のグループ名とスコアを JSON ファイルに保存（手動で確認可能）"))
        self._export_btn.clicked.connect(self._on_export)
        bottom_layout.addWidget(self._export_btn)

        self._import_btn = PressScaleButton(tr("导入", "Import", "インポート"))
        self._import_btn.setToolTip(tr("从 JSON 快照恢复组名与分数（需要你确认信任）",
                                 "Restore group names and scores from a JSON snapshot "
                                 "(you must confirm you trust it)", "JSON スナップショットからグループ名とスコアを復元（信頼の確認が必要）"))
        self._import_btn.clicked.connect(self._on_import)
        bottom_layout.addWidget(self._import_btn)

        # 预设（分组制）：课前点一下换一套「谁在哪一组」的规则。
        # 入口同时放在这里、悬浮球右键和托盘菜单 —— 三条路都能到，
        # 因为老师的习惯各不相同，而且 macOS 上没有 Dock 图标。
        self._profile_btn = PressScaleButton(tr("预设", "Profiles", "プリセット"))
        self._profile_btn.setToolTip(
            tr("管理课堂预设：把学生分到各组，课前切换",
               "Manage classroom profiles: assign students to groups and switch "
               "before a lesson", "授業プリセットを管理：学生をグループに割り当て、授業前に切り替え"))
        self._profile_btn.clicked.connect(self._on_profiles)
        bottom_layout.addWidget(self._profile_btn)

        self._clear_btn = PressScaleButton(tr("清空历史", "Clear history", "履歴を消去"))
        self._clear_btn.clicked.connect(self._on_clear_history)
        bottom_layout.addWidget(self._clear_btn)

        main_layout.addLayout(bottom_layout)

    # --- 语言热切换（惰性求值 + 脏标记）-----------------------------
    def retranslate(self) -> None:
        """重新求值所有静态文案。语言切换时由 main.py 调度。

        只刷静态标签 / 按钮 / 提示；动态状态（冷却倒计时、名单条数、状态栏）
        由各自的定时器 / 数据刷新路径负责，这里不碰，避免覆盖实时信息。
        """
        self.setWindowTitle(f"{app_name()} — " + tr("管理面板", "Management", "管理パネル"))
        self._source_group.setTitle(tr("名单来源", "Name source", "名簿の出所"))
        self._file_label.setText(tr("文件:", "File:", "ファイル:"))
        self._file_path_edit.setPlaceholderText(
            tr("导入名单 (.txt/.csv/.xlsx/.xls)...", "Import a name list (.txt/.csv/.xlsx/.xls)...",
               "名簿をインポート (.txt/.csv/.xlsx/.xls)..."))
        self._browse_btn.setText(tr("浏览...", "Browse...", "参照..."))
        self._range_label_from.setText(tr("人数范围: 从", "Range: from", "人数の範囲: "))
        self._range_label_to.setText(tr("到", "to", "～"))
        self._gen_range_btn.setText(tr("确认", "Apply", "適用"))
        self._gen_range_btn.setToolTip(
            tr("按数字范围生成名单（覆盖当前名单）", "Generate a numeric name list (replaces the current list)", "数値範囲で名簿を生成（現在の名簿を上書き）"))
        self._reset_btn.setText(tr("重置为学号", "Reset to IDs", "学籍番号にリセット"))
        self._reset_btn.setToolTip(
            tr("重置为默认 1-99 数字学号名单", "Reset to the default 1-99 numeric list", "既定の 1～99 の学籍番号名簿にリセット"))
        self._saved_label.setText(tr("已存名单:", "Saved lists:", "保存済み名簿:"))
        self._saved_combo.setToolTip(
            tr("导入过的名单都会按名称持久保存（names.ini），原文件移动后也能一键切回。",
               "Imported lists are kept by name in names.ini; they still work even if "
               "the original file is moved.",
               "インポート済みの名簿は names.ini に名前付きで保存され、元ファイルが移動しても切り替えられます。"))
        self._name_group.setTitle(tr("名单列表（灰色=冷却中）", "Names (grey = cooling down)", "名簿一覧（灰色 = クールダウン中）"))
        self._hist_group.setTitle(tr("抽取历史", "Draw history", "抽選履歴"))
        self._history_model.set_headers(
            [tr("时间", "Time", "日時"), tr("名字", "Name", "名前")])
        self._cooldown_label.setText(tr("每人冷却:", "Cooldown:", "クールダウン:"))
        self._cooldown_spin.setSuffix(tr(" 分钟", " min", " 分"))
        self._autostart_checkbox.setText(tr("开机自启动", "Start at login", "ログイン時に自動起動"))
        self._autostart_checkbox.setToolTip(
            tr("勾选后程序将在 Windows 启动时自动运行", "Launch the app automatically when Windows starts", "チェックすると Windows 起動時に自動実行されます"))
        self._points_btn.setText(tr("积分管理", "Points", "ポイント管理"))
        self._points_btn.setToolTip(
            tr("打开小组积分面板（也可右键悬浮球 → 积分管理）", "Open the points panel (or right-click the ball → Points)", "グループポイント画面を開く（フローティングボールを右クリック → ポイント管理 でも可）"))
        # 下拉框选中项必须跟着当前语言走：预设切语言走的是 main.py 的
        # i18n.set_language() → apply_language_live() → retranslate()，
        # 不经过用户手点这个框，所以它停留在启动时的旧值（界面全日语、
        # 框却显示"中文"）。setCurrentIndex 会触发 currentIndexChanged →
        # _on_language_changed → 再 emit retranslate_requested → 死循环，
        # 所以这里必须暂时屏蔽信号。文案用语言自身名字（autonym），不翻译。
        want = i18n.language()
        idx = self._lang_combo.findData(want)
        if idx >= 0 and self._lang_combo.currentIndex() != idx:
            blocked = self._lang_combo.blockSignals(True)
            self._lang_combo.setCurrentIndex(idx)
            self._lang_combo.blockSignals(blocked)
        self._lang_combo.setToolTip(tr("切换界面语言（立即生效）", "Switch UI language (takes effect immediately)", "表示言語を切り替える（即座に反映）"))
        # 悬浮球显隐按钮是二态，按当前勾选状态取对应文案
        if self._ball_toggle_btn.isChecked():
            self._ball_toggle_btn.setText(
                tr("隐藏悬浮球", "Hide ball", "フローティングボールを隠す"))
        else:
            self._ball_toggle_btn.setText(
                tr("显示悬浮球", "Show ball", "フローティングボールを表示"))
        # 状态栏文案按当前名单重设（避免残留旧语言；也纠正"有人但显示未加载"）
        count = len(self._engine.get_names())
        if count:
            self._status_label.setText(
                tr("已加载 {n} 个名字", "{n} names loaded",
                   "{n} 名を読み込みました", n=count))
        else:
            self._status_label.setText(
                tr("未加载名单", "No list loaded", "名簿が読み込まれていません"))
        self._about_btn.setText(tr("关于", "About", "バージョン情報"))
        self._about_btn.setToolTip(
            tr("版本、版权与许可证（Apache-2.0）", "Version, copyright and license (Apache-2.0)", "バージョン・著作権・ライセンス (Apache-2.0)"))
        self._export_btn.setText(tr("导出", "Export", "エクスポート"))
        self._export_btn.setToolTip(
            tr("把当前组名与分数存成 JSON 文件（可手工查看）", "Save current group names and scores as a JSON file", "現在のグループ名とスコアを JSON ファイルに保存（手動で確認可能）"))
        self._import_btn.setText(tr("导入", "Import", "インポート"))
        self._import_btn.setToolTip(
            tr("从 JSON 快照恢复组名与分数（需要你确认信任）", "Restore group names and scores from a JSON snapshot (you must confirm you trust it)", "JSON スナップショットからグループ名とスコアを復元（信頼の確認が必要）"))
        self._profile_btn.setText(tr("预设", "Profiles", "プリセット"))
        self._profile_btn.setToolTip(
            tr("管理课堂预设：把学生分到各组，课前切换", "Manage classroom profiles: assign students to groups and switch before a lesson", "授業プリセットを管理：学生をグループに割り当て、授業前に切り替え"))
        self._clear_btn.setText(tr("清空历史", "Clear history", "履歴を消去"))
        # 托盘菜单是 QAction 列表，重建（文案在构造时求值）
        if self._tray_icon is not None:
            self._build_tray_menu()

    def _init_tray(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        self._tray_icon = QSystemTrayIcon(self)
        # macOS 的菜单栏图标必须是模板图（只有 alpha 有效，系统会按浅/深色自动
        # 反色）。之前用 QStyle.SP_ComputerIcon —— 一张 512px 的彩色位图 —— 在
        # 菜单栏里既糊又可能压根不显示。theme.tray_icon() 在 macOS 上返回
        # setIsMask(True) 的「抽」字，Windows 上返回钢蓝圆底图标。
        self._tray_icon.setIcon(theme.tray_icon())
        self._tray_icon.setToolTip(app_name())

        self._build_tray_menu()
        self._tray_icon.show()

    def _build_tray_menu(self) -> None:
        """构建/重建托盘菜单（语言热切换时重调）。"""
        if self._tray_icon is None:
            return
        menu = QMenu()
        show_action = QAction(tr("显示主窗口", "Show window", "メインウィンドウを表示"), self)
        show_action.triggered.connect(self._show_from_tray)
        menu.addAction(show_action)

        points_action = QAction(tr("积分管理", "Points", "ポイント管理"), self)
        points_action.triggered.connect(self._on_open_points)
        menu.addAction(points_action)

        menu.addSeparator()
        draw_action = QAction(tr("抽取名字", "Draw a name", "名前を抽選"), self)
        draw_action.triggered.connect(self._tray_draw)
        menu.addAction(draw_action)
        menu.addSeparator()
        wipe_action = QAction(tr("彻底重置...", "Full reset...", "完全リセット..."), self)
        wipe_action.triggered.connect(self._on_wipe_all)
        menu.addAction(wipe_action)
        menu.addSeparator()
        export_action = QAction(tr("导出数据...", "Export data...", "データをエクスポート..."), self)
        export_action.triggered.connect(self._on_export)
        menu.addAction(export_action)
        import_action = QAction(tr("导入数据...", "Import data...", "データをインポート..."), self)
        import_action.triggered.connect(self._on_import)
        menu.addAction(import_action)
        profile_action = QAction(tr("预设（分组）...", "Profiles (groups)...", "プリセット（グループ）..."), self)
        profile_action.triggered.connect(self._on_profiles)
        menu.addAction(profile_action)
        menu.addSeparator()
        # Apache-2.0 要求随附许可证与 NOTICE，这里给出入口
        about_action = QAction(tr("关于", "About", "バージョン情報"), self)
        about_action.triggered.connect(self._on_about)
        menu.addAction(about_action)
        menu.addSeparator()
        quit_action = QAction(tr("退出", "Quit", "終了"), self)
        quit_action.triggered.connect(self._quit_app)
        menu.addAction(quit_action)

        self._tray_icon.setContextMenu(menu)
        # 只连一次：重建菜单时不能重复连 activated，否则点一次托盘触发多次
        if not getattr(self, "_tray_activated_connected", False):
            self._tray_icon.activated.connect(self._on_tray_activated)
            self._tray_activated_connected = True
        self._tray_icon.activated.connect(self._on_tray_activated)
    # --- Public slots ---

    def on_name_drawn(self, name: str) -> None:
        self._refresh_history()
        self._status_label.setText(tr("本次抽中: {n}", "Drawn: {n}", "今回の当選: {n}", n=name))
        self._status_label.setStyleSheet(f"color: {theme.c('success')}; font-weight: bold;")

    def on_names_drawn(self, names: list) -> None:
        """连抽结果 — show a short preview in the status line."""
        self._refresh_history()
        preview = tr("、", ", ", "、").join(names[:8])
        if len(names) > 8:
            preview += tr(" … 共 {n} 人", " ... {n} total", " … 計 {n} 名", n=len(names))
        self._status_label.setText(tr("本次抽中: {n}", "Drawn: {n}", "今回の当選: {n}", n=preview))
        self._status_label.setStyleSheet(f"color: {theme.c('success')}; font-weight: bold;")

    def on_partial_multi_draw(self, drawn: int, requested: int) -> None:
        """连抽时可用人数不足（其余都在冷却中）。"""
        self._status_label.setText(
            tr("⚠️ 只抽到 {d} 人（请求 {r} 人，其余仍在冷却中）",
               "⚠️ Only {d} drawn ({r} requested; the rest are cooling down)", "⚠️ {d} 名のみ抽選（{r} 名を要求、残りはクールダウン中）",
               d=drawn, r=requested)
        )
        self._status_label.setStyleSheet(f"color: {theme.c('warning')}; font-weight: bold;")

    def on_cooldowns_updated(self) -> None:
        self._refresh_cooldown_display()

    def on_names_loaded(self, count: int) -> None:
        self._status_label.setText(tr("已加载 {n} 个名字", "{n} names loaded", "{n} 名を読み込みました", n=count))
        self._status_label.setStyleSheet(f"color: {theme.c('success')}; font-weight: bold;")

        self._name_list_widget.clear()
        self._name_items.clear()
        for name in self._engine.get_names():
            item = QListWidgetItem(name)
            item.setFont(theme.font(11))
            self._name_list_widget.addItem(item)
            self._name_items[name] = item

        self._engine.set_cooldown(self._cooldown_spin.value())

        # Update popup's name pool for rolling animation
        if self._ball is not None:
            pass  # popup pool will be set from main.py

        self._update_range_enabled()
        self._refresh_cooldown_display()
        # 强制重绘：clear()+addItem() 在窗口隐藏/项很多时不保证立刻刷出，
        # 视觉上会停在旧名单（数据已换、显示没换）。viewport().update() 幂等且便宜。
        self._name_list_widget.viewport().update()

    def on_pool_refilled(self, count: int) -> None:
        self._status_label.setText(tr("🔄 全员已抽过一轮（共 {n} 人），开始新一轮",
                                      "🔄 Everyone drawn once ({n} names) — new round", "🔄 全員が一度抽選されました（計 {n} 名）、新しいラウンドを開始", n=count))
        self._status_label.setStyleSheet(f"color: {theme.c('accent')}; font-weight: bold;")

    def on_cooldown_blocked(self, remaining: int) -> None:
        """Show brief cooldown reminder (for per-name case this is less common)."""
        m = remaining // 60
        s = remaining % 60
        self._status_label.setText(tr("⏳ 冷却中: {m:02d}:{s:02d}", "⏳ Cooling: {m:02d}:{s:02d}", "⏳ クールダウン: {m:02d}:{s:02d}", m=m, s=s))
        self._status_label.setStyleSheet(f"color: {theme.c('warning')}; font-weight: bold;")

    def on_error(self, message: str) -> None:
        QMessageBox.warning(self, tr("提示", "Notice", "お知らせ"), message)

    def on_history_cleared(self) -> None:
        self._refresh_history()
        self._refresh_cooldown_display()

    # --- Private ---

    def _refresh_cooldown_display(self) -> None:
        """Update name list items: grey out cooldowned names with remaining time.

        性能：每 2 秒跑一次，名字多时（40+）原来的写法对每一项都无条件
        setText + setForeground，触发大量无谓重绘。这里用 UserRole 存
        「(是否冷却, 分, 秒)」状态，只在真正变化时才动 item。
        """
        from PySide6.QtCore import Qt as _Qt
        cooldowns = self._engine.get_per_name_cooldowns()

        cooling_count = 0
        for name, item in self._name_items.items():
            remaining = cooldowns.get(name, 0)
            if remaining > 0:
                m = remaining // 60
                s = remaining % 60
                state = (1, m, s)
                text = f"{name}  [{m}:{s:02d}]"
                color = theme.c("faint")
                cooling_count += 1
            else:
                state = (0,)
                text = name
                color = theme.c("text")

            if item.data(_Qt.UserRole) == state:
                continue                       # 状态未变，跳过重绘
            item.setData(_Qt.UserRole, state)
            item.setText(text)
            item.setForeground(QBrush(QColor(color)))

        if cooling_count > 0:
            self._cooldown_hint.setText(tr("{n} 人在冷却中", "{n} cooling down", "{n} 名がクールダウン中", n=cooling_count))
        else:
            self._cooldown_hint.setText(tr("全部就绪", "Ready", "すべて準備完了"))

    def refresh_saved_sources(self, select_id: str = "") -> None:
        """重建「已存名单」下拉。select_id 为空时沿用当前 active。"""
        from namepicker import name_sources as NS
        sources = NS.all_sources()
        cur = select_id or NS.active_source_id()
        self._saved_combo.blockSignals(True)
        self._saved_combo.clear()
        self._saved_combo.addItem(
            tr("（选择已存名单…）", "(pick a saved list…)", "（保存済み名簿を選択…）"), "")
        for src in sources:
            self._saved_combo.addItem(src.get("label", ""), src.get("id", ""))
        idx = self._saved_combo.findData(cur)
        self._saved_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._saved_combo.blockSignals(False)
        self._saved_combo.setEnabled(bool(sources))

    def _on_saved_source_changed(self, _index: int) -> None:
        """选已存名单 → 立即加载（切名单会清历史/冷却，次数走事件链不串）。"""
        from namepicker import name_sources as NS
        sid = self._saved_combo.currentData()
        if not sid:
            return
        src = NS.get_source(sid)
        if not src:
            return
        if NS.load_source(self._engine, src):
            NS.set_active_source(sid)
            kind = src.get("kind")
            if kind == "stored":
                self._file_path_edit.setText(
                    tr("{n}（内置名单）", "{n} (saved copy)", "{n}（保存済み名簿）",
                       n=src.get("label", "")))
            elif kind == "range":
                self._file_path_edit.clear()
                parts = str(src.get("value", "1-99")).split("-", 1)
                self._range_start.setValue(int(parts[0]))
                self._range_end.setValue(int(parts[1]))
            else:
                self._file_path_edit.setText(src.get("value", ""))
        else:
            QMessageBox.warning(
                self, tr("提示", "Notice", "お知らせ"),
                tr("这份名单文件已经不在原来的位置了，请重新导入。",
                   "This list is no longer at its original path. Please import it again.",
                   "この名簿は元の場所にありません。再度インポートしてください。"))

    def _browse_file(self) -> None:
        """一次导入名单（txt/csv/xlsx/xls）→ 写入 names.ini 持久快照。

        以后不需要保留原文件：名单内容已经在 names.ini 里，老师可以用
        「高二(3)班」这样的名字认出它是哪一份，移动/删除源文件也不会
        再静默回退到 1-99。
        """
        from core import roster_import
        from namepicker import name_sources as NS

        last_dir = self._settings.value("last_dir", "")
        filepath, _ = QFileDialog.getOpenFileName(
            self, tr("导入名单（一次导入即可）", "Import a name list", "名簿をインポート"),
            last_dir,
            tr("名单文件 (*.txt *.csv *.xlsx *.xls);;文本文件 (*.txt *.csv);;Excel 表格 (*.xlsx *.xls);;所有文件 (*)",
               "Name lists (*.txt *.csv *.xlsx *.xls);;Text (*.txt *.csv);;Excel (*.xlsx *.xls);;All files (*)",
               "名簿ファイル (*.txt *.csv *.xlsx *.xls);;テキスト (*.txt *.csv);;Excel (*.xlsx *.xls);;すべてのファイル (*)"))
        if not filepath:
            return
        try:
            names = roster_import.import_roster(filepath)
        except roster_import.RosterImportError as exc:
            QMessageBox.warning(self, tr("导入失败", "Import failed", "インポート失敗"), str(exc))
            return
        label, ok = QInputDialog.getText(
            self, tr("给这份名单起个名字", "Name this list", "名簿に名前を付ける"),
            tr("用什么名字标识这份名单？（以后在「已存名单」里显示）",
               "What should this list be called? (shown in Saved lists)",
               "この名簿を何と呼びますか？（「保存済み名簿」に表示されます）"),
            text=roster_import.default_label(filepath))
        if not ok:
            return
        label = label.strip() or roster_import.default_label(filepath)
        src = NS.remember_stored(label, names, source=filepath)
        NS.set_active_source(src["id"])
        self._engine.load_names(names)
        self._file_path_edit.setText(
            tr("{n}（{c} 人 · 已保存）", "{n} ({c} · saved)", "{n}（{c} 名・保存済み）",
               n=label, c=len(names)))
        self._settings.setValue("last_stored", src["id"])
        self._settings.setValue("last_file", filepath)
        self._settings.setValue("last_dir", os.path.dirname(filepath))
        self.refresh_saved_sources(src["id"])

    def _on_generate_range(self) -> None:
        """Generate a numeric name list from the range spinboxes."""
        start = self._range_start.value()
        end = self._range_end.value()
        if start > end:
            QMessageBox.warning(self, tr("提示", "Notice", "お知らせ"),
                                tr("起始数字不能大于结束数字。", "The start must not exceed the end.", "開始番号は終了番号より大きくできません。"))
            return
        self._engine.generate_number_list(start, end)
        from namepicker import name_sources as NS
        src = NS.remember_range(start, end)
        NS.set_active_source(src["id"])
        self.refresh_saved_sources(src["id"])
        # Clear file path display since we're using a generated list
        self._file_path_edit.clear()

    def _on_reset_to_numbers(self) -> None:
        """Reset to default 1-99 number list."""
        self._range_start.setValue(1)
        self._range_end.setValue(99)
        self._engine.generate_number_list(1, 99)
        self._file_path_edit.clear()

    def _update_range_enabled(self) -> None:
        """Enable range controls only when the current list is numeric (or empty).
        The reset button stays always enabled as an escape hatch."""
        numeric = self._engine.is_numeric_list()
        self._range_label_from.setEnabled(numeric)
        self._range_start.setEnabled(numeric)
        self._range_label_to.setEnabled(numeric)
        self._range_end.setEnabled(numeric)
        self._gen_range_btn.setEnabled(numeric)
        # _reset_btn stays always enabled

    def _on_cooldown_changed(self, value: int) -> None:
        self._engine.set_cooldown(value)
        self._settings.setValue("cooldown_minutes", value)

    def _on_open_points(self) -> None:
        if self._points_window is None:
            QMessageBox.information(self, tr("提示", "Notice", "お知らせ"),
                                    tr("积分面板尚未就绪。", "The points panel is not ready.", "ポイント画面がまだ準備できていません。"))
            return
        if not genie.spit_out(self._points_window):
            self._points_window.show_and_activate()

    def _on_toggle_ball(self, checked: bool) -> None:
        if self._ball is None:
            return
        if checked:
            self._ball.show()
            self._ball_toggle_btn.setText(tr("隐藏悬浮球", "Hide ball", "フローティングボールを隠す"))
        else:
            self._ball.hide()
            self._ball_toggle_btn.setText(tr("显示悬浮球", "Show ball", "フローティングボールを表示"))

    def _on_autostart_toggled(self, checked: bool) -> None:
        """Enable or disable auto-start with Windows."""
        if checked:
            success = self._set_autostart(True)
            if not success:
                self._autostart_checkbox.blockSignals(True)
                self._autostart_checkbox.setChecked(False)
                self._autostart_checkbox.blockSignals(False)
                QMessageBox.warning(self, tr("错误", "Error", "エラー"),
                                    tr("设置开机自启动失败，请检查权限。",
                                       "Failed to enable start at login. Check permissions.", "自動起動の設定に失敗しました。権限を確認してください。"))
        else:
            self._set_autostart(False)

    def _is_autostart_enabled(self) -> bool:
        """检查开机自启动是否已开启（Windows 注册表 / macOS LaunchAgent）。"""
        if winreg is None:
            return self._macos_autostart_enabled()
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, self.REG_RUN_KEY,
                0, winreg.KEY_READ
            )
            try:
                winreg.QueryValueEx(key, self.REG_VALUE_NAME)
                return True
            except FileNotFoundError:
                return False
            finally:
                winreg.CloseKey(key)
        except OSError:
            return False

    def _set_autostart(self, enabled: bool) -> bool:
        """写入或删除开机自启动项。Windows 用注册表，macOS 用 LaunchAgent。"""
        if winreg is None:
            return self._macos_set_autostart(enabled)
        try:
            if enabled:
                # Detect PyInstaller bundle vs source run
                if getattr(sys, 'frozen', False):
                    # Running as bundled EXE — use the EXE directly
                    command = f'"{sys.executable}" {SILENT_FLAG}'
                else:
                    # Running from source — use pythonw.exe to avoid console
                    pythonw = os.path.join(
                        os.path.dirname(sys.executable), 'pythonw.exe'
                    )
                    if not os.path.isfile(pythonw):
                        pythonw = sys.executable  # fallback
                    command = f'"{pythonw}" "{self._app_path}" {SILENT_FLAG}'

                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER, self.REG_RUN_KEY,
                    0, winreg.KEY_SET_VALUE
                )
                winreg.SetValueEx(
                    key, self.REG_VALUE_NAME,
                    0, winreg.REG_SZ, command
                )
                winreg.CloseKey(key)
            else:
                key = winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER, self.REG_RUN_KEY,
                    0, winreg.KEY_SET_VALUE
                )
                try:
                    winreg.DeleteValue(key, self.REG_VALUE_NAME)
                except FileNotFoundError:
                    pass  # already deleted
                winreg.CloseKey(key)
            return True
        except OSError:
            return False

    # --- 开机自启动：macOS 分支（Windows 分支见上面的 winreg 代码）---

    def _autostart_command(self) -> list:
        """自启动命令：打包后用可执行文件，源码运行用当前解释器 + main.py。

        带 ``--silent``：开机时只出悬浮球，不弹管理面板。
        老师开机是为了上课，不是要改配置；面板要用时点悬浮球右键再打开。
        """
        if getattr(sys, 'frozen', False):
            return [sys.executable, SILENT_FLAG]
        return [sys.executable, self._app_path, SILENT_FLAG]

    def _macos_agent_path(self) -> str:
        return os.path.join(self.MACOS_AGENT_DIR, self.AUTOSTART_LABEL + ".plist")

    def _macos_autostart_enabled(self) -> bool:
        if sys.platform != "darwin":
            return False
        return os.path.isfile(self._macos_agent_path())

    def _macos_set_autostart(self, enabled: bool) -> bool:
        """macOS 用 LaunchAgent（~/Library/LaunchAgents/*.plist）实现开机自启动。"""
        if sys.platform != "darwin":
            return False
        path = self._macos_agent_path()
        try:
            if enabled:
                import plistlib
                os.makedirs(self.MACOS_AGENT_DIR, exist_ok=True)
                payload = {
                    "Label": self.AUTOSTART_LABEL,
                    "ProgramArguments": self._autostart_command(),
                    "RunAtLoad": True,
                }
                with open(path, "wb") as f:
                    plistlib.dump(payload, f)
                self._launchctl("load", path)
            else:
                if os.path.isfile(path):
                    self._launchctl("unload", path)
                    os.remove(path)
            return True
        except OSError:
            return False

    @staticmethod
    def _launchctl(action: str, path: str) -> None:
        """让 plist 立即生效；失败也不影响结果（下次登录仍会加载）。"""
        try:
            import subprocess
            subprocess.run(
                ["launchctl", action, path],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
            )
        except Exception:
            pass

    def _on_language_changed(self, _index: int) -> None:
        """语言选择：写入 QSettings 与 config.dat，并请求热切换（立即生效）。"""
        code = self._lang_combo.currentData()
        self._settings.setValue("language", code)
        # config.dat 是已在 Windows 上实测可靠的存储；QSettings 万一被
        # 注册表重定向/权限问题影响，语言也不会丢
        self.language_saved.emit(code)
        # 热切换：main.py 收到信号后把语言应用到所有窗口，不再要求重启
        self.retranslate_requested.emit(code)

    def _on_clear_history(self) -> None:
        reply = QMessageBox.question(
            self, tr("确认", "Confirm", "適用"),
            tr("确定要清空抽取历史与冷却状态吗？",
               "Clear the draw history and cooldowns?", "抽選履歴とクールダウン状態を消去しますか？"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self._engine.clear_history()

    def _on_wipe_all(self) -> None:
        """托盘 / 悬浮球菜单 → 彻底重置（延后到菜单关闭后再弹）。"""
        dialogs.defer(self._open_wipe_dialog)

    def _open_wipe_dialog(self) -> None:
        """先弹「选择清空范围」，确认后再二次确认并执行。"""
        if self._wipe_handler is None:
            QMessageBox.information(
                self, tr("提示", "Notice", "お知らせ"),
                tr("重置功能尚未就绪。", "Reset is not ready.", "リセット機能がまだ準備できていません。"))
            return
        parts = wipe_dialog.ask(self)
        if parts is None:
            return
        self._wipe_handler(parts)

    def on_wipe_complete(self, detail: str = "", ok: bool = True) -> None:
        """Refresh everything the wipe just invalidated."""
        self._refresh_history()
        self._refresh_cooldown_display()
        self._status_label.setText(
            detail or (tr("已彻底重置，所有数据恢复出厂状态",
                          "Full reset completed; all data restored to factory state", "完全リセットが完了し、すべてのデータが初期状態に戻りました")
                       if ok else tr("重置未生效", "Reset did not apply", "リセットが反映されませんでした")))
        self._status_label.setStyleSheet(
            f"color: {theme.c('success') if ok else theme.c('danger')}; "
            "font-weight: bold;")
        self._status_label.setStyleSheet(f"color: {theme.c('accent')}; font-weight: bold;")

    def _refresh_history(self) -> None:
        # Model/View：只把「变化量」告诉视图（新增插顶部 / 清空重置），
        # 不做 O(N) 全量重建。所有既有调用点（抽取/连抽/清空）语义不变。
        self._history_model.refresh()

    def _show_from_tray(self) -> None:
        if not genie.spit_out(self):
            self.showNormal()
            self.activateWindow()

    def _tray_draw(self) -> None:
        self._engine.draw_name()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.DoubleClick:
            self._show_from_tray()

    def _config_store(self):
        """拿到 ConfigStore。

        MainWindow 本身不持有 store（由 main.py 创建后交给 PointsWindow），
        所以按「自己的 _store → 积分面板的 _store」顺序取，都没有就返回 None。
        """
        store = getattr(self, "_store", None)
        if store is not None:
            return store
        panel = getattr(self, "_points_window", None)
        return getattr(panel, "_store", None) if panel is not None else None

    def _on_export(self) -> None:
        """导出当前组名/分数为 JSON。"""
        from namepicker import export_import
        from PySide6.QtWidgets import QFileDialog

        store = self._config_store()
        if store is None:
            QMessageBox.warning(self, tr("导出失败", "Export failed", "エクスポート失敗"),
                                tr("暂时拿不到配置数据，请先打开积分面板再试。",
                                   "Configuration is not available yet; open the points "
                                   "panel first and try again.", "設定データを取得できません。先にポイント画面を開いてからお試しください。"))
            return
        directory = os.path.dirname(store.path) if store.path else os.getcwd()
        path, _ = QFileDialog.getSaveFileName(
            self, tr("导出数据", "Export data", "データのエクスポート"),
            export_import.default_name(directory),
            tr("JSON 文件 (*.json)", "JSON files (*.json)", "JSON ファイル (*.json)"))
        if not path:
            return
        try:
            draws = {}
            profiles = []
            active = 0
            if getattr(store, "_ledger", None) is not None:
                state = store._ledger.state()
                draws = state.get("draws", {})
                profiles = state.get("profiles", [])
                active = int(state.get("active_profile", 0) or 0)
            payload = export_import.export_payload(
                store, draws=draws, profiles=profiles, active_profile=active)
            export_import.save(payload, path)
        except Exception as exc:                     # noqa: BLE001
            QMessageBox.warning(self, tr("导出失败", "Export failed", "エクスポート失敗"), str(exc))
            return
        try:
            store.log_operation(
                f"导出数据：已导出 {payload['group_count']} 个小组到 {os.path.basename(path)}",
                f"export data: {payload['group_count']} groups to {os.path.basename(path)}")
        except Exception:                            # noqa: BLE001
            pass

        QMessageBox.information(
            self, tr("已导出", "Exported", "エクスポートしました"),
            tr("已保存到：\n{p}", "Saved to:\n{p}", "保存先: \n{p}", p=path))

    def _on_profiles(self) -> None:
        """打开预设（分组制）管理窗口。真正的窗口由 main.py 持有。"""
        handler = self._profile_handler
        if handler is None:
            QMessageBox.warning(
                self, tr("预设不可用", "Profiles unavailable", "プリセットを利用できません"),
                tr("安全模块或数据不可用，暂时无法管理预设。",
                   "The security module or the data is unavailable, so profiles "
                   "cannot be managed right now.", "セキュリティモジュールまたはデータが利用できず、プリセットを管理できません。"))
            return
        handler()

    def _on_import(self) -> None:
        """导入前必须由用户明确确认“我信任这份数据”。"""
        from namepicker import export_import
        from PySide6.QtWidgets import QFileDialog

        path, _ = QFileDialog.getOpenFileName(
            self, tr("导入数据", "Import data", "データのインポート"), "",
            tr("JSON 文件 (*.json)", "JSON files (*.json)", "JSON ファイル (*.json)"))
        if not path:
            return
        try:
            data = export_import.load(path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, tr("无法导入", "Cannot import", "インポートできません"), str(exc))
            return

        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(tr("确认导入", "Confirm import", "インポートの確認"))
        box.setText(tr("即将用这份数据替换当前的组名与分数。",
                       "This will replace the current group names and scores.", "このデータで現在のグループ名とスコアを置き換えます。"))
        box.setInformativeText(tr(
            "来源文件：{p}\n导出时间：{t}\n\n"
            "只有在你确认这个文件来自可信来源时才继续。",
            "File: {p}\nExported: {t}\n\n"
            "Continue only if you trust where this file came from.",
            "ファイル: {p}\nエクスポート日時: {t}\n\n信頼できる出所であることを確認した場合のみ続行してください。",
            p=os.path.basename(path), t=data["exported_at"] or tr("未知", "unknown", "不明")))
        ok_btn = box.addButton(tr("我信任这份数据", "I trust this data", "このデータを信頼する"),
                               QMessageBox.AcceptRole)
        box.addButton(tr("取消", "Cancel", "キャンセル"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is not ok_btn:
            return

        store = self._config_store()
        if store is None:
            QMessageBox.warning(self, tr("导入失败", "Import failed", "インポート失敗"),
                                tr("暂时拿不到配置数据，请先打开积分面板再试。",
                                   "Configuration is not available yet; open the points "
                                   "panel first and try again.", "設定データを取得できません。先にポイント画面を開いてからお試しください。"))
            return
        try:
            if getattr(store, "_ledger", None) is not None:
                store._ledger.import_snapshot(data)
            # V4：快照带 profiles 时，预设（含组名、分数、次数）已经随导入
            # 写进链了；再按顶层的老字段套一遍，只会覆盖刚导入的当前预设。
            # 只有 3.x 那种没有 profiles 的快照才需要走这几步。
            if not data.get("profiles"):
                store.set_group_count(data["count"])
                for i, name in enumerate(data["names"], 1):
                    if name:
                        store.set_group_name(i, name)
                for i, score in enumerate(data["scores"], 1):
                    store.set_score(i, score)
            store.save()
        except Exception as exc:                     # noqa: BLE001
            QMessageBox.warning(self, tr("导入失败", "Import failed", "インポート失敗"), str(exc))
            return
        # 记进操作日志：导入会改变分数，必须留痕（与「彻底重置」同等对待）
        try:
            store.log_operation(
                f"导入数据：已导入 {data['count']} 个小组"
                f"（来源 {os.path.basename(path)}，导出时间 {data['exported_at'] or '未知'}）",
                f"import data: {data['count']} groups from {os.path.basename(path)}"
                f" (exported {data['exported_at'] or 'unknown'})")
        except Exception:                            # noqa: BLE001
            pass

        QMessageBox.information(
            self, tr("已导入", "Imported", "インポートしました"),
            tr("已导入 {n} 个小组的数据。", "Imported {n} groups.", "{n} グループのデータをインポートしました。", n=data["count"]))

    def _on_about(self) -> None:
        """托盘 / 悬浮球菜单 → 关于（许可证、NOTICE 与第三方声明入口）。

        延后一拍再打开：此刻 QMenu 的嵌套事件循环还没退出，直接开窗口在
        Windows 上容易出现不激活、被菜单压住。
        """
        dialogs.defer(lambda: about_dialog.show_about(None))

    def _quit_app(self) -> None:
        QApplication.quit()

    def closeEvent(self, event) -> None:
        if self._tray_icon and self._tray_icon.isVisible():
            if not genie.suck_in(self):
                self.hide()
            self._tray_icon.showMessage(
                app_name(),
                tr("程序已最小化到系统托盘，点击托盘图标可重新打开。",
                   "Minimized to the tray. Click the tray icon to reopen.", "プログラムはシステムトレイに最小化されました。トレイアイコンをクリックして再表示できます。"),
                QSystemTrayIcon.Information,
                2000,
            )
            event.ignore()
        else:
            event.accept()

    def _restore_settings(self) -> None:
        geom = self._settings.value("window_geometry")
        if geom is not None:
            self.restoreGeometry(geom)

        cooldown = self._settings.value("cooldown_minutes", 10, type=int)
        self._cooldown_spin.setValue(cooldown)
        self._engine.set_cooldown(cooldown)

        from namepicker import name_sources as NS
        sid = NS.active_source_id() or str(self._settings.value("last_stored", "") or "")
        src = NS.get_source(sid) if sid else None
        if src and NS.load_source(self._engine, src):
            self._file_path_edit.setText(
                tr("{n}（内置名单）", "{n} (saved copy)", "{n}（保存済み名簿）",
                   n=src.get("label", "")))
        else:
            last_file = self._settings.value("last_file", "")
            if last_file and os.path.isfile(last_file):
                self._file_path_edit.setText(last_file)
                self._engine.load_names_from_file(last_file)

        # 已存名单下拉（记忆列表）
        self.refresh_saved_sources()

        # Restore auto-start checkbox
        self._autostart_checkbox.setChecked(self._is_autostart_enabled())

    def save_settings(self) -> None:
        self._settings.setValue("window_geometry", self.saveGeometry())
        self._settings.setValue("cooldown_minutes", self._cooldown_spin.value())
