"""构建期字体子集化：把 16MB Noto CJK 字体裁到实际需要的字符。

用法（需先 pip install fonttools）：
    python win7-legacy/tools/subset_cjk_font.py

输入：  win7-legacy/src/resources/fonts/NotoSansCJKjp-Regular.otf（16MB）
输出：  win7-legacy/src/resources/fonts/NotoSansCJKjp-subset.otf（预期 300KB-1.5MB）

字符集 = 姓氏表 ∪ 读音修正表用字 ∪ 平假名/片假名 ∪ ASCII。
缺字运行时回退系统字体（ja_name.jpfamily 已含回退链），故子集化不丢功能。

本脚本只在构建期运行，fonttools 不进 runtime requirements。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent
SRC = LEGACY / "src"
FONTS = SRC / "resources" / "fonts"
DATA = SRC / "resources" / "data"

IN_FONT = FONTS / "NotoSansCJKjp-Regular.otf"
OUT_FONT = FONTS / "NotoSansCJKjp-subset.otf"


def collect_chars() -> set[str]:
    """收集需要保留的字符。"""
    chars: set[str] = set(chr(c) for c in range(0x20, 0x7F))  # ASCII 可打印

    # 平假名 / 片假名全部
    for lo, hi in ((0x3040, 0x309F), (0x30A0, 0x30FF)):
        chars.update(chr(c) for c in range(lo, hi + 1))

    # 读音表 JSON 里的所有键与值中的汉字
    for name in ("ja_on.json", "variant.json", "surname_readings.json",
                 "name_reading_fixes.json", "reading_bridge.json"):
        p = DATA / name
        if not p.is_file():
            continue
        try:
            obj = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        text = json.dumps(obj, ensure_ascii=False)
        chars.update(c for c in text if ord(c) > 0x7F)

    return chars


def main() -> int:
    try:
        from fontTools import subset
        from fontTools.ttLib import TTFont
    except ImportError:
        print("[ERROR] 需要 fonttools：pip install fonttools", file=sys.stderr)
        return 2

    if not IN_FONT.is_file():
        print(f"[ERROR] 字体不存在：{IN_FONT}", file=sys.stderr)
        return 1

    chars = collect_chars()
    print(f"保留字符数：{len(chars)}")

    font = TTFont(str(IN_FONT))
    options = subset.Options()
    options.desubroutinize = True
    sub = subset.Subsetter(options=options)
    sub.populate(text="".join(chars))
    sub.subset(font)
    font.save(str(OUT_FONT))

    in_kb = IN_FONT.stat().st_size // 1024
    out_kb = OUT_FONT.stat().st_size // 1024
    print(f"[OK] {in_kb} KB → {out_kb} KB（降 {100 * (1 - out_kb / in_kb):.1f}%）")
    print(f"输出：{OUT_FONT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
