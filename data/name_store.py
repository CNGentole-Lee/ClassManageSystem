"""names.ini —— 导入名单的持久化快照（本地用户数据，不进仓库）。

为什么需要它
    以前只把名单文件路径记在 QSettings 里。老师把花名册挪进别的文件夹、
    换台电脑或清理 U 盘，路径就失效了；启动时既不报错也不说明，直接
    ``generate_number_list(1, 99)`` 静默变成「1-99」，让人一头雾水。

    现在「一次导入」就把名单内容按字符串标签存进 names.ini：
      * 不依赖原文件路径，移动/删除源文件后依然可用（并提示已用内置副本）；
      * 用「高二(3)班」这种看得懂的名字标识，而不是一长串路径；
      * 可存多份名单，和预设绑定、OCR 名单约束匹配共用同一份数据。

位置与隐私
    与 config.ini / config.dat 同目录（遵守只读目录回退规则），绝不写进程序
    安装目录或代码仓库；名单含真实学生姓名，属于本机私有数据。
"""

from __future__ import annotations

import configparser
import datetime
import json
import os
import uuid

INI_FILENAME = "names.ini"


def names_ini_path() -> str:
    """names.ini 的路径：与 config.ini 同目录，只读安装目录自动回退。

    测试可用环境变量 CLASSMANAGE_NAMES_INI 指到临时文件，避免污染真实名单。
    """
    env = os.environ.get("CLASSMANAGE_NAMES_INI")
    if env:
        return env
    from .config_store import resolve_config_path
    return os.path.join(os.path.dirname(resolve_config_path()), INI_FILENAME)


def _read() -> configparser.RawConfigParser:
    cp = configparser.RawConfigParser(interpolation=None)
    cp.optionxform = str                      # 保留 id 大小写
    try:
        cp.read(names_ini_path(), encoding="utf-8")
    except (OSError, configparser.Error):
        pass
    return cp


def _write(cp: configparser.RawConfigParser) -> None:
    path = names_ini_path()
    tmp = path + ".tmp"
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            cp.write(fh)
        os.replace(tmp, path)
    except OSError:
        try:
            if os.path.isfile(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise


def _ids(cp: configparser.RawConfigParser) -> list[str]:
    raw = cp.get("index", "ids", fallback="") if cp.has_section("index") else ""
    return [x.strip() for x in raw.split(",") if x.strip() and cp.has_section("list." + x.strip())]


def list_entries() -> list[dict]:
    """列出所有名单的元信息（不含姓名），按最近导入顺序。"""
    cp = _read()
    out = []
    for lid in _ids(cp):
        sec = "list." + lid
        out.append({
            "id": lid,
            "label": cp.get(sec, "label", fallback=lid),
            "source": cp.get(sec, "source", fallback=""),
            "updated": cp.get(sec, "updated", fallback=""),
            "count": cp.getint(sec, "count", fallback=0),
        })
    return out


def get_entry(lid: str) -> dict | None:
    """读取一份名单（含 names）；不存在或损坏返回 None。"""
    if not lid:
        return None
    cp = _read()
    sec = "list." + lid
    if not cp.has_section(sec):
        return None
    try:
        names = json.loads(cp.get(sec, "names", fallback="[]"))
        if not isinstance(names, list) or not all(isinstance(x, str) for x in names):
            return None
        if not names:
            return None
    except (ValueError, configparser.Error):
        return None
    return {
        "id": lid,
        "label": cp.get(sec, "label", fallback=lid),
        "source": cp.get(sec, "source", fallback=""),
        "updated": cp.get(sec, "updated", fallback=""),
        "count": len(names),
        "names": names,
    }


def save_entry(label: str, names: list[str], source: str = "", lid: str = "") -> dict:
    """新增或更新一份名单快照，返回保存后的条目（含 names）。"""
    names = [str(x).strip() for x in names if str(x).strip()]
    if not names:
        raise ValueError("empty roster")
    cp = _read()
    if not cp.has_section("index"):
        cp.add_section("index")
    label = (label or "").strip() or "未命名名单"
    lid = lid or uuid.uuid4().hex[:12]
    sec = "list." + lid
    if not cp.has_section(sec):
        cp.add_section(sec)
    ids = _ids(cp)
    if lid in ids:
        ids.remove(lid)
    ids.insert(0, lid)
    cp.set("index", "ids", ",".join(ids))
    cp.set(sec, "label", label)
    cp.set(sec, "source", source or "")
    cp.set(sec, "updated", datetime.datetime.now().isoformat(timespec="seconds"))
    cp.set(sec, "count", str(len(names)))
    cp.set(sec, "names", json.dumps(names, ensure_ascii=False))
    _write(cp)
    return {"id": lid, "label": label, "source": source or "",
            "updated": cp.get(sec, "updated"), "count": len(names), "names": names}


def delete_entry(lid: str) -> None:
    cp = _read()
    sec = "list." + lid
    if cp.has_section(sec):
        cp.remove_section(sec)
    if cp.has_section("index"):
        ids = [x for x in _ids(cp) if x != lid]
        cp.set("index", "ids", ",".join(ids))
        if cp.get("index", "active", fallback="") == lid:
            cp.set("index", "active", ids[0] if ids else "")
        _write(cp)


def get_active_id() -> str:
    cp = _read()
    return cp.get("index", "active", fallback="") if cp.has_section("index") else ""


def set_active_id(lid: str) -> None:
    cp = _read()
    if not cp.has_section("index"):
        cp.add_section("index")
    cp.set("index", "active", lid or "")
    _write(cp)


def find_by_source(path: str) -> dict | None:
    """按原始导入路径找回快照（源文件被移动时用来自动恢复）。"""
    if not path:
        return None
    target = os.path.abspath(path)
    for entry in list_entries():
        src = entry.get("source", "")
        if src and os.path.abspath(src) == target:
            return get_entry(entry["id"])
    return None
