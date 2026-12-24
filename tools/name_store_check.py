"""names.ini 持久化 + 多格式一次导入的回归测试（全用合成名，不含真实名单）。

验证：
  1. txt / csv / xlsx / xls 都能一次导入；
  2. 导入即写入 names.ini，按字符串标签存多份快照；
  3. 原文件移动/删除后仍能按标签加载，不回退 1-99；
  4. stored 名单与预设绑定、roster_matches_profile 联动正常。

用法:
    python tools/name_store_check.py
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

tmp = tempfile.mkdtemp(prefix="cm_names_store_")
os.environ["CLASSMANAGE_NAMES_INI"] = os.path.join(tmp, "names.ini")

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

    from core import name_sources as NS
    from core import roster_import
    from core.name_engine import NameEngine
    from core.profiles import ProfileStore
    from data import name_store
    from data.ledger import Ledger

    a_names = [f"合成甲{i}" for i in range(1, 9)]
    b_names = [f"合成乙{i}" for i in range(1, 6)]

    txt = os.path.join(tmp, "a.txt")
    with open(txt, "w", encoding="utf-8") as fh:
        fh.write("\n".join(a_names) + "\n")

    csv_path = os.path.join(tmp, "a.csv")
    with open(csv_path, "w", encoding="utf-8-sig") as fh:
        fh.write("序号,姓名,班级\n")
        for i, n in enumerate(a_names, 1):
            fh.write(f"{i},{n},1班\n")

    import openpyxl
    xlsx = os.path.join(tmp, "a.xlsx")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["序号", "姓名"])
    for i, n in enumerate(b_names, 1):
        ws.append([i, n])
    wb.save(xlsx)

    xls = None
    try:
        import xlwt  # 仅测试夹具用；CI 不强制安装
        xls = os.path.join(tmp, "a.xls")
        book = xlwt.Workbook()
        sheet = book.add_sheet("Sheet1")
        sheet.write(0, 0, "姓名")
        for i, n in enumerate(a_names, 1):
            sheet.write(i, 0, n)
        book.save(xls)
    except ImportError:
        pass

    print("\n--- 1. 多格式一次导入 ---")
    check("txt import", roster_import.import_roster(txt) == a_names)
    check("csv import picks the 姓名 column", roster_import.import_roster(csv_path) == a_names)
    check("xlsx import picks the 姓名 column", roster_import.import_roster(xlsx) == b_names)
    if xls:
        check("xls import", roster_import.import_roster(xls) == a_names)
    check("default label strips extension", roster_import.default_label(xlsx) == "a")

    print("\n--- 2. names.ini 多份快照 ---")
    src_a = NS.remember_stored("高二3班", a_names, source=txt)
    src_b = NS.remember_stored("日语班", b_names, source=xlsx)
    entries = name_store.list_entries()
    check("two labelled entries persisted", len(entries) == 2, str([e["label"] for e in entries]))
    check("labels are human-readable, not paths",
          {e["label"] for e in entries} == {"高二3班", "日语班"})
    check("stored source resolves names", NS.source_names(src_a) == a_names)
    engine = NameEngine()
    check("load stored B", NS.load_source(engine, src_b) and engine.get_names() == b_names)

    print("\n--- 3. 源文件消失后不回退 1-99 ---")
    os.remove(txt)
    check("find_by_source recovers snapshot", name_store.find_by_source(txt)["names"] == a_names)
    file_src = NS.remember_file(txt)
    check("old file source falls back to snapshot", NS.source_names(file_src) == a_names)
    check("old file source loads snapshot into engine",
          NS.load_source(engine, file_src) and engine.get_names() == a_names)
    check("stored A still loads after source deleted",
          NS.load_source(engine, src_a) and engine.get_names() == a_names)
    check("names.ini exists on disk", os.path.isfile(os.environ["CLASSMANAGE_NAMES_INI"]))

    print("\n--- 4. 与预设绑定联动 ---")
    ledger = Ledger(os.path.join(tmp, "Data", "ledger.esc"))
    ledger.migrate_from(0, [], [])
    ps = ProfileStore(chain=ledger)
    pid = ps.create("甲班")
    ps.set_rule(pid, 2, len(a_names))
    NS.bind_profile(pid, src_a["id"])
    check("roster_matches_profile accepts stored names",
          NS.roster_matches_profile(pid, a_names) is True)
    check("roster_matches_profile rejects other roster",
          NS.roster_matches_profile(pid, b_names) is False)

    print("\n" + "=" * 60)
    if failures:
        print(f"{len(failures)} FAILED: {failures}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
