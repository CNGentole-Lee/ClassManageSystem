"""OCR 分组逻辑的回归测试（不依赖 rapidocr / 真实图片）。

验证：
  1. 文本行解析成组（组头识别、页眉过滤、多组切分）；
  2. 名单约束匹配：33 人全命中、组归属正确；
  3. 近似名单字错纠正（程怀远→程明远、林予字→林予宁、汪承宇→汪承宏…）；
  4. 识别失败的人保留未分组；
  5. 公示弹窗有「采用/取消」按钮且不设自动关闭定时器。

用法:
    python tools/ocr_check.py
"""

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _HERE)
sys.path.insert(0, _ROOT)

from _encoding import utf8_output  # noqa: E402

utf8_output()

from _settings_isolation import isolate_settings  # noqa: E402

isolate_settings()

from _headless import install as silence_dialogs  # noqa: E402

silence_dialogs()

failures = []


def check(label, ok, detail=""):
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def main() -> int:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)

    from ocr import GroupLine, match_groups, parse_lines
    from ocr.grouping import MIN_SCORE, _similarity
    from ocr.review_dialog import ReviewDialog

    names = ["周子安", "周梓涵", "沈嘉言", "魏嘉诺", "林知夏", "林玄让", "林沐安",
             "林予宁", "程明轩", "程明远", "程子哲", "程语宁", "许明灿", "苏景桐",
             "苏沐妮", "陆知乐", "顾秋妍", "顾思雅", "韩菁蔓", "叶敏怡", "叶舒丽",
             "宋菲", "方嘉棋", "方文杰", "邵樱宁", "唐文远", "姜思雨", "孔思源",
             "贺碧如", "汪清扬", "汪承宏", "汪泽辰", "秦嘉乐"]

    print("\n--- 1. 文本行解析 ---")
    lines = [
        GroupLine("Meme No.", y=100), GroupLine("Date", y=110),
        GroupLine("化学小组：", y=200),
        GroupLine("1组长：程怀远（6人）", y=300),
        GroupLine("组员：汪泽辰.许明灿.苏景桐、林知夏", y=360),
        GroupLine("程子哲.", y=400),
        GroupLine("2组长：林予字", y=600),
        GroupLine("组员：秦嘉乐，魏嘉语、邹樱宁、汪清扬", y=660),
    ]
    groups = parse_lines(lines)
    check("header and watermark filtered", len(groups) == 2, f"groups={len(groups)}")
    check("group lines captured", all(len(g) >= 1 for g in groups))

    print("\n--- 2. 名单约束匹配（近似名）---")
    result = match_groups(groups, names)
    want = {1: ["程明远", "汪泽辰", "许明灿", "苏景桐", "林知夏", "程子哲"],
            2: ["林予宁", "秦嘉乐", "魏嘉诺", "邵樱宁", "汪清扬"]}
    got = {g: [names[i] for i in idx] for g, idx in result.groups.items()}
    # 组内顺序按名单下标排序（实现对齐名单），这里按集合比对成员是否正确。
    same_members = (set(got) == set(want)
                    and all(set(got[g]) == set(want[g]) for g in want))
    check("two groups matched", same_members, str(got))
    # 测试只给了 11 人的文本行，名单 33 人：文本里出现的人必须都匹配，
    # 其余 22 人自然留在未分组（这正是「识别失败保留未分组」的预期）。
    check("all people in the photo were matched",
          not (set(want[1]) | set(want[2])) & set(result.unmatched),
          str(result.unmatched))

    for raw, name in [("程怀远", "程明远"), ("林予字", "林予宁"),
                      ("汪承宇", "汪承宏"), ("叶舒朋", "叶舒丽"),
                      ("顾秋闲", "顾秋妍"), ("邹樱宁", "邵樱宁")]:
        scores = sorted(((_similarity(n, raw), n) for n in names), reverse=True)
        check(f"near-name {raw} -> {name}", scores[0][1] == name,
              f"top={scores[0][1]}:{scores[0][0]:.2f}")

    print("\n--- 2b. 组头优先：近似名不跨组抢占 ---")
    # 回归：样图第1组组长「程怀远」曾被第5组粘连片段「程明轩林玄让」抢走。
    head_lines = [
        GroupLine("1组长：程怀远（6人）", y=100),
        GroupLine("组员：汪泽辰、许明灿", y=160),
        GroupLine("5组长：唐文远", y=300),
        GroupLine("组员：程明轩、林玄让", y=360),
    ]
    head_result = match_groups(parse_lines(head_lines), names)
    by_name = {names[i]: g for g, idxs in head_result.groups.items() for i in idxs}
    # parse_lines 按出现顺序编号（这里两段文本是第1、2组，不是字面 1、5）
    check("group leader stays in own group", by_name.get("程明远") == 1,
          f"程明远 -> {by_name.get('程明远')}")
    check("near-name in body stays in its group", by_name.get("程明轩") == 2,
          f"程明轩 -> {by_name.get('程明轩')}")

    print("\n--- 3. 识别失败保留未分组 ---")
    partial = [["1组长：程怀远", "组员：汪泽辰"], ["2组长：完全不认识的人名"]]
    partial_result = match_groups(partial, names)
    check("unknown name not force-assigned",
          all(names[i] != "完全不认识的人名" for g in partial_result.groups.values()
              for i in g))
    check("unmatched list populated", len(partial_result.unmatched) > 0,
          str(partial_result.unmatched[:5]))
    check("matched people still grouped",
          any(names[i] == "程明远" for g in partial_result.groups.values() for i in g))

    print("\n--- 4. 公示弹窗不自动关 ---")
    dlg = ReviewDialog(result, names)
    buttons = [b.text() for b in dlg.findChildren(__import__("PySide6.QtWidgets", fromlist=["QPushButton"]).QPushButton)]
    check("adopt button present", any("采用" in t or "Adopt" in t for t in buttons),
          str(buttons))
    check("cancel button present", any("取消" in t or "Cancel" in t for t in buttons))
    check("no auto-close timer", dlg.findChildren(__import__("PySide6.QtCore", fromlist=["QTimer"]).QTimer) == [])

    print("\n--- 5. 多页合并：两页组头连续编号 ---")
    from ocr import recognize_many
    from ocr.recognizer import _PAGE_GAP
    check("recognize_many exported", callable(recognize_many))
    page2 = [
        GroupLine("⑤组长：唐文远（7人）", y=280 + _PAGE_GAP),
        GroupLine("组员：秦嘉乐、姜思雨", y=360 + _PAGE_GAP),
        GroupLine("⑥组长：方文杰（6人）", y=700 + _PAGE_GAP),
        GroupLine("组员：宋菲、贺碧如", y=780 + _PAGE_GAP),
    ]
    page1 = [
        GroupLine("化学小组：", y=100),
        GroupLine("①组长：程明远（6人）", y=300),
        GroupLine("组员：汪泽辰、许明灿", y=380),
        GroupLine("②组长：林予宁", y=600),
        GroupLine("组员：苏景桐、林知夏", y=680),
    ]
    multi = match_groups(parse_lines(page1 + page2), names)
    check("two pages yield four consecutive groups",
          set(multi.groups) == {1, 2, 3, 4}, str(sorted(multi.groups)))
    check("page order preserved (group 4 is page 2's last group)",
          "方文杰" in [names[i] for i in multi.groups[4]])

    print("\n--- 6. 手写噪声：乱码标签 + 同音错字 + 名字粘连 ---")
    typo_pool = "嵘崧淼焱鑫曜曦岚霏韬炜铭楷睿彤晗"
    def typo(name, i):
        ch = typo_pool[(sum(map(ord, name)) + i) % len(typo_pool)]
        return name[:1] + ch + name[2:]
    homo = {"嘉": "家", "明": "名", "远": "院", "宁": "凝", "泽": "择", "诺": "若"}
    def homophone(name):
        for a, b in homo.items():
            if a in name:
                return name.replace(a, b, 1)
        return typo(name, 1)
    g1, g2, g3 = names[0:6], names[6:12], names[12:18]
    noisy = [
        GroupLine("化学小组：", y=100), GroupLine("Meme No.", y=110),
        GroupLine(f"①组长：{homophone(g1[0])}（6人）", y=200),
        GroupLine(f"细水：{typo(g1[1], 1)}.{g1[2]}{g1[3]}、{homophone(g1[4])}", y=260),
        GroupLine(g1[5], y=320),
        GroupLine(f"②组长：{typo(g2[0], 1)}", y=500),
        GroupLine(f"黎水：{g2[1]}{g2[2]}，{homophone(g2[3])}.{g2[4]}、{g2[5]}", y=560),
        GroupLine(f"③组长：{homophone(g3[0])}（6人）", y=800),
        GroupLine(f"组水：{typo(g3[1], 1)}、{g3[2]}.{g3[3]}{g3[4]}、{homophone(g3[5])}", y=860),
    ]
    want = {n: gi for gi, g in enumerate((g1, g2, g3), 1) for n in g}
    got = {names[i]: gi for gi, idxs in match_groups(parse_lines(noisy), names).groups.items()
           for i in idxs}
    correct = sum(1 for n, gi in want.items() if got.get(n) == gi)
    wrong = sum(1 for n, gi in got.items() if n in want and want[n] != gi)
    check("handwriting noise: all 18 matched to right group", correct == 18,
          f"{correct}/18, wrong={wrong}")
    check("handwriting noise: zero wrong-group assignment", wrong == 0)

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
