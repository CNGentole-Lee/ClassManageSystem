"""一次导入名单：TXT / CSV / XLSX / XLS → 纯名字列表。

老师手里的花名册常常是 Excel 表格，以前得先另存为 UTF-8 txt、一行一个名字
才能导入。现在直接选原文件即可，导入后由 names.ini 持久化，不再依赖原路径。

依赖均为非 GPL 成熟库：openpyxl（MIT，xlsx）、xlrd（BSD-2，xls）。
"""

from __future__ import annotations

import csv
import os

#: 常见表头：出现这些词的整行跳过；若某列标题命中，则优先取该列作为姓名列
_HEADER_WORDS = ("姓名", "名字", "学生", "name", "student")
_SEQ_WORDS = ("序号", "编号", "学号", "no", "id", "#")


class RosterImportError(ValueError):
    """名单文件读不了或没有名字。"""


def _is_header_cell(text: str) -> bool:
    t = text.strip().lower()
    return any(w in t for w in _HEADER_WORDS) or any(w == t for w in _SEQ_WORDS)


def _clean_rows(rows: list[list[str]]) -> list[str]:
    """从二维表格里抽出姓名列，跳过表头/注释/空行。"""
    if not rows:
        return []
    # 先在前 6 行里找「姓名」列；找到后按该列取值（兼容「序号|姓名|班级」）
    name_col: int | None = None
    for row in rows[:6]:
        for col, cell in enumerate(row):
            v = str(cell or "").strip().lower()
            if any(w in v for w in _HEADER_WORDS):
                name_col = col
                break
        if name_col is not None:
            break

    names: list[str] = []
    for row in rows:
        cell = ""
        if name_col is not None:
            if name_col < len(row):
                cell = str(row[name_col] or "")
        else:
            for c in row:
                v = str(c or "").strip()
                if v:
                    cell = v
                    break
        v = cell.strip()
        if not v or v.startswith("#"):
            continue
        if len(names) == 0 and _is_header_cell(v):
            continue
        # 纯数字序号行（没有姓名列时）不当名字
        if name_col is None and v.isdigit() and len(names) == 0:
            continue
        names.append(v)
    return names


def _from_text(path: str, delimiter: str = "") -> list[str]:
    for enc in ("utf-8-sig", "gb18030"):
        try:
            if delimiter:
                with open(path, "r", encoding=enc, newline="") as fh:
                    return _clean_rows([list(r) for r in csv.reader(fh, delimiter=delimiter)])
            with open(path, "r", encoding=enc) as fh:
                return _clean_rows([[line] for line in fh])
        except UnicodeDecodeError:
            continue
        except (OSError, csv.Error) as exc:
            raise RosterImportError(str(exc)) from exc
    raise RosterImportError("无法识别文本编码（需要 UTF-8 或 GB18030）")


def _from_xlsx(path: str) -> list[str]:
    try:
        import openpyxl
    except ImportError as exc:
        raise RosterImportError("缺少 openpyxl，无法读取 .xlsx") from exc
    try:
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            ws = wb.worksheets[0]
            rows = [["" if c is None else str(c) for c in row]
                    for row in ws.iter_rows(values_only=True)]
        finally:
            wb.close()
    except Exception as exc:                              # noqa: BLE001
        raise RosterImportError(f"读取 xlsx 失败: {exc}") from exc
    return _clean_rows(rows)


def _from_xls(path: str) -> list[str]:
    try:
        import xlrd
    except ImportError as exc:
        raise RosterImportError("缺少 xlrd，无法读取 .xls") from exc
    try:
        book = xlrd.open_workbook(path)
        sheet = book.sheet_by_index(0)
        rows = [[str(sheet.cell_value(r, c)) for c in range(sheet.ncols)]
                for r in range(sheet.nrows)]
    except Exception as exc:                              # noqa: BLE001
        raise RosterImportError(f"读取 xls 失败: {exc}") from exc
    return _clean_rows(rows)


def import_roster(path: str) -> list[str]:
    """读取 TXT / CSV / XLSX / XLS，返回姓名列表；失败抛 RosterImportError。"""
    if not path or not os.path.isfile(path):
        raise RosterImportError("文件不存在")
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm"):
        names = _from_xlsx(path)
    elif ext == ".xls":
        names = _from_xls(path)
    elif ext == ".csv":
        names = _from_text(path, delimiter=",")
    else:
        names = _from_text(path)
    if not names:
        raise RosterImportError("文件里没有找到名字")
    return names


def default_label(path: str) -> str:
    """用文件名（去扩展名）作为默认名单标签。"""
    return os.path.splitext(os.path.basename(path or ""))[0].strip()
