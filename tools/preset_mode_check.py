"""预设编辑的回归测试：Q1 名单绑定不丢分组 + Q2 学号模式。

Q1 场景：
    日语预设 25 人（无组）、化学预设 38 人（有组），两者各自绑定名单。
    当前加载的是日语名单时打开「化学」预设并保存 —— 以前窗口和保存
    都取引擎当前名单（25 人），会把化学的 38 人成员表截成 25 人，分组丢失。
    现在窗口按「这个预设绑定的名单」显示/保存；绑定的名单找不到时拒绝保存。

Q2：预设新增「使用学号模式」勾选框 + 人数，保存后绑定 1..N 范围名单。

用法:
    TMPDIR=$PWD/.tmptest python tools/preset_mode_check.py
"""

import os
import sys
import tempfile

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

from PySide6.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)

from namepicker import name_sources as NS  # noqa: E402
from namepicker.ledger import Ledger  # noqa: E402
from namepicker.name_engine import NameEngine  # noqa: E402
from namepicker.profile_dialog import ProfileDialog  # noqa: E402
from namepicker.profiles import ProfileStore  # noqa: E402

failures = []


def check(label, ok, detail=""):
    print(f"[{'OK  ' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)


def _write_roster(directory: str, name: str, names: list[str]) -> str:
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(names) + "\n")
    return path


