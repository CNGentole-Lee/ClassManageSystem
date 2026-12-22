"""HistoryModel —— 抽取历史的 Model/View 模型（替代 QTableWidget）。

为什么不用 QTableWidget：
    QTableWidget 每条记录持有 2 个 QTableWidgetItem（QObject），
    `setRowCount(N)` + setItem 必然 O(N) 建/销对象。几千条时每次抽取都卡，
    而裁上限又会丢日志（多预设下尤其不够用）。

    Model/View 把数据留在 Python list（append O(1)），视图**只对可见行**
    调 `data()`，渲染成本 O(可见行数)，与总条数无关。历史可以无限长且全部保留。

零拷贝：`_rows` 直接引用 `engine._history` 同一个 list（引擎用 .clear() 清空，
不会重新赋值，所以引用始终有效）。
"""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt

_TIME_FMT = "%Y-%m-%d %H:%M:%S"


class HistoryModel(QAbstractTableModel):
    """只读的历史表模型：0 列时间、1 列名字，**新的在前**。"""

    def __init__(self, history: list, parent=None):
        super().__init__(parent)
        self._rows = history           # 与 engine._history 同一对象，零拷贝
        self._known = len(history)     # 上次与视图同步到的条数
        self._headers = ["时间", "名字"]

    # --- QAbstractTableModel 只读接口（视图按需调用，只覆盖可见行）---

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802
        return 0 if parent.isValid() else 2

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid() or role != Qt.DisplayRole:
            return None
        n = len(self._rows)
        row = index.row()
        if row < 0 or row >= n:
            return None
        # _history 是旧→新，显示要求新的在前 → 第 0 行取最后一项
        name, dt = self._rows[n - 1 - row]
        if index.column() == 0:
            return dt.strftime(_TIME_FMT) if isinstance(dt, datetime) else str(dt)
        return name

    def headerData(self, section: int, orientation,  # noqa: N802
                   role: int = Qt.DisplayRole):
        if role != Qt.DisplayRole or orientation != Qt.Horizontal:
            return None
        if 0 <= section < len(self._headers):
            return self._headers[section]
        return None

    # --- 供界面调用 ---

    def set_headers(self, headers) -> None:
        """语言切换时更新表头（不重建数据）。"""
        self._headers = list(headers)
        self.headerDataChanged.emit(Qt.Horizontal, 0, 1)

    def refresh(self) -> None:
        """把视图同步到 engine._history 的当前状态，只处理**变化量**。

        - 新增 d 条 → 顶部插入 d 行（O(d)，视图不动其余行）
        - 变少（清空/换名单）→ 重置模型（O(1)，不逐行删）
        自适应写法让所有既有调用点（抽取/连抽/清空/切名单）都不用改语义。
        """
        n = len(self._rows)
        if n == self._known:
            return
        if n < self._known:
            self.beginResetModel()
            self._known = n
            self.endResetModel()
            return
        delta = n - self._known
        self.beginInsertRows(QModelIndex(), 0, delta - 1)   # 新的在前 → 插顶部
        self._known = n
        self.endInsertRows()
