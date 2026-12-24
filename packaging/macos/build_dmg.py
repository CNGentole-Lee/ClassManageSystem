"""用 dmgbuild 生成带「拖动到应用程序」背景的 macOS DMG。

不依赖 Finder AppleScript 权限（受限环境/自托管 runner 上经常报 -10004），
直接写 .DS_Store 的 Iloc / icvp / bwsp 记录，效果与 WorkBuddy 安装盘一致。

用法：
    python packaging/macos/build_dmg.py <ClassManageSystem.app> <output.dmg>
"""

from __future__ import annotations

import os
import sys
import tempfile

from dmgbuild import build_dmg

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)
from make_dmg_background import APP_CENTER, APPS_CENTER, main as make_background  # noqa: E402

APP_NAME = "ClassManageSystem.app"


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: python build_dmg.py <ClassManageSystem.app> <output.dmg>",
              file=sys.stderr)
        return 2
    app = os.path.abspath(sys.argv[1])
    out = os.path.abspath(sys.argv[2])
    if os.path.basename(app) != APP_NAME or not os.path.isdir(app):
        print(f"[x] expected a {APP_NAME} bundle: {app}", file=sys.stderr)
        return 1
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cm_dmg_bg_") as work:
        bg = os.path.join(work, "background.png")
        _argv = sys.argv
        sys.argv = ["make_dmg_background.py", bg]
        try:
            rc = make_background()
        finally:
            sys.argv = _argv
        if rc:
            return rc
        settings = {
            "files": [app],
            "symlinks": {"Applications": "/Applications"},
            "background": bg,
            "format": "UDZO",
            "filesystem": "HFS+",
            "default_view": "icon-view",
            "show_toolbar": False,
            "show_status_bar": False,
            "show_tab_view": False,
            "show_pathbar": False,
            "show_sidebar": False,
            "icon_size": 128.0,
            # 与背景图的两个图标中心对齐（760x440 内容区）
            "window_rect": ((120, 80), (880, 520)),
            "icon_locations": {
                APP_NAME: APP_CENTER,
                "Applications": APPS_CENTER,
            },
        }
        build_dmg(out, "ClassManageSystem", settings=settings)
    print(f"DMG ready: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
