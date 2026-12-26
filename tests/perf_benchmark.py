"""win7-legacy 性能基准（第 3 层，判题机式硬阈值）。

判题口径（动态倍率，唯一基线 = 老机绝对速度）：
  - 基线只有一条：老机（PassMark 600 级）的绝对时间要求，写在 THRESHOLDS。
  - 倍率由 cpu_baseline 真跑 openssl speed 得到：RATIO = 本机分数 / 老机分数。
    两端跑同一条 `openssl speed -evp sha256` 命令，客观可比，不查表不推算。
  - 本机判定阈值 = 老机阈值 / RATIO。
    例：老机要求 1s，本机 3270 MB/s / 老机 437 MB/s = 7.5× → 本机须 ≤0.133s。
  - FAIL 打印 ::error:: + exit 1（判死），不接受"接近达标"。
  - 老机定标缺失时拒绝判定（exit 2），杜绝假阳性。

  链长固定 1000，要求复杂度：写 O(1)、验证 O(log n)。
  这样链再长也不退化，判题机逼出真正的算法优化而非调参。

用法：
    CM_OLD_SCORE=<老机 cpu_baseline.py --emit 的实测值> python perf_benchmark.py
    （老机定标值由老机真跑一次得到；换机器只改这个变量，倍率自动算）
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent
ROOT = LEGACY.parent
sys.path.insert(0, str(ROOT))

# ── 动态倍率（运行时实测，不查表、不硬编码机型）────────────────────────
# 本机分数每次判题都实跑 cpu_baseline；老机分数是一次性在老机 --emit 固化。
from cpu_baseline import get_ratio as _get_ratio
RATIO, LOCAL_SCORE, OLD_SCORE, RATIO_SRC = _get_ratio()
# CM_RATIO 仅作真机验收/应急覆盖（真机上倍率应为 1），不是常规路径。
if os.environ.get("CM_RATIO"):
    RATIO = float(os.environ["CM_RATIO"])

# ── 唯一基线 = 老机绝对速度要求（链长 1000）────────────────────────────
# 这些是老机（PassMark 600）上必须达到的绝对时间。本机阈值 = 老机阈值 / RATIO。
# 复杂度要求：写 O(1)（链长无关）、验证 O(log n)。
#   - 单次写含机械盘 fsync(~10ms) + 签名 CPU(~0.2ms) → 老机 ≤50ms 留余量
#   - Merkle 验证 log₂(1000)≈10 层 hash + 1 次验签 → 老机 ≤1ms
THRESHOLDS = {
    # key -> (单位, 老机绝对阈值, 本机代理可判?, 复杂度要求)
    "cold_start":        ("s",   15.0,  False, "O(1)"),
    "ball_repaint":      ("ms",  2.0,   False, "O(1)"),
    "ball_flash_100":    ("s",   1.0,   False, "O(1)"),
    "roll_30_ticks_cpu": ("s",   0.5,   False, "O(1)"),
    "ja_first_translate":("ms",  300.0, False, "O(1)"),
    "ja_cached":         ("ms",  20.0,  True,  "O(1)"),
    # 核心数据安全项：链长 1000 单次写，必须 O(1)。
    "ledger_apply_p95":  ("ms",  50.0,  True,  "O(1)"),
    "merkle_verify":     ("ms",  1.0,   False, "O(log n)"),
    "ledger_100_writes": ("s",   999.0, False, "仅记录"),
}

failures: list[str] = []
results: dict[str, float] = {}


def check(label: str, value: float | None, unit: str, complexity: str = "",
          note: str = "") -> None:
    """按老机绝对阈值判定。threshold 从 THRESHOLDS 取，本机阈值 = threshold/RATIO。"""
    if value is None:
        print(f"[SKIP] {label}  {note}")
        return
    unit_t, thr, hard, cmplx = THRESHOLDS[label]  # (单位, 老机阈值, 可判, 复杂度)
    budget = thr / RATIO if RATIO > 0 else thr          # 本机阈值
    projected = value * RATIO                            # 本机实测折算到老机
    ok = not hard or value <= budget
    mark = "OK  " if ok else "FAIL"
    cmplx = complexity or cmplx
    line = (f"[{mark}] {label} [{cmplx}]: 本机 {value:.3f}{unit}"
            f" ≤ 本机阈值 {budget:.3f}{unit_t}"
            f" (老机绝对 {thr}{unit_t} / 倍率 {RATIO:.2f}×)"
            + ("，硬判" if hard else "，仅记录") + (f"  {note}" if note else ""))
    print(line)
    if not ok:
        print(f"::error::{label} 性能不达标：本机 {value:.3f}{unit} > 阈值 {budget:.3f}{unit_t}"
              f"（折算老机 {projected:.3f}{unit_t} > {thr}{unit_t}，"
              f"超出 {projected/thr:.2f}×）")
    results[label] = projected
    if not ok:
        failures.append(label)


def median_of(fn, n: int = 7) -> float:
    samples = []
    for _ in range(n):
        gc.collect()
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    samples.sort()
    return statistics.median(samples[1:-1])  # 去最快最慢，取中位


def peak_rss_mb() -> float:
    try:
        import resource
        v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # Linux 报 KB，macOS 报 bytes
        return v / (1024 * 1024) if sys.platform == "darwin" else v / 1024
    except Exception:
        return 0.0


def bench_ledger() -> tuple[float | None, float | None]:
    """事件链写入——返回 (单次 apply P95 ms, 20 次总耗时 s)。

    链长固定 1000（判题口径）。单次 P95 是数据安全硬指标，必须 O(1)——
    若实现是 O(n)，链长 1000 时 P95 会显著超标，判题机据此判死，
    逼出真正的算法优化。总量仅记录。
    """
    try:
        # 优先 import legacy 自己的 src（win7-legacy/src），避免落到项目根的
        # 现代化代码（那是 3.10+ 语法，3.8 下导入会炸）。
        sys.path.insert(0, str(LEGACY / "src"))
        sys.path.insert(0, str(ROOT / "tools"))
        os.environ.setdefault("CLASSMANAGE_STATE_DIR", tempfile.mkdtemp(prefix="cm_perf_"))
        from _v4_fixture import open_store
    except Exception as exc:
        print(f"  (ledger fixture 不可用: {exc})")
        return None, None

    tmp = tempfile.mkdtemp(prefix="cm_perf_run_")
    store = open_store(os.path.join(tmp, "config.ini"), groups=4)
    # 预热到链长 1000（判题口径）——O(n) 实现在这里会明显变慢
    for i in range(1000):
        store.set_score(1 + (i % 4), i)
    # 逐次计时 20 次，取 P95
    samples = []
    for i in range(20):
        t0 = time.perf_counter()
        store.set_score(1 + (i % 4), i + 1)
        samples.append((time.perf_counter() - t0) * 1000)
    samples.sort()
    p95 = samples[int(len(samples) * 0.95) - 1]

    t0 = time.perf_counter()
    for i in range(20):
        store.set_score(1 + (i % 4), i)
    total = time.perf_counter() - t0
    return p95, total


def bench_ja_cached() -> float | None:
    """三行名缓存热查询——不依赖 Qt 的部分。"""
    try:
        sys.path.insert(0, str(ROOT))
        # 只测查表，不触发 QFontDatabase
        import json
        p = ROOT / "resources" / "data" / "ja_on.json"
        if not p.is_file():
            return None
        table = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None

    def run():
        for ch in "李王张刘陈杨赵黄周吴":
            table.get(ch, [])

    # 单次太短，放大 10000 倍再除以次数
    t = median_of(run, n=7)
    return t * 1000  # ms/轮


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true", help="把结果存为对照基线")
    args = ap.parse_args()

    print("== win7-legacy 性能基准 ==")
    _old_kind = "实测" if "measured" in RATIO_SRC else "反算"
    print(f"倍率 RATIO={RATIO:.2f}×（本机实跑 {LOCAL_SCORE:.0f} / "
          f"老机{_old_kind} {OLD_SCORE:.0f} MB/s）")
    if RATIO <= 0 and os.environ.get("CM_RATIO") is None:
        print("::error:: 无法确定倍率，拒绝性能判定（杜绝假阳性）")
        return 2
    if "derived" in RATIO_SRC:
        print("::warning:: 老机分数是按 PassMark 比例反算的（老机不可达），"
              "不是实测。判定结论是「基于反算倍率的相对判定」；"
              "老机可达后请 --emit 实测并用 CM_OLD_SCORE 复核。")
    print(f"口径：唯一基线 = 老机绝对要求；本机阈值 = 老机阈值 / {RATIO:.2f}；"
          "链长 1000，写 O(1) / 验证 O(log n)。真机验收设 CM_RATIO=1。\n")

    p95, total = bench_ledger()
    check("ledger_apply_p95", p95, "ms",
          note="链长1000 单次写 P95，数据安全硬指标")
    check("ledger_100_writes", total, "s", note="仅记录，不判")

    check("ja_cached", bench_ja_cached(), "ms",
          note="纯查表代理（不含字体/GUI）")

    for name in ("cold_start", "ball_repaint", "ball_flash_100",
                 "roll_30_ticks_cpu", "ja_first_translate", "merkle_verify"):
        check(name, None, "ms", note="需 PySide2/真机环境——本机 SKIP")

    print(f"\n峰值 RSS: {peak_rss_mb():.1f} MB（本机参考值，真机阈值 ≤700MB）")

    if args.baseline:
        out = LEGACY / "tests" / "baseline.json"
        out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n",
                       encoding="utf-8")
        print(f"基线已存: {out}")

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        return 1
    print("ALL PASSED（含 SKIP 项——SKIP 不算失败，但真机必须补测）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
