"""生成 macOS DMG 的「拖动到应用程序」安装背景图（与 WorkBuddy 安装盘同款布局）。

产物写入 .background/background.png，由 build_dmg.sh 放进 DMG，
再用 Finder 的 background picture + 图标坐标保存进 .DS_Store。

用法：
    python packaging/macos/make_dmg_background.py <output.png>
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP_ICON = os.path.join(ROOT, "packaging", "macos", "app.icns")
FONT_CANDIDATES = (
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/System/Library/Fonts/STHeiti Medium.ttc",
    "/System/Library/Fonts/PingFang.ttc",
)

# 逻辑尺寸（Finder 窗口内容区）；内部按 2x 绘制后降采样，箭头/文字边缘更平滑
W, H = 760, 440
S = 2
APP_CENTER = (152, 190)
APPS_CENTER = (608, 190)
ARROW_START = (262, 205)
ARROW_END = (498, 205)
ARROW_CONTROL = (380, 112)
CAPTION = "将「班级多用教学辅助终端」拖动进「应用程序」文件夹"


def _scaled(point: tuple[float, float]) -> tuple[float, float]:
    return point[0] * S, point[1] * S


def _icns_png(icns: str, work: str) -> str:
    """用系统 iconutil 把 icns 导出成最大的一张 PNG。"""
    iconset = os.path.join(work, os.path.basename(icns) + ".iconset")
    subprocess.check_call(["iconutil", "-c", "iconset", icns, "-o", iconset])
    candidates = [os.path.join(iconset, n) for n in os.listdir(iconset)
                  if n.startswith("icon_") and n.endswith(".png")]
    if not candidates:
        raise RuntimeError(f"no png in iconset: {iconset}")
    return max(candidates, key=lambda p: Image.open(p).size[0] * Image.open(p).size[1])


def _quadratic(p0, p1, p2, t: float) -> tuple[float, float]:
    u = 1.0 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def _draw_arrow(draw: ImageDraw.ImageDraw, mascot: Image.Image):
    p0, p1, p2 = map(_scaled, (ARROW_START, ARROW_CONTROL, ARROW_END))
    pts = [_quadratic(p0, p1, p2, i / 80) for i in range(81)]
    draw.line(pts, fill=(28, 28, 30, 255), width=6 * S, joint="curve")
    ex, ey = p2
    ang = math.atan2(ey - pts[-4][1], ex - pts[-4][0])
    wing = 17.0 * S
    for delta in (2.55, -2.55):
        draw.line([(ex, ey), (ex + wing * math.cos(ang + delta),
                              ey + wing * math.sin(ang + delta))],
                  fill=(28, 28, 30, 255), width=6 * S)
    # 弧顶放小「抽」字圆标，呼应 WorkBuddy 的小猫位置
    mx, my = _quadratic(p0, p1, p2, 0.5)
    badge = mascot.convert("RGBA").resize((48 * S, 48 * S), Image.Resampling.LANCZOS)
    halo = Image.new("RGBA", (60 * S, 60 * S), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse((2 * S, 2 * S, 58 * S, 58 * S), fill=(255, 255, 255, 255))
    halo.alpha_composite(badge, (6 * S, 6 * S))
    return halo, (int(mx - 30 * S), int(my - 30 * S))


def _caption_font(size: int) -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if os.path.isfile(path):
            for index in (1, 0):
                try:
                    return ImageFont.truetype(path, size=size, index=index)
                except OSError:
                    continue
    return ImageFont.load_default()


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python make_dmg_background.py <output.png>", file=sys.stderr)
        return 2
    out = sys.argv[1]
    with tempfile.TemporaryDirectory(prefix="cm_dmg_bg_") as work:
        app_png = _icns_png(APP_ICON, work)
        canvas = Image.new("RGBA", (W * S, H * S), (255, 255, 255, 255))
        # 注意：两边的应用图标和 Applications 文件夹由 Finder 真实渲染（Iloc 定位），
        # 背景图只画箭头、小「抽」字圆标与文案，避免真实图标与底图重影。
        draw = ImageDraw.Draw(canvas)
        halo, pos = _draw_arrow(draw, Image.open(app_png))
        canvas.alpha_composite(halo, pos)
        font = _caption_font(25 * S)
        bbox = draw.textbbox((0, 0), CAPTION, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((W * S - tw) // 2, 352 * S), CAPTION,
                  font=font, fill=(30, 30, 32, 255))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    canvas.convert("RGB").resize((W, H), Image.Resampling.LANCZOS).save(out, "PNG", optimize=True)
    print(f"background written: {out} ({W}x{H})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
