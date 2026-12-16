"""生成 README 用的界面截图（真实渲染，不是手绘示意图）。

用法:
    python tools/make_screenshots.py

产物: docs/images/*.png
    - 直接把真实控件 grab() 成图片，界面改了重跑一次就能同步更新。
    - 窗口都移到屏幕外（-5000,-5000）再截图，不会在你屏幕上闪。
    - 4K 高清：用 QT_SCALE_FACTOR=4 让 Qt 以 4x DPI 矢量重绘，grab() 直接
      产出 4x 像素（offscreen 下也生效，字体锐利，不是插值放大）。
      对比教室现代化白板的颗粒度。可用 SHOT_SCALE 环境变量覆盖。
    - 用临时目录当数据目录，不碰真实的 config.dat / points_log.dat。

为什么不用系统级截屏：
    那样会把你自己的桌面、其它窗口一并拍进去；这里只截本程序的控件。
"""

import os
# 必须在 import PySide6 / 创建 QApplication 之前设好，DPR 才生效。
# offscreen 下同样有效：实测 DPR=4 → grab() 直接得到 4x 像素的锐利图。
os.environ.setdefault("QT_SCALE_FACTOR", os.environ.get("SHOT_SCALE", "4"))

import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "docs", "images")
OFFSCREEN = -5000

# 先把项目根目录加进 sys.path，否则 import namepicker 会失败
sys.path.insert(0, ROOT)
# 截屏脚本不碰真实的隐蔽备份（Windows 注册表 / macOS plist）
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _settings_isolation import isolate_settings  # noqa: E402

isolate_settings()

# V4：组名/分数只存在于事件链的预设里。直接用 ConfigStore(path) 是 0 组，
# 截图会是一片空白卡片；必须用夹具建好默认预设再挂到 ConfigStore。
from _v4_fixture import open_store  # noqa: E402

from PySide6.QtCore import QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter, QPainterPath  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from namepicker import i18n, theme  # noqa: E402
from namepicker.about_dialog import AboutDialog  # noqa: E402
from namepicker.config_store import ConfigStore  # noqa: E402
from namepicker.draw_popup import DrawResultPopup  # noqa: E402
from namepicker.floating_ball import FloatingBall  # noqa: E402
from namepicker.main_window import MainWindow  # noqa: E402
from namepicker.name_engine import NameEngine  # noqa: E402
from namepicker.points_window import PointsWindow, _LogViewerDialog  # noqa: E402
from namepicker.wipe_dialog import WipeDialog  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "docs", "images")
OFFSCREEN = -5000

#: 运行前用 CLASSMANAGE_THEME=light|dark 指定变体；light 输出常规文件名，
#: dark 输出 foo-dark.png（README 里并排展示深浅两套）。
VARIANT = (os.environ.get("CLASSMANAGE_THEME") or "light").lower()
THEME_SUFFIX = "" if VARIANT == "light" else f"-{VARIANT}"
os.environ["CLASSMANAGE_THEME"] = VARIANT

#: 语言变体：CLASSMANAGE_LANG=zh|en|ja（默认 zh），输出 -en / -ja 后缀
LANG = (os.environ.get("CLASSMANAGE_LANG") or "zh").lower()
LANG_SUFFIX = "" if LANG.startswith("zh") else (f"-{LANG[:2]}")
SUFFIX = THEME_SUFFIX + LANG_SUFFIX
os.environ["CLASSMANAGE_LANG"] = LANG
# 日语界面变体默认开启「日语三行名」，否则抽选弹窗截出来只是中文单行，
# 展示不出三行卡（可用显式 CLASSMANAGE_JA=0 关闭）。
if LANG.startswith("ja"):
    os.environ.setdefault("CLASSMANAGE_JA", "1")

SAMPLE_NAMES = ["张伟", "李娜", "王强", "刘洋", "陈静", "杨帆", "赵磊", "黄婷",
                "周涛", "吴敏", "徐鹏", "孙悦", "马超", "朱琳", "胡军", "郭燕"]


def process(app, ms: int = 150) -> None:
    """跑一小段事件循环，让布局与动画推进到稳定状态。"""
    end = time.monotonic() + ms / 1000.0
    while time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)


