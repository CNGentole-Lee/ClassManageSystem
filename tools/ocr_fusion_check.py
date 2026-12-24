"""多 pass 投票融合的回归测试（纯合成名，不依赖 OCR 模型与 C++ 二进制）。"""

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

failures = []


def check(label, ok, detail=""):
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def main() -> int:
    from ocr import GroupLine, match_groups_fused

    names = ["合成甲一", "合成甲二", "合成乙一", "合成乙二", "合成丙一", "合成丙二"]

    def page(*rows):
        return [GroupLine(t, y=y) for y, t in rows]

    p_ok = page((100, "①组长：合成甲一（2人）"), (160, "组员：合成甲二"),
                (300, "②组长：合成乙一（2人）"), (360, "组员：合成乙二"),
                (500, "③组长：合成丙一（2人）"), (560, "组员：合成丙二"))
    # 第二份增强图里两个名字认错字
    p_typo = page((100, "①组长：合成甲一（2人）"), (160, "组员：合成甲二"),
                  (300, "②组长：合成乙方（2人）"), (360, "组员：合成乙二"),
                  (500, "③组长：合成丙一（2人）"), (560, "组员：合成丙二"))
    # 第三份增强图里另一个名字认错字
    p_typo2 = page((100, "①组长：合成甲一（2人）"), (160, "组员：合成甲三"),
                   (300, "②组长：合成乙一（2人）"), (360, "组员：合成乙二"),
                   (500, "③组长：合成丙一（2人）"), (560, "组员：合成丙二"))

    print("\n--- 1. 多 pass 投票纠正单次错字 ---")
    out = match_groups_fused([[p_ok], [p_typo], [p_typo2]], names)
    got = {names[i]: g for g, idxs in out.groups.items() for i in idxs}
    check("all six names matched after voting", len(got) == 6, str(got))
    check("majority corrects single-pass typo",
          got.get("合成乙一") == 2 and got.get("合成甲二") == 1, str(got))
    check("zero unmatched", out.unmatched == [], str(out.unmatched))
    check("expected group sizes captured", out.expected == {1: 2, 2: 2, 3: 2}, str(out.expected))

    print("\n--- 2. 单 pass 退化为普通匹配 ---")
    single = match_groups_fused([[p_ok]], names)
    check("single pass still matches all", len(single.groups) == 3
          and sum(len(v) for v in single.groups.values()) == 6)

    print("\n--- 3. 一次性误识别不强行采纳 ---")
    junk = page((100, "①组长：完全无关的人名"), (160, "组员：甲乙丙丁"))
    noisy = match_groups_fused([[p_ok], [junk], [junk]], names)
    adopted = {names[i] for idxs in noisy.groups.values() for i in idxs}
    check("unknown names never adopted", "完全无关的人名" not in adopted)

    print("\n--- 4. 跨页圈号保持全局，主干取并集 ---")
    pg1 = page((100, "①组长：合成甲一（2人）"), (160, "组员：合成甲二"),
               (300, "②组长：合成乙一（2人）"), (360, "组员：合成乙二"))
    pg1_b = page((100, "①组长：合成甲一（2人）"), (160, "组员：合成甲二"),
                 (300, "②组长：合成乙方（2人）"), (360, "组员：合成乙二"))
    pg2 = page((100, "③组长：丁一鸣（3人）"), (160, "组员：丁二鸣"),
               (220, "丁三鸣"))
    pg2_b = page((100, "③组长：丁一鸣（3人）"), (160, "组员：丁二鸣"),
                 (220, "丁三鸣"))
    names7 = ["合成甲一", "合成甲二", "合成乙一", "合成乙二",
              "丁一鸣", "丁二鸣", "丁三鸣"]
    multi = match_groups_fused([[pg1, pg2], [pg1_b, pg2_b]], names7)
    check("pages keep distinct global group numbers", sorted(multi.groups) == [1, 2, 3],
          str(sorted(multi.groups)))
    check("expected sizes union across pages", multi.expected == {1: 2, 2: 2, 3: 3},
          str(multi.expected))
    check("no cross-page vote collapse", sum(len(v) for v in multi.groups.values()) >= 6,
          str(multi.groups))
    check("all nine names matched across pages", len(multi.unmatched) == 0,
          str(multi.unmatched))

    print("\n--- 5. 跨组票数打平时不赌一个组 ---")
    tied = match_groups_fused([
        [page((100, "①组长：合成甲一"), (200, "②组长：合成乙一"))],
        [page((100, "①组长：合成甲一"), (200, "②组长：合成乙一"))],
        [page((100, "①组长：合成乙一"), (200, "②组长：合成甲一"))],
        [page((100, "①组长：合成乙一"), (200, "②组长：合成甲一"))],
    ], names)
    check("ambiguous group vote left unmatched", "合成乙一" in tied.unmatched,
          str(tied.groups))

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
