"""ProfileDialog —— 课堂预设（分组制）的管理窗口。

预设就是「一套分组规则」：哪个学生在哪一组。课前在悬浮球右键里点一下
就切换，不用重启、不用改任何文件。

几个刻意的取舍
    * **保存才写链**：界面上点来点去只是改内存，点「保存」时一次性提交
      真正变化的那些下标。误点几十下也不会把事件链撑大。
    * **均分是初值**：40 人 4 组默认每组 10 人，老师只需要把个别学生挪一下。
    * **只在名单变了之后才可能提示**：组员按名单下标存，名单变短时多出来的
      下标由 C++ 回放丢弃，这里如实标出「未分配」，而不是假装还记着。
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
    QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton, QScrollArea,
    QSpinBox, QVBoxLayout, QWidget,
)

from namepicker import dialogs, theme
from namepicker.i18n import tr
from namepicker.profiles import ProfileError

#: 组数上限（与 C++ 侧的 MAX_GROUPS 一致）
MAX_GROUPS = 24

#: 「未分组」按钮宽度：四个汉字在 13px 字号下约 52px，留够内边距，
#: 否则文字会被裁成「未分」—— 用户就找不到取消分组的入口了。
CLEAR_BUTTON_WIDTH = 76


class ProfileDialog(QDialog):
    """新建 / 改名 / 设置组数 / 指派组员 / 删除预设。"""

    saved = Signal()      # 保存成功后发出，让主程序重新映射组员

    def __init__(self, store, name_supplier=None, parent=None):
        super().__init__(parent)
        # macOS 的 _DialogRaiser 会把所有 QDialog 抬到 level 26 + 全 Space 浮层，
        # 大窗口（预设）这样会永远盖住 PPT / 其它应用，看起来像「阻塞所有窗口」。
        # 只有它弹出来的小确认框（QMessageBox/QInputDialog）才需要抬升。
        self.setProperty("cmd_skip_raise", True)
        self._store = store
        self._names_supplier = name_supplier or (lambda: [])
        self._current_id = 0
        self._pending: dict[int, int] = {}      # 下标 -> 组号（未保存的改动）
        self._group_buttons: list[QPushButton] = []
        self._loading = False                   # 载入预设时屏蔽联动刷新

        self.setWindowTitle(tr("预设（分组）", "Profiles (groups)", "プリセット（グループ）"))
        # 组数最多 24，一行要塞下名字 + 状态 + 组号按钮 + 未分组，
        # 太窄会把「未分组」压成「未分」，所以默认就给足宽度。
        self.setMinimumSize(760, 560)
        self.resize(860, 720)
        self._build_ui()
        self._load_current()

    # --- 构建 ---

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(8)

        top = QHBoxLayout()
        self._lbl_profile = QLabel(tr("预设：", "Profile:", "プリセット:"))
        top.addWidget(self._lbl_profile)
        self._combo = QComboBox()
        self._combo.setMinimumWidth(200)
        self._combo.currentIndexChanged.connect(self._on_combo_changed)
        top.addWidget(self._combo, 1)

        self._new_btn = QPushButton(tr("新建", "New", "新規作成"))
        self._new_btn.clicked.connect(self._on_new)
        top.addWidget(self._new_btn)

        self._del_btn = QPushButton(tr("删除", "Delete", "削除"))
        self._del_btn.clicked.connect(self._on_delete)
        top.addWidget(self._del_btn)
        layout.addLayout(top)

        self._name_label = QLabel("")
        self._name_label.setWordWrap(True)
        self._name_label.setStyleSheet(f"color: {theme.c('faint')}; font-size: 12px;")
        layout.addWidget(self._name_label)

        rule = QHBoxLayout()
        self._lbl_groups = QLabel(tr("组数：", "Groups:", "グループ数:"))
        rule.addWidget(self._lbl_groups)
        self._group_spin = QSpinBox()
        # 0 = 这个预设不启用小组制：抽取时完全按个人加权，所有分组按钮禁用
        self._group_spin.setRange(0, MAX_GROUPS)
        self._group_spin.setValue(0)
        self._group_spin.setSpecialValueText(tr("0（不分组）", "0 (no groups)", "0（グループ分けなし）"))
        self._group_spin.setToolTip(
            tr("0 = 不启用小组制：抽取只看个人次数，分组相关的按钮全部不可用。",
               "0 = grouping off: draws use per-student weights only and all "
               "grouping controls are disabled.", "0 = グループ制無効: 抽選は個人の回数のみで、グループ関連のボタンはすべて無効です。"))
        self._group_spin.valueChanged.connect(self._on_group_count_changed)
        rule.addWidget(self._group_spin)

        # 「均分」不再是一键静默铺平：它只是把初值填进界面，
        # 真正落盘仍然要点下面的「保存」，而且会先弹一次确认。
        self._split_btn = QPushButton(tr("修改分组人数", "Change grouping", "グループ人数を変更"))
        self._split_btn.setToolTip(
            tr("按当前人数平均分配到各组（只填入界面，点「保存」才真正生效）",
               "Spread the current names evenly across the groups (fills the form "
               "only — nothing is saved until you click Save)", "現在の人数を各グループに均等割り当て（画面に入力するだけ、「保存」で反映）"))
        self._split_btn.clicked.connect(self._on_split)
        rule.addWidget(self._split_btn)

        # OCR 智能分组：从手写照片识别并一一对应到名单（独立 ocr/ 包）
        self._ocr_btn = QPushButton(tr("OCR 识别分组", "OCR grouping", "OCR グループ分け"))
        self._ocr_btn.setToolTip(
            tr("可一次选多张手写分组照片，按页序自动合并成同一套分组；与名单对应后弹窗公示，采用后仍需点「保存」。",
               "Select one or more photos of a handwritten list; pages are merged "
               "in order, matched to the roster, then shown for review. Press Save afterwards.",
               "手書きのグループ表の写真を複数枚まとめて選択できます。ページ順に結合して名簿と対応付け、確認画面を表示します。採用後は「保存」が必要です。"))
        self._ocr_btn.clicked.connect(self._on_ocr)
        rule.addWidget(self._ocr_btn)
        rule.addSpacing(12)
        # 人数汇总单独一行放，避免和按钮挤在一起把文字压扁
        self._lbl_sizes = QLabel(tr("人数：", "Sizes:", "人数:"))
        rule.addWidget(self._lbl_sizes)
        self._sizes_label = QLabel("")
        rule.addWidget(self._sizes_label)
        rule.addStretch(1)

        # 每个预设独立语言：选「日本語」时抽取弹窗显示三行名。
        # 存 Python 侧旁路（profile_lang），不动 C++ 事件链；切预设即时生效。
        self._lbl_lang = QLabel(tr("语言：", "Language:", "言語:"))
        rule.addWidget(self._lbl_lang)
        self._lang_combo = QComboBox()
        self._lang_combo.addItem(tr("跟随全局", "Follow app", "アプリに従う"), "")
        self._lang_combo.addItem("中文", "zh")
        self._lang_combo.addItem("English", "en")
        self._lang_combo.addItem("日本語", "ja")
        self._lang_combo.setToolTip(
            tr("设为「日本語」后，这个预设抽人时显示三行名（罗马音/假名/中文）。",
               "Set to Japanese to show 3-line names (romaji / kana / Chinese) "
               "when drawing in this profile.",
               "「日本語」にすると、このプリセットの抽選で三行名（ローマ字/かな/中国語）を表示します。"))
        rule.addWidget(self._lang_combo)

        # 每个预设可绑定一份名单（日语课用另一份名单）——切预设自动换名单
        from namepicker import name_sources as NS
        self._names_combo = QComboBox()
        self._names_combo.setMinimumWidth(120)
        self._names_combo.setToolTip(
            tr("这个预设用哪份名单；选「不绑定」则用切换前的名单。",
               "Which list this profile uses; 'None' keeps the current list.",
               "このプリセットが使う名簿。「バインドなし」なら現在の名簿を維持します。"))
        self._refresh_names_combo()
        self._names_combo.currentIndexChanged.connect(self._on_names_combo_changed)
        rule.addWidget(self._names_combo)
        layout.addLayout(rule)

        # Q2：学号模式 —— 不绑定外部名单，直接用 1..N 的学号名单，勾选后选人数
        idmode_row = QHBoxLayout()
        self._idmode_check = QCheckBox(
            tr("使用学号模式", "Use ID mode", "学籍番号モードを使う"))
        self._idmode_check.setToolTip(
            tr("勾选后这个预设改用 1 到「人数」的学号名单，不需要绑定外部名单文件。",
               "When checked this profile uses a numeric list 1..count instead of "
               "binding an external list file.",
               "チェックすると、外部名簿をバインドせず 1〜「人数」の学籍番号名簿を使います。"))
        self._idmode_check.toggled.connect(self._on_idmode_toggled)
        idmode_row.addWidget(self._idmode_check)
        self._idmode_lbl = QLabel(tr("人数：", "Count:", "人数:"))
        idmode_row.addWidget(self._idmode_lbl)
        self._idmode_spin = QSpinBox()
        self._idmode_spin.setRange(1, 999)
        self._idmode_spin.setValue(30)
        self._idmode_spin.setEnabled(False)
        self._idmode_spin.setToolTip(
            tr("学号模式的人数（生成 1 到该人数的名单）。",
               "How many student IDs (the list becomes 1..count).",
               "学籍番号モードの人数（1〜この人数の名簿を生成します）。"))
        self._idmode_spin.valueChanged.connect(self._on_idmode_count_changed)
        idmode_row.addWidget(self._idmode_spin)
        idmode_row.addStretch(1)
        layout.addLayout(idmode_row)

        # 操作说明：讲清楚每个按钮做什么、0 组意味着什么
        self._hint = QLabel("")
        self._hint.setWordWrap(True)
        self._hint.setStyleSheet(f"color: {theme.c('faint')}; font-size: 12px;")
        layout.addWidget(self._hint)
        self._update_hint()

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._rows_host = QWidget()
        self._rows_layout = QVBoxLayout(self._rows_host)
        self._rows_layout.setContentsMargins(4, 4, 4, 4)
        self._rows_layout.setSpacing(2)
        self._scroll.setWidget(self._rows_host)
        layout.addWidget(self._scroll, 1)

        self._empty_label = QLabel("")
        self._empty_label.setWordWrap(True)
        layout.addWidget(self._empty_label)

        buttons = QDialogButtonBox()
        self._save_btn = buttons.addButton(tr("保存", "Save", "保存"), QDialogButtonBox.AcceptRole)
        self._close_btn = buttons.addButton(tr("关闭", "Close", "閉じる"), QDialogButtonBox.RejectRole)
        self._save_btn.clicked.connect(self._on_save)
        self._close_btn.clicked.connect(self.reject)
        layout.addWidget(buttons)

    # --- 显示 ---

    def retranslate(self) -> None:
        """语言热切换：刷新本窗口静态文案（打开时由 main.py 调度）。"""
        self.setWindowTitle(tr("预设（分组）", "Profiles (groups)", "プリセット（グループ）"))
        self._lbl_profile.setText(tr("预设：", "Profile:", "プリセット:"))
        self._lbl_groups.setText(tr("组数：", "Groups:", "グループ数:"))
        self._lbl_sizes.setText(tr("人数：", "Sizes:", "人数:"))
        self._lbl_lang.setText(tr("语言：", "Language:", "言語:"))
        self._idmode_lbl.setText(tr("人数：", "Count:", "人数:"))
        self._idmode_check.setText(
            tr("使用学号模式", "Use ID mode", "学籍番号モードを使う"))
        self._idmode_check.setToolTip(
            tr("勾选后这个预设改用 1 到「人数」的学号名单，不需要绑定外部名单文件。",
               "When checked this profile uses a numeric list 1..count instead of "
               "binding an external list file.",
               "チェックすると、外部名簿をバインドせず 1〜「人数」の学籍番号名簿を使います。"))
        self._idmode_spin.setToolTip(
            tr("学号模式的人数（生成 1 到该人数的名单）。",
               "How many student IDs (the list becomes 1..count).",
               "学籍番号モードの人数（1〜この人数の名簿を生成します）。"))
        self._new_btn.setText(tr("新建", "New", "新規作成"))
        self._del_btn.setText(tr("删除", "Delete", "削除"))
        self._split_btn.setText(tr("修改分组人数", "Change grouping", "グループ人数を変更"))
        self._split_btn.setToolTip(
            tr("按当前人数平均分配到各组（只填入界面，点「保存」才真正生效）",
               "Spread the current names evenly across the groups (fills the form only — nothing is saved until you click Save)", "現在の人数を各グループに均等割り当て（画面に入力するだけ、「保存」で反映）"))
        self._ocr_btn.setText(tr("OCR 识别分组", "OCR grouping", "OCR グループ分け"))
        self._ocr_btn.setToolTip(
            tr("可一次选多张手写分组照片，按页序自动合并成同一套分组；与名单对应后弹窗公示，采用后仍需点「保存」。",
               "Select one or more photos of a handwritten list; pages are merged in order, matched to the roster, then shown for review. Press Save afterwards.",
               "手書きのグループ表の写真を複数枚まとめて選択できます。ページ順に結合して名簿と対応付け、確認画面を表示します。採用後は「保存」が必要です。"))
        self._lang_combo.setToolTip(
            tr("设为「日本語」后，这个预设抽人时显示三行名（罗马音/假名/中文）。",
               "Set to Japanese to show 3-line names (romaji / kana / Chinese) when drawing in this profile.", "「日本語」にすると、このプリセットの抽選で三行名（ローマ字/かな/中国語）を表示します。"))
        self._names_combo.setToolTip(
            tr("这个预设用哪份名单；选「不绑定」则用切换前的名单。",
               "Which list this profile uses; 'None' keeps the current list.", "このプリセットが使う名簿。「バインドなし」なら現在の名簿を維持します。"))
        # 下拉里「跟随全局 / 不绑定名单」等首项文案跟着语言变
        self._lang_combo.setItemText(0, tr("跟随全局", "Follow app", "アプリに従う"))
        self._names_combo.setItemText(0, tr("不绑定名单", "No list bound", "名簿未バインド"))
        # 重填名单记忆项（label 本身不含翻译，但保留刷新一致性）
        self._refresh_names_combo()
        self._load_current()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        dialogs.center_on_screen(self)
        self._refresh_combo()
        self._load_current()

    def show_and_activate(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    # --- 列表 ---

    def _refresh_combo(self) -> None:
        self._combo.blockSignals(True)
        self._combo.clear()
        for profile in self._store.list():
            label = profile["name"]
            if profile["active"]:
                label = tr("{n}（使用中）", "{n} (in use)", "{n}（使用中）", n=label)
            self._combo.addItem(label, profile["id"])
        if self._current_id and self._combo.findData(self._current_id) < 0:
            self._current_id = 0
        index = self._combo.findData(self._current_id)
        self._combo.setCurrentIndex(index if index >= 0 else 0)
        self._combo.blockSignals(False)
        # 关键：blockSignals 期间 setCurrentIndex 不会发 currentIndexChanged，
        # 所以第一次打开窗口时 _current_id 会一直是 0 —— 表现为「选了预设、
        # 改了语言、点保存却没生效」（_on_save 开头就 return 了）。
        # 刷新后主动把当前项同步回 _current_id 并加载。
        if self._combo.count() and not self._current_id:
            self._current_id = int(self._combo.currentData() or 0)
            self._load_current()

    def _on_combo_changed(self, _index: int) -> None:
        pid = self._combo.currentData()
        if pid is None:
            return
        self._current_id = int(pid)
        self._load_current()

    def _refresh_names_combo(self) -> None:
        """重建预设的名单绑定下拉（来源：已记住的名单）。"""
        from namepicker import name_sources as NS
        cur = NS.profile_source(self._current_id) if self._current_id else ""
        self._names_combo.blockSignals(True)
        self._names_combo.clear()
        self._names_combo.addItem(tr("不绑定名单", "No list bound", "名簿未バインド"), "")
        for src in NS.all_sources():
            self._names_combo.addItem(src.get("label", ""), src.get("id", ""))
        idx = self._names_combo.findData(cur)
        if cur and idx < 0:
            # 绑定的名单记录已经不在记忆里：保留一个占位项，别悄悄回落成「不绑定」，
            # 否则保存时会拿当前名单去覆盖这个预设（Q1 的另一种触发方式）。
            self._names_combo.addItem(
                tr("（绑定的名单已失效）", "(bound list missing)",
                   "（紐づく名簿が見つかりません）"), cur)
            idx = self._names_combo.findData(cur)
        self._names_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._names_combo.blockSignals(False)

    def _load_current(self) -> None:
        profile = self._store.get(self._current_id) if self._current_id else None
        self._pending = {}
        if profile:
            # 组数 0 = 这个预设不启用小组制（下面的按钮全部禁用）
            self._group_spin.setValue(max(0, profile["group_count"] or 0))
            self._pending = {i: g for i, g in enumerate(profile["members"]) if g > 0}
        else:
            # 没有预设时不要给 1 组的错觉，直接停在「0 = 不启用」
            self._group_spin.setValue(0)
        self._name_label.setText(
            tr("名称：{n}", "Name: {n}", "名前: {n}", n=profile["name"]) if profile
            else tr("还没有预设。点右上角「新建」建一个，再用「修改分组人数」"
                    "把学生分到各组。",
                    "No profiles yet. Click \"New\" at the top right, then use "
                    "\"Change grouping\" to assign students to groups.", "プリセットがありません。右上の「新規作成」で作成し、「グループ人数を変更」で学生を割り当ててください。"))
        # 预设语言（旁路存储，不进事件链）
        from namepicker import profile_lang
        cur_lang = profile_lang.get_lang(self._current_id) if self._current_id else ""
        idx = self._lang_combo.findData(cur_lang)
        self._lang_combo.setCurrentIndex(max(0, idx))
        self._lang_combo.setEnabled(bool(profile))
        # 名单绑定 / 学号模式
        self._refresh_names_combo()
        from namepicker import name_sources as NS
        bound = NS.profile_source(self._current_id) if self._current_id else ""
        src = NS.get_source(bound) if bound else None
        id_count = NS.id_mode_count(src)
        self._loading = True
        try:
            self._idmode_check.setChecked(bool(id_count))
            if id_count:
                self._idmode_spin.setValue(id_count)
        finally:
            self._loading = False
        self._sync_mode_enabled(bool(profile))

        self._del_btn.setEnabled(bool(profile))
        self._save_btn.setEnabled(bool(profile))
        self._rebuild_rows()

    # --- 当前预设对应的名单 ---

    def _preset_names(self) -> list[str] | None:
        """当前窗口状态下这个预设对应的名单；None = 绑定的名单取不到。

        Q1：不能永远拿引擎当前的名单（``_names_supplier``）——
        在日语名单加载时编辑化学预设，会对着 25 个日语名字显示/保存
        化学 38 人的分组，一保存就把成员表截成 25 人。
        """
        if self._idmode_check.isChecked():
            count = int(self._idmode_spin.value())
            return [str(i) for i in range(1, count + 1)]
        from namepicker import name_sources as NS
        sid = self._names_combo.currentData() or ""
        if sid:
            src = NS.get_source(sid)
            return NS.source_names(src) if src else None
        return list(self._names_supplier())

    def _sync_mode_enabled(self, has_profile: bool) -> None:
        checked = self._idmode_check.isChecked()
        self._idmode_check.setEnabled(has_profile)
        self._idmode_spin.setEnabled(has_profile and checked)
        self._names_combo.setEnabled(has_profile and not checked)

    def _on_idmode_toggled(self, checked: bool) -> None:
        if not self._loading:
            from namepicker import name_sources as NS
            if checked:
                # 勾选时默认带出当前名单人数，老师只需微调
                names = list(self._names_supplier())
                if names:
                    self._idmode_spin.blockSignals(True)
                    self._idmode_spin.setValue(min(999, max(1, len(names))))
                    self._idmode_spin.blockSignals(False)
            else:
                # 取消学号模式：如果下拉还停在 1-N 的学号源，回到「不绑定名单」
                sid = self._names_combo.currentData() or ""
                src = NS.get_source(sid) if sid else None
                if NS.id_mode_count(src):
                    self._names_combo.blockSignals(True)
                    self._names_combo.setCurrentIndex(0)
                    self._names_combo.blockSignals(False)
        self._sync_mode_enabled(bool(self._current_id))
        self._rebuild_rows()

    def _on_idmode_count_changed(self, _value: int) -> None:
        if not self._loading and self._idmode_check.isChecked():
            self._rebuild_rows()

    def _on_names_combo_changed(self, _index: int) -> None:
        if not self._loading:
            self._rebuild_rows()

    # --- 名单 ---

    def _rebuild_rows(self) -> None:
        while self._rows_layout.count():
            item = self._rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                # 先脱离父对象再排队删除：只调 deleteLater() 的话，
                # findChildren 在重建过程中仍会看到旧行，反复重建会不断堆积。
                widget.setParent(None)
                widget.deleteLater()
        self._group_buttons = []

        names = self._preset_names()
        if names is None:
            self._empty_label.setText(tr(
                "这个预设绑定的名单找不到（文件被移动或删除了）。\n"
                "请重新选择名单、取消绑定，或勾选「使用学号模式」。",
                "The list bound to this profile cannot be found (the file was "
                "moved or deleted).\nPick another list, unbind it, or turn on "
                "\"Use ID mode\".",
                "このプリセットに紐づく名簿が見つかりません（ファイルが移動または削除されました）。\n"
                "別の名簿を選ぶか、バインドを解除するか、「学籍番号モードを使う」をチェックしてください。"))
            names = []
        else:
            self._empty_label.setText(
                "" if names else tr("还没有加载名单。先在主面板导入名单，再回来分组。",
                                    "No names loaded yet. Import a name list first.",
                                    "名簿が読み込まれていません。先にメインパネルで名簿をインポートしてから割り当ててください。"))
        self._split_btn.setEnabled(bool(names) and bool(self._current_id)
                                   and self._group_spin.value() > 0)

        group_count = self._group_spin.value()
        grouping = group_count > 0
        for index, name in enumerate(names):
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(2, 0, 2, 0)
            row_layout.setSpacing(4)

            label = QLabel(f"{index + 1}. {name}")
            label.setMinimumWidth(150)
            row_layout.addWidget(label, 1)

            # 明确写出「这个人现在在第几组」，不要让人从按钮高亮去猜
            current = int(self._pending.get(index, 0))
            state = QLabel(self._group_text(current, grouping))
            state.setFixedWidth(72)
            state.setAlignment(Qt.AlignCenter)
            state.setStyleSheet(
                f"color: {theme.c('success') if current and grouping else theme.c('faint')};"
                " font-size: 12px;")
            row_layout.addWidget(state)

            group_box = QButtonGroup(row)
            group_box.setExclusive(True)
            for group in range(1, group_count + 1):
                button = QPushButton(str(group))
                button.setCheckable(True)
                button.setChecked(group == current)
                button.setFixedWidth(30)
                button.setToolTip(tr("分到第 {g} 组", "Put in group {g}", "第 {g} グループに割り当て", g=group))
                button.clicked.connect(
                    lambda _checked=False, i=index, g=group: self._assign(i, g))
                group_box.addButton(button)
                row_layout.addWidget(button)

            # 取消分组：单独一个「未分组」，不用再猜哪个按钮是取消。
            # 宽度必须够 —— 四个字被裁掉一半就没人认得出来。
            clear = QPushButton(tr("未分组", "Ungroup", "未割り当て"))
            clear.setFixedWidth(CLEAR_BUTTON_WIDTH)
            clear.setCheckable(True)
            clear.setChecked(current == 0 or not grouping)
            clear.setToolTip(tr("取消分组（不参与组权重）",
                                "Remove from any group (ignored by group weighting)", "グループから外す（グループ加重の対象外）"))
            clear.clicked.connect(lambda _checked=False, i=index: self._assign(i, 0))
            group_box.addButton(clear)
            row_layout.addWidget(clear)

            # 组数为 0 时这些按钮全部变灰：功能不可用就要看得出来不可用
            for button in group_box.buttons():
                button.setEnabled(grouping)

            self._rows_layout.addWidget(row)
        self._rows_layout.addStretch(1)
        self._update_sizes()

    @staticmethod
    def _group_text(group: int, grouping: bool = True) -> str:
        if not grouping:
            return tr("不启用", "Off", "無効")
        if group <= 0:
            return tr("未分组", "No group", "未割り当て")
        return tr("第 {g} 组", "Group {g}", "第 {g} グループ", g=group)

    def _set_status(self, text: str, ok: bool = True) -> None:
        self._sizes_label.setText(text)
        self._sizes_label.setStyleSheet(
            f"color: {theme.c('success') if ok else theme.c('warning')}; font-size: 12px;")

    def _assign(self, index: int, group: int) -> None:
        if group <= 0:
            self._pending.pop(index, None)
        else:
            self._pending[index] = group
        self._rebuild_rows()

    def _update_sizes(self) -> None:
        group_count = self._group_spin.value()
        if group_count <= 0:
            self._set_status(tr("未启用分组", "Grouping is off", "グループ制が無効です"), ok=True)
            self._sizes_label.setStyleSheet(
                f"color: {theme.c('faint')}; font-size: 12px;")
            return
        names = self._preset_names() or []
        if not names:
            self._sizes_label.setText("")
            return
        counts = {}
        for index in range(len(names)):
            g = self._pending.get(index, 0)
            counts[g] = counts.get(g, 0) + 1
        parts = [tr("{g}组 {n}人", "G{g}: {n}", "G{g}: {n} 名", g=g, n=counts.get(g, 0))
                 for g in range(1, group_count + 1)]
        unassigned = counts.get(0, 0)
        text = " / ".join(parts)
        if unassigned:
            text += tr("  ·  未分组 {n} 人", "  ·  ungrouped {n}", "  ·  未割り当て {n} 名", n=unassigned)
            # 有人没分组时给个提醒色：这些人不参与组权重
            self._set_status(text, ok=False)
        else:
            self._set_status(text, ok=True)

    def _update_hint(self) -> None:
        """操作说明跟着组数变：0 组时说清楚「分组功能不启用」。"""
        if self._group_spin.value() <= 0:
            self._hint.setText(tr(
                "组数填 0 表示这个预设不启用小组制：抽取只按每个人的次数算，"
                "下面的组号按钮全部不可用。改成 1 以上即启用小组制。",
                "A group count of 0 means this profile does not use groups: draws "
                "use per-student counts only, and every group button below is "
                "disabled. Set it to 1 or more to enable grouping.", "グループ数を 0 にするとグループ制は無効になります: 抽選は個人の回数のみで、下のグループボタンはすべて無効です。1 以上にするとグループ制が有効になります。"))
        else:
            self._hint.setText(tr(
                "点「1 2 3 …」把这个学生分到那一组；点「未分组」把他移出所有组"
                "（未分组的人不参与组间均衡）。左侧「未分组 / 第 N 组」是当前状态。"
                "「修改分组人数」只是把初值填进表格，点「保存」才真正生效。",
                "Click a number to put a student in that group; click \"Ungroup\" to "
                "remove them from every group (ungrouped students are ignored by group "
                "balancing). The label on the left shows the current state. "
                "\"Change grouping\" only fills the table — nothing is saved until "
                "you click Save.", "「1 2 3 …」をクリックするとその学生をグループに割り当てます。「未割り当て」をクリックするとすべてのグループから外します（未割り当てはグループ均衡の対象外）。左側の「未割り当て / 第 N グループ」が現在の状態です。「グループ人数を変更」は表に初期値を入力するだけで、「保存」を押すと反映されます。"))

    def _on_group_count_changed(self, _value: int) -> None:
        """组数变化时立刻刷新：0 → 全部禁用；变大/变小 → 重排按钮。"""
        # 超出新组数的旧分配要清掉，否则会留下指向不存在组的数字
        limit = self._group_spin.value()
        if limit <= 0:
            self._pending = {}
        else:
            self._pending = {i: g for i, g in self._pending.items() if 1 <= g <= limit}
        self._update_hint()
        self._rebuild_rows()

    # --- 动作 ---

    def _on_split(self) -> None:
        """均分：先确认，再只填进界面（不动磁盘）。"""
        names = self._preset_names()
        if not names:
            return
        group_count = self._group_spin.value()
        if group_count <= 0:
            return
        reply = QMessageBox.question(
            self,
            tr("修改分组人数", "Change grouping", "グループ人数を変更"),
            tr("将按当前 {n} 人平均分到 {g} 个组（每组约 {p} 人）。\n\n"
               "这会覆盖你在表格里已经做过的分配。\n"
               "确认后只填入界面，点「保存」才会真正生效。",
               "Spread the current {n} students across {g} groups "
               "(about {p} each).\n\nThis overwrites any assignment you already made "
               "in the table.\nAfter confirming it only fills the form — click Save "
               "to apply.", "現在の {n} 名を {g} グループに均等割り当てします（各グループ約 {p} 名）。\n\n表で行った割り当ては上書きされます。\n確認後は画面に入力されるだけです。「保存」を押すと反映されます。",
               n=len(names), g=group_count, p=max(1, len(names) // group_count)),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        self._pending = self._store.balanced_assignment(group_count, len(names))
        self._rebuild_rows()

    def _on_ocr(self) -> None:
        """OCR 识别分组：多选照片 → 合并识别 → 公示（不自动关）→ 采用后填入表格。

        全程不写链；采用后仍要用户点「保存」。OCR 依赖随安装包内置，开箱即用。
        """
        from ocr import OcrUnavailable, ReviewDialog, recognize_groups, recognizer_available

        names = self._preset_names()
        if not names:
            QMessageBox.information(
                self, tr("无法识别", "Cannot recognise", "認識できません"),
                tr("请先加载名单（或给这个预设绑定名单），OCR 需要名单来一一对应。",
                   "Load a roster first (or bind one to this profile); OCR needs it "
                   "to match names.",
                   "まず名簿を読み込んでください（またはこのプリセットに名簿をバインド）。OCR は対応付けに名簿が必要です。"))
            return
        if not recognizer_available():
            QMessageBox.warning(
                self, tr("OCR 不可用", "OCR unavailable", "OCR を利用できません"),
                tr("轻量 OCR 原生组件缺失（ocr_mnn）。请重新安装程序，或从源码构建 ocr_mnn。",
                   "The bundled native OCR component (ocr_mnn) is missing. "
                   "Reinstall the app, or build ocr_mnn from source.",
                   "軽量 OCR ネイティブ成分（ocr_mnn）が見つかりません。アプリを再インストールするか、"
                   "ソースから ocr_mnn をビルドしてください。"))
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self, tr("选择分组照片（可多选）", "Choose group photos (multi-select)",
                     "グループ表の写真を選択（複数可）"),
            "", tr("图片 (*.png *.jpg *.jpeg *.bmp);;所有文件 (*)",
                   "Images (*.png *.jpg *.jpeg *.bmp);;All files (*)",
                   "画像 (*.png *.jpg *.jpeg *.bmp);;すべてのファイル (*)"))
        if not paths:
            return
        try:
            result = recognize_groups(paths, names)
        except OcrUnavailable as exc:
            QMessageBox.warning(self, tr("识别失败", "Recognition failed", "認識に失敗"), str(exc))
            return
        if not result.groups:
            QMessageBox.information(
                self, tr("没有识别到分组", "No groups found", "グループが見つかりません"),
                tr("图片里没有识别出分组。请换一张更清晰的照片，或继续用手动分组。",
                   "No groups were recognised. Try a clearer photo, or keep using "
                   "manual grouping.",
                   "グループを認識できませんでした。より鮮明な写真を試すか、手動での割り当てを利用してください。"))
            return
        review = ReviewDialog(result, names, self)
        review.exec()
        if not review.adopted:
            return
        # 采用：只填界面，不写链（保存仍走 _on_save）
        pending: dict[int, int] = {}
        for group, indices in result.groups.items():
            for index in indices:
                pending[index] = group
        self._pending = pending
        self._rebuild_rows()
        QMessageBox.information(
            self, tr("已填入", "Filled in", "入力しました"),
            tr("分组已填入表格（{n} 人已分组，{u} 人未分组）。\n"
               "请核对后点「保存」才会真正写入。",
               "Groups filled into the form ({n} grouped, {u} ungrouped).\n"
               "Review them, then press Save to persist.",
               "グループを表に入力しました（{n} 名割り当て、{u} 名未割り当て）。\n"
               "確認して「保存」を押すと反映されます。",
               n=sum(len(v) for v in result.groups.values()), u=len(result.unmatched)))

    def _on_new(self) -> None:
        name, ok = QInputDialog.getText(
            self, tr("新建预设", "New profile", "プリセットを新規作成"),
            tr("预设名称（例如：化学课）:", "Profile name (e.g. Chemistry):", "プリセット名（例: 化学の授業）:"))
        if not ok or not name.strip():
            return
        try:
            pid = self._store.create(name.strip())
        except ProfileError as exc:
            QMessageBox.warning(self, tr("新建失败", "Could not create", "新規作成に失敗"), str(exc))
            return
        self._current_id = pid
        self._refresh_combo()
        self._load_current()

    def _on_delete(self) -> None:
        if not self._current_id:
            return
        profile = self._store.get(self._current_id) or {}
        reply = QMessageBox.warning(
            self,
            tr("删除预设", "Delete profile", "プリセットを削除"),
            tr("删除「{n}」？\n\n这个分组规则会从记录中移除（不可撤销），"
               "但分数和抽取次数不受影响。",
               "Delete \"{n}\"?\n\nThe grouping rule is removed (cannot be undone); "
               "scores and draw counts are untouched.",
               "「{n}」を削除しますか？\n\nこのグループ規則は記録から削除されます（取り消し不可）。スコアと抽選回数は影響を受けません。",
               n=profile.get("name", "")),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        try:
            deleted_id = self._current_id
            self._store.delete(deleted_id)
            from namepicker import profile_lang, name_sources
            profile_lang.remove_lang(deleted_id)
            name_sources.unbind_profile(deleted_id)
        except ProfileError as exc:
            QMessageBox.warning(self, tr("删除失败", "Could not delete", "削除に失敗"), str(exc))
            return
        self._current_id = 0
        self._refresh_combo()
        self._load_current()
        self.saved.emit()

    def _on_save(self) -> None:
        if not self._current_id:
            return
        names = self._preset_names()
        if names is None:
            # Q1：绑定的名单取不到时绝不能拿别的名单去覆盖，否则 38 人的分组会被截成 25
            QMessageBox.warning(
                self, tr("保存失败", "Could not save", "保存に失敗"),
                tr("这个预设绑定的名单找不到（文件被移动或删除了），无法保存分组。\n"
                   "请重新选择名单、取消绑定，或勾选「使用学号模式」。",
                   "The list bound to this profile cannot be found (the file was moved "
                   "or deleted), so the grouping cannot be saved.\nPick another list, "
                   "unbind it, or turn on \"Use ID mode\".",
                   "このプリセットに紐づく名簿が見つからないため、グループを保存できません。\n"
                   "別の名簿を選ぶか、バインドを解除するか、「学籍番号モードを使う」をチェックしてください。"))
            return
        names = list(names)
        group_count = self._group_spin.value()
        try:
            profile = self._store.get(self._current_id) or {}
            if group_count <= 0:
                # 0 组 = 不启用小组制（C++ 侧接受 0，见 OP_PROFILE_RULE）。
                # 名单槽位仍按人数保留：抽取次数按下标存，槽位没了次数就写不进去。
                self._store.set_rule(self._current_id, 0, len(names))
            else:
                if profile.get("group_count") != group_count or \
                        len(profile.get("members", [])) != len(names):
                    self._store.set_rule(self._current_id, group_count, len(names))
                # 只提交真正变化的下标
                mapping = {index: self._pending.get(index, 0)
                           for index in range(len(names))}
                self._store.assign_bulk(self._current_id, mapping)
        except ProfileError as exc:
            QMessageBox.warning(self, tr("保存失败", "Could not save", "保存に失敗"), str(exc))
            return
        # 预设语言 / 名单绑定单独存旁路（不是事件链字段）
        from namepicker import profile_lang, name_sources
        profile_lang.set_lang(self._current_id, self._lang_combo.currentData() or "")
        if self._idmode_check.isChecked():
            # Q2：学号模式绑定 1..N 的范围名单，切预设时按这个人数生成 1..N
            src = name_sources.remember_ids(int(self._idmode_spin.value()))
            name_sources.bind_profile(self._current_id, src["id"])
        else:
            name_sources.bind_profile(self._current_id, self._names_combo.currentData() or "")
        self.saved.emit()
        self._refresh_combo()
        self._load_current()
        if group_count <= 0:
            QMessageBox.information(
                self, tr("已保存", "Saved", "保存しました"),
                tr("已保存：这个预设不启用小组制，抽取只按每个人的次数算。",
                   "Saved: this profile does not use groups, so draws rely on "
                   "per-student counts only.", "保存しました: このプリセットはグループ制を使用せず、抽選は個人の回数のみで行われます。"))
        else:
            QMessageBox.information(
                self, tr("已保存", "Saved", "保存しました"),
                tr("分组已保存。用悬浮球右键 → 预设 切换过去即可生效。",
                   "Saved. Switch to it from the ball's right-click menu → Profiles.", "グループを保存しました。フローティングボールを右クリック → プリセット で切り替えると反映されます。"))
