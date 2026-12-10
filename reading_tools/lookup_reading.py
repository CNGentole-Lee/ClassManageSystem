"""查一个字/名字在日语三行名里的读音，以及这个结论来自哪张表。

为什么要它：
    resources/data/ja_on.json（13k 字）与 variant.json 是 pull_ja_data.py
    生成的压缩数据（单行、机器专用），不给人读。要核对某个字的读音
    或排查"为什么念这个"，用本工具，不要去 grep 那两个大文件。

用法（在项目根目录运行）::

    python reading_tools/lookup_reading.py 覃
    python reading_tools/lookup_reading.py 覃 乐 賈
    python reading_tools/lookup_reading.py --name 音乐      # 看整名语义判定
    python reading_tools/lookup_reading.py --source 覃      # 显示原始各表条目

输出示例（覃）::

    覃  ->  TAN
      姓氏表 surname_readings.json : (无)
      修正表 name_reading_fixes.json : (无)
      Unihan ja_on.json          : ['TAN', 'EN']   <- 取首位 TAN
      语义桥 reading_bridge.json  : (无)  —— 整名判定时才生效

不修改任何数据；只读。数据与生成说明见 resources/data/SOURCE.json。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DATA = ROOT / "resources" / "data"


def load(name: str) -> dict:
    try:
        return json.loads((DATA / name).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"[FAIL] cannot read {name}: {exc}", file=sys.stderr)
        return {}


def show_char(ch: str, sources: bool) -> None:
    on = load("ja_on.json")
    variants = load("variant.json")
    surnames = load("surname_readings.json")
    fixes = load("name_reading_fixes.json")
    bridge = load("reading_bridge.json")

    chain = [ch] + [v for v in variants.get(ch, []) if v != ch]
    picked = ""
    origin = ""

    # 复刻 ja_name._on_of 的优先级：姓氏表 > 修正表 > Unihan 首候选
    for c in chain:
        vals = on.get(c)
        if not vals:
            continue
        surname = surnames.get(c) or surnames.get(ch)
        fix = fixes.get(c) or fixes.get(ch)
        if surname:
            picked, origin = str(surname), "surname_readings.json"
            break
        if fix and fix in vals:
            picked, origin = str(fix), "name_reading_fixes.json"
            break
        picked, origin = str(vals[0]), "ja_on.json"
        break

    print(f"\n【{ch}】 -> {picked or '(无音读，会回退中文单行)'}"
          f"   [{origin or '未收录'}]")
    if not sources:
        return
    print(f"  异体链 variant.json        : {chain if len(chain) > 1 else '(无)'}")
    print(f"  姓氏表 surname_readings    : {surnames.get(ch, '(无)')}")
    print(f"  修正表 name_reading_fixes  : {fixes.get(ch, '(无)')}")
    print(f"  Unihan ja_on.json          : {on.get(ch, '(无)')}")
    for c in chain[1:]:
        print(f"    异体 {c}                 : {on.get(c, '(无)')}")
    print(f"  语义桥 reading_bridge      : {bridge.get(ch, '(无)')}"
          "   （按整名判定时才覆盖单字结论）")


def show_name(name: str) -> None:
    from namepicker.ja_name import translate, _on_of, _semantic_on

    roma, kana, original = translate(name)
    print(f"\n【{name}】 -> {roma} / {kana} / {original}")
    for ch in name:
        base = _on_of(ch)
        final = _semantic_on(ch, name, base) if base else base
        mark = " <- 语义桥覆盖" if base and final != base else ""
        print(f"  {ch}: 单字={base or '(无)'}  整名={final or '(无)'}{mark}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("chars", nargs="*", help="要查的汉字（可多个）")
    ap.add_argument("--name", help="按整名查（含多音字语义判定）")
    ap.add_argument("--source", action="store_true", help="显示每张表的原始条目")
    args = ap.parse_args()

    if not args.chars and not args.name:
        ap.print_help()
        return 0
    for ch in args.chars:
        show_char(ch, args.source)
    if args.name:
        show_name(args.name)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