def _main() -> int:
    tmp = tempfile.mkdtemp(prefix="cm_preset_mode_")
    ledger = Ledger(os.path.join(tmp, "Data", "ledger.esc"))
    ledger.migrate_from(0, [], [])
    ps = ProfileStore(chain=ledger)

    ja_names = [f"日语{i}" for i in range(1, 26)]
    chem_names = [f"化学{i}" for i in range(1, 39)]
    ja_file = _write_roster(tmp, "ja.txt", ja_names)
    chem_file = _write_roster(tmp, "chem.txt", chem_names)
    ja_src = NS.remember_file(ja_file)
    chem_src = NS.remember_file(chem_file)

    p_ja = ps.create("日语")
    ps.set_rule(p_ja, 1, len(ja_names))
    ps.assign_bulk(p_ja, {i: 0 for i in range(len(ja_names))})
    NS.bind_profile(p_ja, ja_src["id"])

    p_chem = ps.create("化学")
    ps.set_rule(p_chem, 6, len(chem_names))
    chem_map = {i: i % 6 + 1 for i in range(len(chem_names))}
    ps.assign_bulk(p_chem, chem_map)
    NS.bind_profile(p_chem, chem_src["id"])
    ps.use(p_chem)

    engine = NameEngine()
    engine.load_names_from_file(ja_file)       # 当前名单是日语 25 人

    print("\n--- Q1: editing a profile uses its own bound roster ---")
    dialog = ProfileDialog(ps, name_supplier=engine.get_names)
    dialog._current_id = p_chem
    dialog._refresh_combo()
    dialog._load_current()

    check("dialog resolves the chemistry roster (38), not current (25)",
          dialog._preset_names() == chem_names,
          f"got {len(dialog._preset_names() or [])} names")
    check("mismatched engine roster is detected",
          NS.roster_matches_profile(p_chem, engine.get_names()) is False)
    check("matching roster is accepted",
          NS.roster_matches_profile(p_chem, chem_names) is True)

    dialog._on_save()
    saved = ps.get(p_chem)
    check("saving while another roster is loaded does not truncate members",
          len(saved["members"]) == len(chem_names),
          f"len={len(saved['members'])}")
    check("chemistry group assignment is preserved",
          saved["members"] == [chem_map[i] for i in range(len(chem_names))],
          str(saved["members"][:10]))

    print("\n--- Q1: missing bound roster refuses to save ---")
    os.rename(chem_file, chem_file + ".moved")
    try:
        dialog._load_current()
        check("missing bound roster resolves to None",
              dialog._preset_names() is None)
        before = ps.get(p_chem)["members"]
        dialog._on_save()
        after = ps.get(p_chem)["members"]
        check("saving with missing bound roster is refused",
              after == before and len(after) == len(chem_names),
              f"len={len(after)}")
    finally:
        os.rename(chem_file + ".moved", chem_file)

    # 绑定记录本身已不在 QSettings 记忆里（例如换电脑后）也不能回落覆盖
    p_stale = ps.create("坏绑定")
    ps.set_rule(p_stale, 2, 4)
    ps.assign_bulk(p_stale, {0: 1, 1: 2, 2: 1, 3: 2})
    NS.bind_profile(p_stale, "no-such-source-id")
    dialog._current_id = p_stale
    dialog._refresh_combo()
    dialog._load_current()
    check("stale binding record resolves to None", dialog._preset_names() is None)
    dialog._on_save()
    check("stale binding refuses to save and keeps members",
          ps.get(p_stale)["members"] == [1, 2, 1, 2],
          str(ps.get(p_stale)["members"]))
    NS.unbind_profile(p_stale)
    ps.delete(p_stale)

    print("\n--- Q1: switching rosters never truncates another profile's groups ---")
    # 场景：预设 A 38 人 6 组（未绑定名单），预设 B 25 人 0 组（绑定名单）。
    # 老师先在 A 激活时导入了 25 人名单，再切到 B、再切回 A 导入 38 人名单。
    # 旧实现里 A 激活时的 sync_roster(25) 会把 A 的成员表截成 25，
    # 之后补回 38 个槽位全为 0，26 号以后全部「未分组」。
    p_a = ps.create("A38")
    ps.set_rule(p_a, 6, len(chem_names))
    a_map = {i: i % 6 + 1 for i in range(len(chem_names))}
    ps.assign_bulk(p_a, a_map)
    p_b = ps.create("B25")
    ps.set_rule(p_b, 0, len(ja_names))
    NS.bind_profile(p_b, ja_src["id"])

    ps.use(p_a)
    engine.load_names_from_file(ja_file)        # A 激活时临时加载 25 人名单
    ps.sync_roster(len(engine.get_names()), p_a)
    check("syncing a shorter roster does not truncate active profile members",
          ps.get(p_a)["members"] == [a_map[i] for i in range(len(chem_names))],
          f"len={len(ps.get(p_a)['members'])}")

    ps.use(p_b)
    ps.sync_roster(len(ja_names), p_b)
    check("switching to 0-group profile keeps A intact",
          ps.get(p_a)["members"] == [a_map[i] for i in range(len(chem_names))])

    ps.use(p_a)
    engine.load_names_from_file(chem_file)      # 切回 A 的正确名单
    ps.sync_roster(len(engine.get_names()), p_a)
    check("group map is complete after switching back",
          ps.get(p_a)["members"] == [a_map[i] for i in range(len(chem_names))])
    member_of = {name: ps.get(p_a)["members"][i]
                 for i, name in enumerate(engine.get_names())}
    check("all 38 names receive a group", all(member_of.values()),
          f"grouped={sum(1 for v in member_of.values() if v)}/{len(member_of)}")
    ps.delete(p_a)
    ps.delete(p_b)
    engine.load_names_from_file(ja_file)        # 恢复后续用例的 25 人名单

    print("\n--- Q2: ID mode checkbox + count ---")
    p_ids = ps.create("学号课")
    dialog._current_id = p_ids
    dialog._refresh_combo()
    dialog._load_current()
    check("ID mode is off by default", dialog._idmode_check.isChecked() is False)
    check("count spin is disabled before checking", dialog._idmode_spin.isEnabled() is False)

    dialog._group_spin.setValue(3)
    dialog._idmode_check.setChecked(True)
    check("count spin becomes enabled after checking", dialog._idmode_spin.isEnabled() is True)
    check("names combo is disabled in ID mode", dialog._names_combo.isEnabled() is False)
    check("checking prefills the current roster size (25)",
          dialog._idmode_spin.value() == 25, str(dialog._idmode_spin.value()))
    dialog._idmode_spin.setValue(33)
    check("preview roster is 1..33", dialog._preset_names() == [str(i) for i in range(1, 34)])

    dialog._on_save()
    bound = NS.profile_source(p_ids)
    src = NS.get_source(bound) if bound else None
    check("ID mode binds a range source", bool(src) and src.get("kind") == "range",
          str(src))
    check("bound range is 1-33", bool(src) and src.get("value") == "1-33", str(src))
    check("saved members are sized 33", len(ps.get(p_ids)["members"]) == 33,
          str(len(ps.get(p_ids)["members"])))
    check("saved preset has 3 groups", ps.get(p_ids)["group_count"] == 3)

    dialog._load_current()
    check("reopening restores the checkbox", dialog._idmode_check.isChecked() is True)
    check("reopening restores the count", dialog._idmode_spin.value() == 33,
          str(dialog._idmode_spin.value()))
    check("reopening disables the names combo", dialog._names_combo.isEnabled() is False)

    loaded = NS.load_source(engine, src)
    check("ID mode source loads into the engine", loaded and len(engine.get_names()) == 33,
          f"count={len(engine.get_names())}")
    check("loaded 1..33 matches the profile",
          NS.roster_matches_profile(p_ids, engine.get_names()) is True)

    dialog._idmode_check.setChecked(False)
    check("unchecking restores the names combo",
          dialog._names_combo.isEnabled() is True and dialog._idmode_spin.isEnabled() is False)
    check("unchecking resets the binding selection to none",
          dialog._names_combo.currentData() == "")
    engine.load_names_from_file(ja_file)
    dialog._rebuild_rows()
    check("unchecking follows the current roster again",
          dialog._preset_names() == ja_names,
          str(len(dialog._preset_names() or [])))

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(_main())
