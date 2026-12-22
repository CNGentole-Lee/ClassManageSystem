"""ui —— 界面层：主窗口、积分面板、预设窗口、抽签弹窗、悬浮球、关于窗口、
主题与动画、日语三行渲染、平台窗口辅助。
依赖方向：使用 core / data / infra，不被它们引用。

历史背景：这些模块原来都在 namepicker/ 单包里，按职责拆到四层后，
namepicker/__init__.py 作为兼容外观把旧路径映射到这里。
新代码请直接 `from ui import xxx`。
"""

# 兼容层（namepicker/__init__.py）据此注册旧模块路径。
__all__ = [
    "about_dialog",
    "anim",
    "dialogs",
    "draw_popup",
    "floating_ball",
    "genie",
    "glyph_cache",
    "ja_name",
    "legacy_dialog",
    "macos_window",
    "main_window",
    "points_window",
    "profile_dialog",
    "theme",
    "widgets",
    "win_window",
    "wipe_dialog",
]
