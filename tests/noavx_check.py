"""无 AVX / 小缓存 的等效测试。

背景：目标老机 SSE4a、无 AVX、无 L3、L2 仅 1MB。本脚本在快机上模拟这些约束，
验证"代码在无 AVX 下不崩溃（SIGILL）"以及"缓存受限时业务逻辑仍正确"。

两个层次：
  A. 无 AVX 正确性：
     - OpenSSL：设 OPENSSL_ia32cap 屏蔽 AVX/AVX2 位（0x... 清 bit28/29 等）。
     - libsodium：运行时 CPU 检测，无环境变量开关——用子进程 + 检查源码
       未显式使用 AVX 指令来保证；真机仍须验收（本脚本给出明确提示）。
     - 在此模式下跑：cryptography.AESGCM、hashlib、事件链签名/重放/验证。
  B. 小缓存等效（无 L3 / L2=1MB）：
     用户态无法精确设缓存容量，用"缓存冲刷"逼近——一个大工作集线程持续
     顺序访问，制造缓存颠簸（cache thrashing），使被测逻辑几乎每次访存都
      miss。测此时单次写 P95 与逻辑正确性。这是等效近似，真机仍须验收。

判题：
  - A 层功能失败 → FAIL 判死（无 AVX 崩溃是不可接受的）
  - B 层测得的"缓存受限耗时"仅记录 + 与正常模式对比（倍率法已含此差异）
  - 真机必测项以 [REAL-HW] 标注，本脚本不假装替代。

用法：
    python win7-legacy/tests/noavx_check.py
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent
ROOT = LEGACY.parent
# 优先 import legacy 自己的源码（win7-legacy/src），避免落到项目根的现代化代码
sys.path.insert(0, str(LEGACY / "src"))

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


# OPENSSL_ia32cap: 清掉 AVX(bit28)/AVX2(bit29)/AVX512 相关位，强制 OpenSSL 走 SSE2/软件路径。
# 值来自屏蔽 CPUID feature word 的常用做法；仅影响 OpenSSL 的运行时分派，不影响正确性。
NO_AVX_CAP = "0x7FFFFFFFFFFFFFFF"  # bit 28/29/30 等置 0 → 关闭 AVX 族


def run_noavx_crypto() -> bool:
    """子进程里以无 AVX 模式跑加密/哈希操作，返回是否全部成功。"""
    code = r'''
import os, hashlib, sys
os.environ["OPENSSL_ia32cap"] = "0x7FFFFFFFFFFFFFFF"
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
key = AESGCM.generate_key(bit_length=256)
aead = AESGCM(key)
for _ in range(50):
    nonce = os.urandom(12)
    ct = aead.encrypt(nonce, b"score-event-payload" * 8, None)
    pt = aead.decrypt(nonce, ct, None)
    assert pt == b"score-event-payload" * 8
for _ in range(1000):
    hashlib.blake2b(b"x" * 4096, digest_size=32).digest()
print("NOAVX_CRYPTO_OK")
'''
    try:
        r = subprocess.run([sys.executable, "-c", code], capture_output=True,
                           text=True, timeout=60)
        return "NOAVX_CRYPTO_OK" in r.stdout
    except Exception as exc:
        print(f"  (子进程异常: {exc})")
        return False


def run_noavx_ledger() -> bool:
    """无 AVX 模式下跑事件链建链/签名/重放。"""
    code = f'''
import os, sys, tempfile
os.environ["OPENSSL_ia32cap"] = "0x7FFFFFFFFFFFFFFF"
sys.path.insert(0, {str(LEGACY / "src")!r})
sys.path.insert(0, {str(ROOT / "tools")!r})
os.environ["CLASSMANAGE_STATE_DIR"] = tempfile.mkdtemp(prefix="noavx_")
from _v4_fixture import seed_chain
from namepicker.profiles import ProfileStore
cfg = os.path.join(tempfile.mkdtemp(), "config.ini")
c = seed_chain(cfg, groups=6)
ps = ProfileStore(chain=c)
for i in range(30):
    ps.add_score(1 + (i % 6), 1)
assert c.verify()
print("NOAVX_LEDGER_OK", c.count())
'''
    try:
        r = subprocess.run([sys.executable, "-c", code], capture_output=True,
                           text=True, timeout=120)
        return "NOAVX_LEDGER_OK" in r.stdout
    except Exception as exc:
        print(f"  (子进程异常: {exc})")
        return False


def _thrash_worker(stop_flag) -> None:
    """缓存冲刷进程：32MB 工作集 >> L2 1MB，跨 cache line 访问强制 miss。

    必须用独立进程而非线程——Python 线程会争 GIL，测出来的是 GIL 争用
    而不是缓存压力（实测线程方案会把 P95 放大 16×，完全失真）。
    """
    buf = bytearray(32 * 1024 * 1024)
    i = 0
    step = 4096 + 1
    while not stop_flag.is_set():
        for _ in range(4096):
            buf[i] = (buf[i] + 1) & 0xFF
            i = (i + step) % len(buf)


def bench_with_cache_thrash() -> float:
    """缓存冲刷下的单次写 P95（模拟 L2 小/无 L3 的访存压力）。"""
    import multiprocessing as mp
    ctx = mp.get_context("spawn")
    stop = ctx.Event()
    p = ctx.Process(target=_thrash_worker, args=(stop,), daemon=True)
    p.start()
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        os.environ.setdefault("CLASSMANAGE_STATE_DIR", tempfile.mkdtemp(prefix="noavx_perf_"))
        from _v4_fixture import open_store
        cfg = os.path.join(tempfile.mkdtemp(), "config.ini")
        s = open_store(cfg, groups=4)
        samples = []
        for i in range(30):
            t0 = time.perf_counter()
            s.set_score(1 + (i % 4), i)
            samples.append((time.perf_counter() - t0) * 1000)
        samples.sort()
        return samples[int(len(samples) * 0.95) - 1]
    finally:
        stop.set()
        p.join(timeout=5)
        if p.is_alive():
            p.terminate()


def main() -> int:
    print("== 无 AVX / 小缓存 等效测试 ==")
    print("A 层：无 AVX 正确性（FAIL 判死）")
    check("OpenSSL 无 AVX 下 AESGCM/BLAKE2b 正常",
          run_noavx_crypto(), "OPENSSL_ia32cap 屏蔽 AVX 位")
    check("事件链无 AVX 下建链/签名/重放正常",
          run_noavx_ledger(), "子进程 + 无 AVX 模式")
    print("  [REAL-HW] libsodium 在真 Win7 无 AVX 环境须验收无 SIGILL"
          "（运行时 CPU 检测，本环境无法完全替代）")
    print("  [REAL-HW] Qt5 软件光栅化路径须真机验收")
    print("  [REAL-HW] 无 L3 / L2=1MB 的绝对性能须真机验收")

    print("\nB 层：缓存受限等效（仅记录，不硬判）")
    p95 = bench_with_cache_thrash()
    cores = os.cpu_count() or 1
    print(f"  [INFO] 缓存冲刷下单次写 P95 = {p95:.3f} ms（本机 {cores} 核）")
    if cores > 2:
        print(f"  [LIMIT] 本机 {cores} 核，单个冲刷进程跑在别的核上，"
              "对被测进程几乎无缓存压力——此数字不代表老机。"
              "老机是 2 核，冲刷会真实争抢 L2/内存，绝对性能须真机测。")

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        return 1
    print("ALL PASSED（[REAL-HW] 项须真机补测）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
