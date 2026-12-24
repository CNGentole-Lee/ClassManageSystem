"""OCR 分组结果的公示弹窗。

明确要求：**分组之后弹窗公示，不自动关闭** —— 即使全部识别成功也要老师当场核对。
按组列出谁在哪一组，未匹配/未分组的人单独列出；点「采用」才把结果填进编辑表格，
点「取消」则丢弃。本弹窗本身不写事件链，写链仍由预设窗口的「保存」负责。
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from namepicker import dialogs, i18n, theme
from namepicker.i18n import tr

from .grouping import GroupedResult


class ReviewDialog(QDialog):
    """公示 OCR 分组结果，等人确认；不设任何自动关闭定时器。"""

    def __init__(self, result: GroupedResult, names: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("OCR 分组结果（请核对）", "OCR groups (please review)",
                               "OCR グループ結果（確認してください）"))
        self.setMinimumSize(520, 420)
        self.resize(600, 560)
        self.result = result
        self.adopted = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(8)

        tip = QLabel(tr(
            "请核对下面的分组。识别可能有个别错误，未识别的人保留「未分组」。\n"
            "确认无误后点「采用」，再回到预设窗口点「保存」才会真正生效。",
            "Please review the groups below. Recognition can make mistakes; "
            "anyone not recognised stays ungrouped.\nClick Adopt when correct, "
            "then press Save in the Profiles window to persist.",
            "下のグループを確認してください。認識ミスがある可能性があり、"
            "認識できなかった人は「未割り当て」のままです。\n"
            "問題なければ「採用」を押し、プリセット画面で「保存」してください。"))
        tip.setWordWrap(True)
        layout.addWidget(tip)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        rows = QVBoxLayout(host)
        rows.setContentsMargins(4, 4, 4, 4)
        rows.setSpacing(4)

        for group in sorted(result.groups):
            members = [names[i] for i in result.groups[group] if 0 <= i < len(names)]
            expected = result.expected.get(group)
            if expected and len(members) < expected:
                title = QLabel(tr("第 {g} 组（{n}/{e} 人，缺 {d} 人）：{who}",
                                  "Group {g} ({n}/{e}, {d} missing): {who}",
                                  "第 {g} グループ（{n}/{e} 名、{d} 名不足）: {who}",
                                  g=group, n=len(members), e=expected,
                                  d=expected - len(members), who="、".join(members)))
                title.setStyleSheet(f"color: {theme.c('warning')};")
            else:
                title = QLabel(tr("第 {g} 组（{n} 人）：{who}",
                                  "Group {g} ({n}): {who}",
                                  "第 {g} グループ（{n} 名）: {who}",
                                  g=group, n=len(members), who="、".join(members)))
            title.setWordWrap(True)
            rows.addWidget(title)

        if result.unmatched:
            warn = QLabel(tr("未识别 / 未分组（{n} 人）：{who}",
                             "Not recognised / ungrouped ({n}): {who}",
                             "未認識 / 未割り当て（{n} 名）: {who}",
                             n=len(result.unmatched), who="、".join(result.unmatched)))
            warn.setWordWrap(True)
            warn.setStyleSheet(f"color: {theme.c('warning')}; font-size: 13px;")
            rows.addWidget(warn)
        else:
            ok = QLabel(tr("全部 {n} 人都已识别。", "All {n} recognised.",
                           "全 {n} 名を認識しました。", n=len(names)))
            ok.setStyleSheet(f"color: {theme.c('success')}; font-size: 13px;")
            rows.addWidget(ok)

        rows.addStretch(1)
        scroll.setWidget(host)
        layout.addWidget(scroll, 1)

        buttons = QDialogButtonBox()
        self._adopt = buttons.addButton(tr("采用", "Adopt", "採用"),
                                        QDialogButtonBox.AcceptRole)
        self._cancel = buttons.addButton(tr("取消", "Cancel", "キャンセル"),
                                         QDialogButtonBox.RejectRole)
        self._adopt.clicked.connect(self._on_adopt)
        self._cancel.clicked.connect(self.reject)
        layout.addWidget(buttons)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        dialogs.center_on_screen(self)

    def _on_adopt(self) -> None:
        self.adopted = True
        self.accept()