def save(widget, name: str, scale: int = 1) -> None:
    """Apple 风输出：grab() → 圆角裁切 + 柔和投影 → 4K PNG。

    QT_SCALE_FACTOR=4 下 grab() 直接是 4x 锐利像素；直出方角原图看起来
    "方方的"——这里按 macOS 窗口观感做圆角（≈26pt@4x）+ 四层渐隐投影，
    与 Apple 官网营销图一致。
    """
    pix = widget.grab()
    if scale > 1:
        pix = pix.scaled(pix.width() // scale, pix.height() // scale,
                         Qt.KeepAspectRatio, Qt.SmoothTransformation)
    name = name.replace(".png", f"{SUFFIX}.png")

    img = pix.toImage()
    img.setDevicePixelRatio(1)
    w, h = img.width(), img.height()
    dpr = max(1, int(QGuiApplication.primaryScreen().devicePixelRatio()))
    radius = 26 * dpr            # ≈26pt 圆角
    m = 18 * dpr                 # 投影外边距（物理像素）

    dark = theme.is_dark()
    canvas = QImage(w + 2 * m, h + 2 * m, QImage.Format_ARGB32_Premultiplied)
    canvas.fill(QColor(28, 30, 34) if dark else QColor(246, 247, 249))
    p = QPainter(canvas)
    p.setRenderHint(QPainter.Antialiasing)

    # 柔和投影：四层外扩圆角矩形渐隐（4K 下等效模糊，零 blur 依赖）
    p.setPen(Qt.NoPen)
    for k, alpha in ((6 * dpr, 55), (14 * dpr, 34), (24 * dpr, 16), (36 * dpr, 7)):
        p.setBrush(QColor(0, 0, 0, alpha))
        p.drawRoundedRect(QRectF(m - k, m - k, w + 2 * k, h + 2 * k),
                          radius + k, radius + k)

    # 圆角裁切贴图
    path = QPainterPath()
    path.addRoundedRect(QRectF(m, m, w, h), radius, radius)
    p.setClipPath(path)
    p.drawImage(m, m, img)
    p.setClipping(False)
    p.end()

    path_file = os.path.join(OUT_DIR, name)
    canvas.save(path_file, "PNG")
    print(f"  {name:26} {canvas.width()}x{canvas.height()}  "
          f"{os.path.getsize(path_file) // 1024} KB")


