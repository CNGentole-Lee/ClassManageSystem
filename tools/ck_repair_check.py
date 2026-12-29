"""Checkpoint 静默自愈回归测试（不加分 O(n) 假死）。

覆盖：
    1. 正常加分后主备 checkpoint 均存在；
    2. 主 checkpoint 损坏时，加分走备份 O(1) 恢复，不触发全链 load()；
    3. 主备都损坏时，state() 有内存态不触发 load()，后台静默重建双份；
    4. 后台修复后主备均可读且 seq 与链一致。

用法（Windows CI 也在跑）：
    python tools/ck_repair_check.py
退出码 0 = 全部通过；77 = native 模块不可用。
"""

from __future__ import annotations

import os
import sys
import tempfile
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)
sys.path.insert(0, _HERE)

from _encoding import utf8_output  # noqa: E402

utf8_output()

from _settings_isolation import isolate_settings  # noqa: E402

isolate_settings()
os.environ.setdefault("CLASSMANAGE_STATE_DIR",
                      tempfile.mkdtemp(prefix="cm_state_"))
import namepicker  # noqa: F401,E402  触发兼容层注册

from namepicker import ledger as L  # noqa: E402
from namepicker import native_bridge as nb  # noqa: E402
from namepicker.profiles import ProfileStore  # noqa: E402

failures = []


def check(label, ok, detail=""):
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def _wait_ck(chain: L.Ledger, timeout: float = 8.0) -> bool:
    """等后台静默修复把主备 ck 都修好（不影响加分线程）。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            d1 = nb.ck_state(chain._ck_path())
            d2 = nb.ck_state(chain._ck_backup_path())
            if d1.get("ok") and d2.get("ok"):
                return True
        except Exception:                          # noqa: BLE001
            pass
        time.sleep(0.1)
    return False


def main() -> int:
    if not nb.available():
        print("[SKIP] native module not available")
        return 77

    tmp = tempfile.mkdtemp(prefix="ck_repair_")
    os.environ["CLASSMANAGE_STATE_DIR"] = os.path.join(tmp, "state")
    cfg = os.path.join(tmp, "config.ini")
    chain = L.Ledger(cfg)

    ps = ProfileStore(chain=chain)
    pid = ps.create("化学课")
    ps.set_rule(pid, 3, 4)
    ps.use(pid)
    check("primary + backup checkpoint created",
          os.path.isfile(chain._ck_path()) and os.path.isfile(chain._ck_backup_path()))

    # 记一次加分，确保当前 ck 与链同步
    ps.add_score(1, 3, pid)
    seq = int(chain.state().get("seq", 0))

    # 监控是否意外触发全链 load()（O(n) 假死源）
    orig_load = chain.load
    loads = [0]

    def counted_load(*a, **kw):
        loads[0] += 1
        return orig_load(*a, **kw)

    chain.load = counted_load

    # 1) 主 ck 损坏：加分应走备份 O(1)，不 load 全链
    with open(chain._ck_path(), "wb") as fh:
        fh.write(b"BROKEN_CHECKPOINT")
    ps.add_score(2, 5, pid)
    check("apply survives corrupted primary ck", int(chain.state().get("seq", 0)) == seq + 1)
    check("no O(n) load() on corrupted primary ck", loads[0] == 0, f"loads={loads[0]}")
    check("primary ck silently restored from backup",
          nb.ck_state(chain._ck_path()).get("ok") is True)

    # 2) 主备都坏：state() 有内存态；后台静默重建双份
    for p in (chain._ck_path(), chain._ck_backup_path()):
        with open(p, "wb") as fh:
            fh.write(b"BROKEN")
    st = chain.state()
    check("state() keeps working with both ck corrupted",
          int(st.get("seq", 0)) == seq + 1)
    check("no O(n) load() on both ck corrupted", loads[0] == 0, f"loads={loads[0]}")
    # 模拟后台静默巡检被触发（实际每次 apply 后自动排入）
    chain._request_ck_repair()
    check("background silently rebuilds both checkpoints", _wait_ck(chain))
    check("rebuilt ck seq matches chain",
          int(nb.ck_state(chain._ck_path()).get("seq", -1)) == int(chain.state().get("seq", 0)))

    print("\n" + ("ALL PASSED" if not failures else f"FAILED: {failures}"))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
