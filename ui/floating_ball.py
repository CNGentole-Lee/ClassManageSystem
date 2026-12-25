"""FloatingBall —— 屏幕边缘可拖动的小圆球，用于随机抽名字。"""

import ctypes
import sys

from PySide6.QtCore import (
    Qt, QPoint, QTimer, Signal, QPropertyAnimation, QEasingCurve, Property
)
from PySide6.QtGui import (
    QAction, QPainter, QBrush, QColor, QFont, QPen, QMouseEvent,
)
from PySide6.QtWidgets import QWidget, QApplication, QMenu

from namepicker import theme
from namepicker.i18n import tr


# --- 强制置顶（跨平台）-------------------------------------------------
#
# Qt 的 WindowStaysOnTopHint 只保证「同一桌面内高于普通窗口」，两个平台都还有
# 各自的一道坎：
#
#   Windows：全屏应用会把普通置顶窗口压住，需要 SetWindowPos(HWND_TOPMOST)
#            把窗口钉进 topmost 层。
#   macOS  ：光调窗口层级**不够**。实测（CGWindowList onScreenOnly）发现：
#            regular 激活策略的应用自己占着一个桌面 Space，切到 PPT 的全屏
#            Space 后窗口根本不在那儿；换成 accessory 策略（LSUIElement）后，
#            它不占 Space，窗口才能加入当前全屏 Space。
#            因此 macOS 侧的关键是 macos_window.set_accessory_policy()（在
#            main.py 启动时调用）+ 这里的窗口属性。
#
# 置顶只是增强，任何一步失败都静默跳过。

try:  # 包内相对导入（正常运行时）
    from namepicker import macos_window
except ImportError:  # 允许把 namepicker 目录直接加进 sys.path 的用法
    import namepicker.macos_window  # type: ignore

# --- Windows ---
_HWND_TOPMOST = -1
_SWP_NOMOVE = 0x0002
_SWP_NOSIZE = 0x0001
_SWP_NOACTIVATE = 0x0010

# 历史坑：原来这里写的是 ctypes.windll... 然后 _HWND = ctypes.wintypes.HWND。
# `import ctypes` 并不会带出 wintypes 子模块，于是第 20 行抛 AttributeError，
# 被下面那个宽松的 except 吞掉 → _SetWindowPos = None → Windows 上的强制置顶
# 一直是空操作（除非某个库碰巧先 import 了 ctypes.wintypes）。
# 现在直接用 ctypes.c_void_p 传 HWND，彻底不依赖 wintypes。
_SetWindowPos = None
if sys.platform == "win32":
    try:
        _SetWindowPos = ctypes.windll.user32.SetWindowPos
        _SetWindowPos.restype = ctypes.c_bool
        _SetWindowPos.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            ctypes.c_uint,
        ]
    except Exception:
        _SetWindowPos = None


def force_topmost(widget: QWidget) -> None:
    """把控件钉在最上层：Windows 用 SetWindowPos，macOS 用 NSWindow 浮层。

    macOS 的全屏覆盖依赖应用激活策略（accessory），见模块顶部说明。
    """
    if sys.platform == "darwin":
        macos_window.bring_to_front(widget, macos_window.BALL_LEVEL)
        return

    if _SetWindowPos is None:
        return
    try:
        _SetWindowPos(
            ctypes.c_void_p(int(widget.winId())),
            ctypes.c_void_p(_HWND_TOPMOST),
            0, 0, 0, 0,
            _SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOACTIVATE,
        )
    except Exception:
        pass