def shot_floating_ball(app) -> None:
    """悬浮球：真实控件渲染 + 一块示意底衬（说明它默认贴在屏幕右侧边缘）。"""
    ball = FloatingBall()
    ball.move(OFFSCREEN, OFFSCREEN)
    ball.show()
    process(app, 300)

    # 4K 高清画法：直接在物理像素坐标上画（坐标/字号都乘 S）。
    # 千万不要同时 setDevicePixelRatio + painter.scale —— 两者叠加会让
    # drawImage 二次缩放，内容被推出画布，得到一张纯白图（踩过坑）。
    lw, lh = 720, 240
    s = int(QGuiApplication.primaryScreen().devicePixelRatio())
    w, h = lw * s, lh * s
    final = QImage(w, h, QImage.Format_ARGB32)
    dark = theme.is_dark()
    final.fill(QColor(28, 30, 34) if dark else QColor(246, 247, 249))
    p = QPainter(final)
    p.setPen(QColor(70, 74, 82) if dark else QColor(206, 210, 216))
    p.drawLine(0, 26 * s, w, 26 * s)                   # 屏幕右边缘
    p.setPen(QColor(226, 230, 236) if dark else QColor(120, 126, 136))
    f = theme.font(13); f.setPixelSize(13 * s); p.setFont(f)
    p.drawText(26 * s, 66 * s, i18n.tr("悬浮球：50×50，默认贴在屏幕右侧边缘",
                                      "Floating ball: 50x50, docked to the right screen edge",
                                      "フローティングボール：50×50、画面右端に常駐"))
    f = theme.font(12); f.setPixelSize(12 * s); p.setFont(f)
    p.setPen(QColor(168, 176, 186) if dark else QColor(140, 146, 156))
    p.drawText(26 * s, 108 * s, i18n.tr("双击 = 抽 1 人", "Double-click = draw one name",
                                       "ダブルクリック = 1 人抽選"))
    p.drawText(26 * s, 138 * s, i18n.tr("右键 = 连抽 2~10 人 · 积分管理 · 打开管理面板",
                                       "Right-click = draw 2-10 · points · open panel",
                                       "右クリック = 連続抽選 2〜10 人 · ポイント · 管理パネル"))
    p.drawText(26 * s, 186 * s, i18n.tr("始终置顶、不抢焦点，可在 PPT 全屏放映时操作",
                                       "Always on top, never steals focus, works over full-screen slides",
                                       "常に最前面・フォーカスを奪わず、PPT 全画面でも操作可"))
    p.setPen(QColor(70, 74, 82) if dark else QColor(206, 210, 216))
    p.drawLine(26 * s, 204 * s, w - 26 * s, 204 * s)

    # ball.grab() 在 DPR=s 下是 s 倍像素；去掉 pixmap 的 DPR 后按物理像素贴。
    ball_img = ball.grab().toImage()
    ball_img.setDevicePixelRatio(1)
    p.drawImage(w - ball_img.width() - 12 * s, (h - ball_img.height()) // 2, ball_img)
    p.end()

    name = f"floating-ball{SUFFIX}.png"
    path = os.path.join(OUT_DIR, name)
    final.save(path, "PNG")
    print(f"  {name:26} {w}x{h}  {os.path.getsize(path) // 1024} KB")
    ball.hide()
    ball.deleteLater()


def scrub_paths(widget) -> None:
    """把控件里显示的临时绝对路径换成文件名。

    README 截图里出现 /var/folders/xxx/cm_shots_yyy/ 这种测试路径没有意义，
    所以把任何 ".../xxx.dat|ini|log" 归一成文件名；仓库绝对路径也一并去掉。
    只改显示文字，不影响任何运行逻辑。
    """
    import re

    from PySide6.QtWidgets import QLabel, QLineEdit

    def clean(text: str) -> str:
        text = text.replace(ROOT + os.sep, "").replace(ROOT, ".")
        # 任意绝对/相对路径 -> 只留文件名（含 .txt 名单路径）
        return re.sub(r"[^\s:：()（）]*[/\\]([^/\\\s:：()（）]+\.(?:dat|ini|log|png|txt))",
                      r"\1", text)

    for label in widget.findChildren(QLabel):
        label.setText(clean(label.text()))
    for edit in widget.findChildren(QLineEdit):
        edit.setText(clean(edit.text()))


LONG_GROUP_NAMES = ["Bartholomew Montgomery-Fitzgerald",
                    "Wolfeschlegelsteinhausenbergerdorff",
                    "Li"]


def shot_long_names(app, tmp: str) -> None:
    """超长组名：卡片按宽度省略，tooltip 保留全名（README 只引用英文版）。"""
    if not LANG.startswith("en"):
        return
    store = open_store(os.path.join(tmp, "long", "config.ini"), groups=6)
    for i, name in enumerate(LONG_GROUP_NAMES, 1):
        store.set_group_name(i, name)
    for group, score in ((1, 14), (2, 5), (3, 4), (4, -2)):
        store.set_score(group, score)
    store.save()

    panel = PointsWindow(store)
    panel.move(OFFSCREEN, OFFSCREEN)
    panel.resize(940, 680)
    panel.show()
    process(app, 500)
    scrub_paths(panel)
    process(app, 100)
    save(panel, "long-names.png")
    panel.close()
    panel.deleteLater()


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    app = QApplication(sys.argv)
    # 与 main.py 一致：语言、字体、调色板、全局样式表，必须在建控件之前
    i18n.set_language(LANG)
    theme.apply(app)
    i18n.translator_for_qt(app, LANG)

    tmp = tempfile.mkdtemp(prefix="cm_shots_")

    # 造一份看起来像真实课堂的数据（临时目录，不影响你的真实数据）
    store = open_store(os.path.join(tmp, "config.ini"), groups=6)
    demo_names = (["第一组", "雄鹰组", "第三组", "飞虎组", "第五组", "第六组"]
                  if LANG.startswith("zh")
                  else ["Group 1", "Eagles", "Group 3", "Tigers", "Group 5", "Group 6"])
    for i, name in enumerate(demo_names, 1):
        store.set_group_name(i, name)
    store.set_score(1, 12, reason="+2")
    store.set_score(2, 8, reason="+3")
    store.set_score(3, 4, reason="+1")
    store.set_score(4, -2, reason="-1")
    store.set_score(1, 14, reason="+2")
    store.set_score(2, 5, reason="撤销 +3")
    store.save()

    names_file = os.path.join(tmp, "names.txt")
    with open(names_file, "w", encoding="utf-8") as f:
        f.write("\n".join(SAMPLE_NAMES))

    print("Generating screenshots:")
    shot_floating_ball(app)

    points = PointsWindow(store)
    points.move(OFFSCREEN, OFFSCREEN)
    points.resize(940, 680)
    points.show()
    process(app, 400)
    scrub_paths(points)
    process(app, 100)
    save(points, "points-panel.png")

    dlg = _LogViewerDialog(store.path, None)
    dlg.move(OFFSCREEN, OFFSCREEN)
    dlg.resize(720, 500)
    dlg.show()
    process(app, 300)
    scrub_paths(dlg)
    process(app, 100)
    save(dlg, "log-viewer.png")
    dlg.close()

    # 管理面板要在构造之后再喂数据，并且要自己接线：
    # 信号是在 main.py 里连的，MainWindow 自身不连接引擎，
    # 不补这几行截图里就是空名单、空历史。
    engine = NameEngine()
    win = MainWindow(engine, app_path="main.py")
    engine.names_loaded.connect(win.on_names_loaded)
    engine.name_drawn.connect(win.on_name_drawn)
    engine.cooldowns_updated.connect(win.on_cooldowns_updated)
    engine.history_cleared.connect(win.on_history_cleared)
    win.move(OFFSCREEN, OFFSCREEN)
    win.resize(1300, 700)   # 加宽，三语下底栏按钮文字都不被截断（日语最长）
    win.showNormal()
    process(app, 300)

    engine.load_names_from_file(names_file)
    process(app, 300)
    for _ in range(7):                      # 造点抽取历史，让冷却/历史有内容
        engine.draw_name()
        process(app, 60)
    process(app, 500)
    scrub_paths(win)                        # 去掉界面里残留的本机绝对路径（如名单 .txt）
    process(app, 100)
    save(win, "main-window.png")

    popup = DrawResultPopup()
    popup.set_name_pool(SAMPLE_NAMES)
    popup.move(OFFSCREEN, OFFSCREEN)
    # 离屏虚拟屏在 QT_SCALE_FACTOR=4 下只有 200×200 逻辑像素，会误触发
    # “小屏缩字号/缩格子/缩弹窗宽度”，把日语三行卡压窄截断；截图时绕过屏幕尺寸适配。
    orig_clamp = DrawResultPopup._clamp_to_screen
    orig_resize = DrawResultPopup._resize_for
    DrawResultPopup._clamp_to_screen = lambda self, cols, cw, ch, fs: (cw, ch, fs)

    def _resize_desktop(self, count: int) -> None:
        rows = (count + self._columns - 1) // self._columns
        width = max(380, self._columns * self._cell_width + 56)
        height = 104 + rows * self._cell_height + 44
        self.setFixedSize(width, height)

    DrawResultPopup._resize_for = _resize_desktop
    try:
        popup.show_results(["张伟", "李娜", "王强", "刘洋", "陈静"])
        process(app, 2600)                  # > ROLL_DURATION_MS(1800) + 揭晓延时
        save(popup, "draw-popup.png", scale=1)
    finally:
        DrawResultPopup._clamp_to_screen = orig_clamp
        DrawResultPopup._resize_for = orig_resize
    popup._on_close()

    # --- 关于窗口（以前没进脚本，README 里一直是旧图）---
    about = AboutDialog()
    about.move(OFFSCREEN, OFFSCREEN)
    about.resize(1040, 760)
    about.show()
    process(app, 600)
    scrub_paths(about)
    process(app, 150)
    save(about, "about-dialog.png")
    about.close()

    # --- 彻底重置（同上）---
    wipe = WipeDialog()
    wipe.move(OFFSCREEN, OFFSCREEN)
    wipe.resize(560, 380)
    wipe.show()
    process(app, 400)
    scrub_paths(wipe)
    process(app, 100)
    save(wipe, "wipe-dialog.png")
    wipe.close()

    # --- 超长名字 + 英文默认组名（README 的 long-names 图）---
    shot_long_names(app, tmp)

    print(f"\nDone, output directory: {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
