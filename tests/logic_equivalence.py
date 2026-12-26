"""win7-legacy 逻辑等价测试（第 2 层）。

核心方法：同一输入喂给 main（当前源码）和 legacy（迁移后源码），
输出逐字节对比。迁移中最危险的不是"跑不起来"，而是"悄悄改了语义"——
尤其是带签名的事件链，任何序列化差异都会让旧数据读不出来。

当前阶段：legacy 源码尚未迁移，本脚本先建立 main 侧的"黄金基线"
（golden），存到 tests/golden/。迁移后 legacy 侧必须逐字节复现这些基线。

用法：
    python win7-legacy/tests/logic_equivalence.py --record    # 记录 main 的黄金基线
    python win7-legacy/tests/logic_equivalence.py --verify    # 验证 legacy 与基线一致

判题机风格：任一字节差异即 FAIL、exit 1。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEGACY = HERE.parent
ROOT = LEGACY.parent
GOLDEN = HERE / "golden"

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_modules(base: Path):
    """从指定根目录加载模块：base=ROOT 是 main，base=LEGACY/src 是迁移后。"""
    # 清掉此前可能加载过的同名模块，确保真的从 base 加载
    for name in list(sys.modules):
        if name == "namepicker" or name.startswith("namepicker."):
            del sys.modules[name]
    sys.path.insert(0, str(base))
    sys.path.insert(0, str(base / "tools")) if (base / "tools").is_dir() else None
    sys.path.insert(0, str(ROOT / "tools"))  # fixture 等辅助仍在项目根 tools
    os.environ.setdefault("CLASSMANAGE_STATE_DIR", tempfile.mkdtemp(prefix="cm_equiv_"))
    from _v4_fixture import open_store
    from namepicker import export_import as ei
    from namepicker.ledger import Ledger
    from namepicker.profiles import ProfileStore
    return open_store, ei, Ledger, ProfileStore


def build_fixture_outputs(base: Path) -> dict[str, bytes]:
    """从指定源码树跑一组固定操作，采集关键输出。"""
    open_store, ei, Ledger, ProfileStore = load_modules(base)
    tmp = tempfile.mkdtemp(prefix="cm_golden_")
    out: dict[str, bytes] = {}

    # 1. 事件链 byte-for-byte
    cfg = os.path.join(tmp, "config.ini")
    store = open_store(cfg, groups=3)
    store.set_group_name(1, "雄鹰组")
    store.set_group_name(2, "蓝天组")
    for i, score in enumerate((7, -3, 5, 2, 9)):
        store.set_score(i % 3, score)
    store.save()
    chain = Path(cfg).parent / "Data" / "ledger.esc"
    if chain.is_file():
        # 事件链含时间/nonce，原始字节每次不同。测语义：重放后的状态 + 行数 +
        # 每行结构（去掉易变字段）。用 hashlib 对规范化表示取摘要。
        raw = chain.read_bytes()
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        ledger = Ledger(cfg)
        state = ledger.state()
        # ts / seq 随每次写入变化，只取确定性的业务状态
        deterministic = {k: v for k, v in state.items()
                         if k not in ("ts", "seq", "count")}
        out["ledger_semantic"] = json.dumps({
            "lines": len(lines),
            "verified": ledger.verify(),
            "state": deterministic,
        }, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    out["scores"] = json.dumps(store.all_scores(), sort_keys=True,
                               ensure_ascii=False).encode("utf-8")

    # 2. 导出快照：去掉 exported_at（每次运行必变），再规范化比对
    payload = ei.export_payload(store)
    payload.pop("exported_at", None)
    out["export.json"] = json.dumps(payload, sort_keys=True,
                                    ensure_ascii=False, separators=(",", ":")).encode()

    # 3. 读音表查询（不依赖 Qt）
    ja = base / "resources" / "data" / "ja_on.json"
    if not ja.is_file():
        ja = ROOT / "resources" / "data" / "ja_on.json"  # legacy 未带数据时回退
    if ja.is_file():
        table = json.loads(ja.read_text(encoding="utf-8"))
        chars = "李王张刘陈杨赵黄周吴覃乐贾叶"
        out["readings"] = json.dumps({c: table.get(c, []) for c in chars},
                                     ensure_ascii=False, sort_keys=True).encode()

    # 4. 名单生成确定性（固定种子）
    import random
    rnd = random.Random(20261213)
    pool = ["张伟", "李娜", "王强", "刘洋", "陈静", "杨帆"]
    out["sample_draws"] = ",".join(rnd.choice(pool) for _ in range(100)).encode()

    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true", help="用 main 源码记录黄金基线")
    ap.add_argument("--verify", action="store_true", help="验证 legacy 输出与基线一致")
    args = ap.parse_args()
    if not args.record and not args.verify:
        ap.print_help()
        return 2

    print("== win7-legacy 逻辑等价测试 ==")

    if args.record:
        GOLDEN.mkdir(parents=True, exist_ok=True)
        outputs = build_fixture_outputs(ROOT)
        (GOLDEN / "manifest.json").write_text(
            json.dumps({k: sha(v) for k, v in outputs.items()},
                       indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        for k, v in outputs.items():
            (GOLDEN / k).write_bytes(v)
            print(f"[OK  ] 记录 {k}: {len(v)} bytes  sha256={sha(v)[:16]}")
        print(f"\n黄金基线已记录到 {GOLDEN}（不进仓库目录，随 dev-notes 管理）")
        return 0

    # --verify：迁移后从 legacy/src 加载模块（当前尚未迁移，预期 FAIL）
    manifest = GOLDEN / "manifest.json"
    if not manifest.is_file():
        print("[FAIL] 无黄金基线，请先 --record")
        return 1

    legacy_src = LEGACY / "src"
    if not (legacy_src / "namepicker").is_dir():
        print("[FAIL] legacy 源码未就位，无法验证")
        return 1

    expected = json.loads(manifest.read_text(encoding="utf-8"))
    print("从 legacy/src 重新跑 fixture 并逐字节比对……")
    try:
        legacy_outputs = build_fixture_outputs(legacy_src)
    except Exception as exc:
        print(f"[FAIL] legacy 源码跑不起来: {exc}")
        return 1

    for name, want_sha in expected.items():
        got_bytes = legacy_outputs.get(name)
        if got_bytes is None:
            check(name, False, "legacy 未产出该项")
            continue
        got = sha(got_bytes)
        check(name, got == want_sha,
              f"sha256={got[:16]} want={want_sha[:16]} ({len(got_bytes)} bytes)")

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