class FloatingBall(QWidget):
    """50×50 的圆形悬浮按钮，始终置顶，显示「抽」，抽中时短暂闪烁。"""

    ball_clicked = Signal()
    open_panel_requested = Signal()  # 右键 → 打开管理面板
    points_panel_requested = Signal()  # 右键 → 打开小组积分窗口
    multi_draw_requested = Signal(int)  # 右键 → 连抽 N 人
    profile_selected = Signal(int)      # 右键 → 切换预设（0 = 不分组）
    profiles_requested = Signal()       # 右键 → 管理预设…
    ja_mode_toggled = Signal(bool)      # 右键 → 日语三行名开关
    # 托盘被系统隐藏时（macOS 菜单栏自动隐藏 / 没有 Dock 图标），
    # 这些动作由悬浮球右键菜单兜底，保证功能不丢。
    wipe_requested = Signal()           # 右键 → 彻底重置
    quit_requested = Signal()           # 右键 → 退出程序
    about_requested = Signal()          # 右键 → 关于（许可证声明）

    # 连抽人数（右键菜单里竖排展开的选项）
    MULTI_DRAW_CHOICES = tuple(range(2, 11))

    BALL_SIZE = 50

    COLOR_NORMAL = QColor(70, 130, 180, 200)    # 钢蓝，约 78% 不透明
    COLOR_FLASH = QColor(255, 215, 0, 230)       # 金色
    COLOR_BORDER = QColor(255, 255, 255, 80)

    DOUBLE_CLICK_MS = 400  # 两次点击之间判定双击的最大间隔

    @staticmethod
    def menu_stylesheet() -> str:
        """右键菜单样式：跟随深/浅色，避免深色模式下白底黑字或反过来的惨案。"""
        return f"""
            QMenu {{
                background: {theme.c("panel")};
                color: {theme.c("text")};
                border: 1px solid {theme.c("card_border")};
                border-radius: 4px;
                padding: 4px 0;
            }}
            QMenu::item {{
                padding: 6px 24px;
                font-family: "{theme.font_family()}";
                font-size: 13px;
            }}
            QMenu::item:selected {{
                background: {theme.c("accent")};
                color: {theme.c("accent_text")};
            }}
            QMenu::separator {{
                height: 1px;
                background: {theme.c("card_border")};
                margin: 4px 8px;
            }}
            QMenu::right-arrow {{
                width: 12px;
                height: 12px;
            }}
        """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._is_flashing = False
        self._drag_pos: QPoint | None = None
        self._drag_active = False
        self._click_count = 0
        self._click_timer: QTimer | None = None
        # (profiles, active_id)：右键菜单要显示的预设，由 main.py 注入
        self._menu_profiles: tuple[list[dict], int] = ([], 0)

        # Apple 按压缩放微交互（官方 pressed scale(0.95)，松开 OutBack 回弹）
        self._press_scale = 1.0
        self._press_anim = QPropertyAnimation(self, b"pressScale")
        self._init_ui()

    def _init_ui(self) -> None:
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.Tool
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        if sys.platform == "darwin":
            # Qt.Tool 在 macOS 上就是 NSPanel，默认 hidesOnDeactivate=YES：
            # 一旦本程序失焦（老师切到 PPT 放映），系统会把整个球隐藏，
            # 看起来就像「置顶失效」。这个属性让它保持可见。
            self.setAttribute(Qt.WA_MacAlwaysShowToolWindow, True)

        self.setFixedSize(self.BALL_SIZE, self.BALL_SIZE)
        self._position_at_right_edge()

        QTimer.singleShot(100, lambda: force_topmost(self))
        # Space 切换 / PPT 进入全屏时 NSWindow 属性可能被重置，持续保活
        macos_window.install_overlay_keeper(self)

    # --- 事件 ---

    def showEvent(self, event) -> None:
        """每次显示都重新确认浮层属性。

        「隐藏悬浮球」按钮会 hide()/show() 这个窗口；Qt 在隐藏/显示之间可能重建
        平台窗口，NSWindow 上的 level / collectionBehavior 就丢了。这里补一次，
        顺便保证重新显示后仍然盖在全屏应用之上。
        """
        super().showEvent(event)
        force_topmost(self)

    def _position_at_right_edge(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            return
        geom = screen.availableGeometry()
        x = geom.right() - self.BALL_SIZE - 10
        y = geom.center().y() - self.BALL_SIZE // 2
        self.move(x, y)

    # --- 公共接口 ---

    def flash_drawing(self) -> None:
        """短暂闪金色，然后恢复正常。"""
        self._is_flashing = True
        self.update()
        QTimer.singleShot(400, self._end_flash)

    def _end_flash(self) -> None:
        self._is_flashing = False
        self.update()

    # --- 拖拽处理 ---

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            self._drag_active = False
            self._press_anim.stop(); self._press_anim.setStartValue(self._press_scale)
            self._press_anim.setEndValue(0.95)
            self._press_anim.setEasingCurve(QEasingCurve.OutCubic)
            self._press_anim.setDuration(110)
            self._press_anim.start()
            event.accept()
        else:
            event.ignore()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if event.buttons() & Qt.LeftButton and self._drag_pos is not None:
            delta = event.globalPos() - (self.frameGeometry().topLeft() + self._drag_pos)
            if delta.manhattanLength() > 3:
                self._drag_active = True
            if self._drag_active:
                new_pos = event.globalPos() - self._drag_pos
                self._clamp_to_screen(new_pos)
                force_topmost(self)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._press_scale < 1.0 and not self._drag_active:
            self._press_anim.stop(); self._press_anim.setStartValue(self._press_scale)
            self._press_anim.setEndValue(1.0)
            self._press_anim.setEasingCurve(QEasingCurve.OutBack)   # 回弹
            self._press_anim.setDuration(180)
            self._press_anim.start()
        if event.button() == Qt.LeftButton:
            was_drag = self._drag_active
            self._drag_pos = None
            self._drag_active = False

            if not was_drag:
                # 用定时器判定双击
                self._click_count += 1
                if self._click_count == 1:
                    # 第一次点击 —— 启动定时器
                    if self._click_timer is None:
                        self._click_timer = QTimer(self)
                        self._click_timer.setSingleShot(True)
                        self._click_timer.timeout.connect(self._on_click_timeout)
                    self._click_timer.start(self.DOUBLE_CLICK_MS)
                elif self._click_count >= 2:
                    # 双击触发
                    if self._click_timer is not None:
                        self._click_timer.stop()
                    self._click_count = 0
                    self.ball_clicked.emit()
            event.accept()
        elif event.button() == Qt.RightButton:
            self._show_context_menu(event.globalPos())
            event.accept()

    def _on_click_timeout(self) -> None:
        """单击超时 —— 重置计数，不触发动作。"""
        self._click_count = 0

    def build_context_menu(self, profiles=None,
                           active_profile: int = 0) -> QMenu:
        """构建右键菜单（与 exec_ 分开，便于测试）。

        profiles 为 None 或空列表时不显示「预设」子菜单 —— 没建过预设的
        老师看到的是和以前一样的菜单。
        """
        menu = QMenu(self)
        menu.setStyleSheet(self.menu_stylesheet())

        # 连抽 —— 悬停后竖排展开 2~10 人（左键双击本来就能抽一个，不重复放）
        multi_menu = menu.addMenu(tr("连抽", "Multi-draw", "連続抽選"))
        multi_menu.setStyleSheet(self.menu_stylesheet())
        for count in self.MULTI_DRAW_CHOICES:
            action = QAction(tr("{n} 人", "{n} names", "{n} 名", n=count), self)
            action.triggered.connect(
                lambda _checked=False, n=count: self.multi_draw_requested.emit(n)
            )
            multi_menu.addAction(action)

        points_action = QAction(tr("积分管理", "Points", "ポイント管理"), self)
        points_action.triggered.connect(self.points_panel_requested.emit)
        menu.addAction(points_action)

        # 预设：课前点一下换一套分组规则。选中项打勾，切换后立即生效。
        # 「管理预设…」**无条件**出现 —— 没有预设时它就是新建第一个的入口，
        # 藏进 if profiles 里会让第一次使用的人永远找不到。
        menu.addSeparator()
        profile_menu = menu.addMenu(tr("预设", "Profiles", "プリセット"))
        profile_menu.setStyleSheet(self.menu_stylesheet())
        for profile in profiles or []:
            label = profile.get("name") or ""
            groups = int(profile.get("group_count", 0) or 0)
            if groups > 0:
                label = tr("{name}（{n} 组）", "{name} ({n} groups)", "{name}（{n} グループ）",
                           name=label, n=groups)
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(int(profile.get("id", 0)) == int(active_profile))
            action.triggered.connect(
                lambda _checked=False, pid=int(profile.get("id", 0)):
                self.profile_selected.emit(pid)
            )
            profile_menu.addAction(action)

        if profiles:
            profile_menu.addSeparator()
            if active_profile:
                none_action = QAction(tr("本次不分班", "No groups this lesson", "今回はグループ分けなし"), self)
                none_action.triggered.connect(
                    lambda _checked=False: self.profile_selected.emit(0))
                profile_menu.addAction(none_action)
        else:
            hint = QAction(tr("（还没有预设）", "(no profiles yet)", "（プリセットがありません）"), self)
            hint.setEnabled(False)
            profile_menu.addAction(hint)
            profile_menu.addSeparator()

        manage_action = QAction(tr("管理预设…", "Manage profiles…", "プリセットを管理…"), self)
        manage_action.triggered.connect(self.profiles_requested.emit)
        profile_menu.addAction(manage_action)

        menu.addSeparator()

        # 日语三行名：渲染层开关，不进事件链，切了立刻生效不用重启。
        # 勾选状态取当前实际值（预设联动可能已自动打开），老师点一下就固定成
        # 自己的选择。
        from namepicker import ja_mode as _ja
        ja_action = QAction(tr("日语三行名", "Japanese 3-line names", "日本語三行名"), self)
        ja_action.setCheckable(True)
        ja_action.setChecked(_ja.enabled())
        # QAction.triggered 对可勾选项会传 checked；直接 connect 到 emit 会
        # 因为 emit 无参而报 "needs 1 argument(s), 0 given"，所以显式转发。
        ja_action.triggered.connect(
            lambda checked=False: self.ja_mode_toggled.emit(bool(checked)))
        menu.addAction(ja_action)

        open_action = QAction(tr("打开管理面板", "Open panel", "管理パネルを開く"), self)
        open_action.triggered.connect(self.open_panel_requested.emit)
        menu.addAction(open_action)

        # 下面几项原本只在托盘菜单里。macOS 切到 accessory 策略后没有 Dock 图标，
        # 而菜单栏又可能被系统设为自动隐藏，所以在这里再放一份，保证任何情况下
        # 都能抽人 / 重置 / 退出。
        menu.addSeparator()
        draw_action = QAction(tr("抽取名字", "Draw a name", "名前を抽選"), self)
        draw_action.triggered.connect(self.ball_clicked.emit)
        menu.addAction(draw_action)

        wipe_action = QAction(tr("彻底重置...", "Full reset...", "完全リセット..."), self)
        wipe_action.triggered.connect(self.wipe_requested.emit)
        menu.addAction(wipe_action)

        menu.addSeparator()
        about_action = QAction(tr("关于", "About", "バージョン情報"), self)
        about_action.triggered.connect(self.about_requested.emit)
        menu.addAction(about_action)
        menu.addSeparator()
        quit_action = QAction(tr("退出", "Quit", "終了"), self)
        quit_action.triggered.connect(self.quit_requested.emit)
        menu.addAction(quit_action)

        return menu

    def _show_context_menu(self, pos: QPoint) -> None:
        """弹出右键菜单。预设列表由外部在弹出前通过 set_profiles 提供。"""
        profiles, active = self._menu_profiles
        self.build_context_menu(profiles, active).exec(pos)

    def set_profiles(self, profiles=None, active: int = 0) -> None:
        """让右键菜单知道有哪些预设、当前挂在哪个上。

        切换预设后会重新调用一次，菜单里的勾选因此始终是最新的。
        """
        self._menu_profiles = (list(profiles or []), int(active or 0))

    # --- 辅助 ---

    def _clamp_to_screen(self, pos: QPoint) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            self.move(pos)
            return
        geom = screen.availableGeometry()
        x = max(geom.left(), min(pos.x(), geom.right() - self.BALL_SIZE))
        y = max(geom.top(), min(pos.y(), geom.bottom() - self.BALL_SIZE))
        self.move(x, y)

    # --- 绘制 ---

    @Property(float)
    def pressScale(self) -> float:
        return self._press_scale

    @pressScale.setter
    def pressScale(self, v: float) -> None:
        self._press_scale = v
        self.update()

    def _set_press_scale(self, v: float) -> None:
        self._press_scale = v
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        if self._press_scale < 1.0:
            cx, cy = self.width() / 2.0, self.height() / 2.0
            painter.translate(cx, cy)
            painter.scale(self._press_scale, self._press_scale)
            painter.translate(-cx, -cy)

        color = self.COLOR_FLASH if self._is_flashing else self.COLOR_NORMAL

        margin = 2
        rect = self.rect().adjusted(margin, margin, -margin, -margin)

        painter.setBrush(QBrush(color))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(rect)

        pen = QPen(self.COLOR_BORDER, 1)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(rect)

        # 始终显示「抽」
        painter.setPen(QColor(255, 255, 255, 240))
        painter.setFont(theme.font(20, bold=True))
        painter.drawText(self.rect(), Qt.AlignCenter, tr("抽", "P", "抽"))

        painter.end()
