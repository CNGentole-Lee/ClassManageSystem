"""win7-legacy 等效测试统一入口（判题机式）。

分层执行：
  第 1 层 static_migration_check  —— 本机可跑，迁移完整性
  第 2 层 logic_equivalence       —— 本机可跑（需先 --record 建立黄金基线）
  第 3 层 perf_benchmark          —— 纯逻辑项本机跑，GUI 项 SKIP 需真机

用法：
    python win7-legacy/tests/run_all.py

判题机风格：任一层失败 → exit 1；超时管控；输出可机器解析。
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

# (脚本名, 超时秒, 是否必须)
# 超时 = 老机预期耗时 × 安全系数，仅用于防挂起；不是性能判定（性能由阈值判）。
# 老机预期 = 本机实测 × 倍率（倍率由 cpu_baseline 真跑 openssl speed 得到）。
# 再乘 ~8-15× 安全系数留足余量。
#
# 注意：perf_benchmark 需要 CM_OLD_SCORE（老机 --emit 实测值）才能判题；
# 缺失时它 exit 2 拒绝判定——这是设计行为，不是故障。
SUITES = [
    ("static_migration_check.py", 30, True),
    ("logic_equivalence.py --verify", 60, True),
    ("noavx_check.py", 180, True),
    ("perf_benchmark.py", 240, True),
]


def run_one(cmd: str, timeout: int) -> tuple[int, float, str]:
    """返回 (退出码, 耗时, 输出)。退出码语义：0=通过，1=判死，2=无法判定。"""
    env = dict(os.environ)
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONUNBUFFERED"] = "1"
    start = time.monotonic()
    try:
        parts = cmd.split()
        script = str(HERE / parts[0])  # 脚本在 tests/ 下，用绝对路径
        proc = subprocess.run(
            [sys.executable, "-u", script, *parts[1:]],
            cwd=ROOT, env=env, capture_output=True, text=True,
            errors="replace", timeout=timeout,
        )
        out = proc.stdout + proc.stderr
        return proc.returncode, time.monotonic() - start, out
    except subprocess.TimeoutExpired:
        return -1, time.monotonic() - start, f"[TIMEOUT] {timeout}s 超时"
    except Exception as exc:
        return -1, time.monotonic() - start, f"[ERROR] {exc}"


def main() -> int:
    print("=" * 64)
    print("win7-legacy 等效测试套件（判题机式）")
    print("=" * 64)
    failed = []
    blocked = []
    for script, timeout, must in SUITES:
        print(f"\n>>> {script}")
        code, elapsed, out = run_one(script, timeout)
        print(out.rstrip())
        if code == 0:
            status = "PASS"
        elif code == 2:
            # 无法判定（如缺老机定标）——不是性能回归，但同样阻塞发布
            status = "NO-VERDICT（无法判定，非性能回归）"
            blocked.append(script)
        elif code == 1:
            status = "FAIL" if must else "SKIP"
            if must:
                failed.append(script)
        else:
            status = "ERROR（超时或异常）"
            failed.append(script)
        print(f"--- {status}  ({elapsed:.1f}s)")

    print("\n" + "=" * 64)
    if failed:
        print(f"FAILED: {failed}")
    if blocked:
        print(f"BLOCKED（无法判定，需补老机定标）: {blocked}")
    if failed or blocked:
        return 1
    print("ALL PASSED（SKIP 项需在真机补测）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
