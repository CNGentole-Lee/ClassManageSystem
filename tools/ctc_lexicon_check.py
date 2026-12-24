"""名单约束 CTC 解码的纯逻辑回归（不依赖 OCR 模型 / 真实图片）。"""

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


def _logits_for(tokens, vocab=8, steps=12, p_char=0.85, p_blank=0.10):
    """构造每个时间步集中在指定 token 或 blank 的概率矩阵 (1, steps, vocab)。"""
    import numpy as np
    probs = np.full((1, steps, vocab), (1.0 - p_char - p_blank) / (vocab - 2), np.float32)
    probs[:, :, 0] = p_blank
    for t, tok in enumerate(tokens):
        probs[0, t, tok] = p_char
        probs[0, t, 0] = 1.0 - p_char
    return probs


def main() -> int:
    import numpy as np
    from ocr.ctc_lexicon import (
        CtcHit, ctc_logp, disambiguate_with_ctc, rescue_unmatched, scores_from_logits)
    from ocr.grouping import GroupLine, group_bands

    names = ["合成甲一", "合成乙二", "合成丙三"]

    print("\n--- 1. CTC 前向对齐得分 ---")
    # 12 帧依次给出 [1, 2, 3] 的 CTC 对齐（含 blank 间隔），其余候选字符概率极低
    tokens = [1, 1, 0, 2, 2, 0, 3, 3, 1, 2, 3, 0]
    name_ids = [np.array([1, 2, 3], np.int32), np.array([4, 5, 6], np.int32),
                np.array([7, 7, 7], np.int32)]
    lp = ctc_logp(np.log(_logits_for(tokens, vocab=9)), name_ids)
    check("shape matches (windows, names)", lp.shape == (1, 3), str(lp.shape))
    check("aligned name wins CTC logp", int(np.argmax(lp[0])) == 0, str(lp[0]))
    check("logp finite and negative", bool(np.all(np.isfinite(lp))) and bool(np.all(lp < 0)))
    sp = scores_from_logits(_logits_for([4, 4, 5, 5, 6, 6, 4, 5, 6, 4, 5, 6], vocab=9), name_ids)
    check("scores_from_logits accepts probabilities", int(np.argmax(sp[0])) == 1, str(sp[0]))

    print("\n--- 2. 未匹配补救的严格门控 ---")
    expected = {1: 2, 2: 3}
    groups = {1: [0], 2: [1]}
    strong = [
        CtcHit(2, -12.0, 8.0, 2, 0, 0, 100.0, 3.0),
        CtcHit(2, -14.0, 7.0, 2, 0, 1, 102.0, 3.0),
    ]
    check("strong two-pass evidence rescues into deficit group",
          rescue_unmatched(strong, [2], expected, groups, names) == {2: 2})
    check("single pass never rescues",
          rescue_unmatched(strong[:1], [2], expected, groups, names) == {})
    weak = [
        CtcHit(2, -30.0, 8.0, 2, 0, 0, 100.0, 3.0),
        CtcHit(2, -30.0, 8.0, 2, 0, 1, 100.0, 3.0),
    ]
    check("low score never rescues", rescue_unmatched(weak, [2], expected, groups, names) == {})
    narrow = [
        CtcHit(2, -12.0, 1.0, 2, 0, 0, 100.0, 3.0),
        CtcHit(2, -12.0, 1.0, 2, 0, 1, 100.0, 3.0),
    ]
    check("low margin never rescues", rescue_unmatched(narrow, [2], expected, groups, names) == {})
    bad_width = [
        CtcHit(2, -12.0, 8.0, 2, 0, 0, 100.0, 1.0),
        CtcHit(2, -12.0, 8.0, 2, 0, 1, 100.0, 1.0),
    ]
    check("wrong window width never rescues",
          rescue_unmatched(bad_width, [2], expected, groups, names) == {})
    full = {1: 1, 2: 1}
    check("no deficit means no rescue",
          rescue_unmatched(strong, [2], full, {1: [0], 2: [1]}, names) == {})
    tied = strong + [
        CtcHit(2, -12.5, 8.0, 1, 0, 0, 500.0, 3.0),
        CtcHit(2, -13.0, 7.5, 1, 0, 1, 500.0, 3.0),
    ]
    check("ambiguous group evidence is not guessed",
          rescue_unmatched(tied, [2], expected, groups, names) == {})

    print("\n--- 3. 平票消歧：仅唯一强证据组定组 ---")
    check("unique CTC winner settles ambiguous name",
          disambiguate_with_ctc(strong, [2], expected, groups, names) == {2: 2})
    check("two qualified groups keep it ambiguous",
          disambiguate_with_ctc(tied, [2], expected, groups, names) == {})

    print("\n--- 4. 组区间不重叠 ---")
    lines = [
        GroupLine("①组长：合成甲一", y=100),
        GroupLine("组员：合成甲二", y=160),
        GroupLine("②组长：合成乙二", y=400),
        GroupLine("组员：合成丙三", y=460),
    ]
    bands = group_bands(lines)
    ordered = sorted(bands.items(), key=lambda it: it[1][0])
    no_overlap = all(ordered[i][1][1] <= ordered[i + 1][1][0] + 1e-6
                     for i in range(len(ordered) - 1))
    check("two group bands generated", len(bands) == 2, str(bands))
    check("bands are ordered and disjoint", no_overlap, str(bands))

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
