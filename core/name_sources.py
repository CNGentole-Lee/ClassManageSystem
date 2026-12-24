"""name_sources —— 名单来源记忆（Python 侧旁路，不进 C++ 事件链）。

需求背景：
    日语课用另一份名单，老师不想每次重新导入。所以：
      1. 导入过的名单都记住（文件 / 数字范围），主面板一键切换；
      2. 每个预设可绑定一个名单，切预设时自动换名单。

为什么只存"引用"不存名单内容：
    名单可能上万行，复制进 QSettings 既慢又容易和文件不同步。这里只记路径/
    范围，用时现读文件（名字 Engine 已有 load_names_from_file）。

存储（QSettings，走 backup_store 命名空间以兼容测试隔离）::
    name_sources       = [{"id":..., "kind":"file"|"range"|"stored", "label":..., "value":...}, ...]
    name_source_active = <id>                       # 当前用的名单
    profile_names      = {"<pid>": <source_id>}     # 预设 → 名单绑定

``stored`` 是导入后写进 names.ini 的持久快照（value = names.ini 里的条目 id）：
即使原文件被移动/删除也能加载，老师看到的标签也是「高二(3)班」这类可读名字。

换名单会触发 Engine._set_names（清历史 / 冷却），但**次数在 C++ 事件链里按
预设隔离**，不会串；main.py 的 on_names_loaded 会重新 set_names + restore_stats。
"""

from __future__ import annotations

import os
import uuid
from typing import Any

from namepicker import backup_store

KEY_SOURCES = "name_sources"
KEY_ACTIVE = "name_source_active"
KEY_PROFILE = "profile_names"
MAX_HISTORY = 30


def _settings():
    try:
        from PySide6.QtCore import QSettings
        return QSettings(backup_store.ORG_NAME, backup_store.APP_NAME)
    except Exception:
        return None


def _sources() -> list[dict]:
    s = _settings()
    if s is None:
        return []
    try:
        raw = s.value(KEY_SOURCES, [])
        if isinstance(raw, list):
            return [dict(x) for x in raw if isinstance(x, dict)]
    except Exception:
        pass
    return []


def _save_sources(sources: list[dict]) -> None:
    s = _settings()
    if s is None:
        return
    try:
        s.setValue(KEY_SOURCES, sources[:MAX_HISTORY])
        s.sync()
    except Exception:
        pass


def all_sources() -> list[dict]:
    """所有记住的名单，最近用的排前面。"""
    return _sources()


def remember_file(filepath: str) -> dict:
    """记住一个文件名单（已存在则提到最前），返回 source 字典。"""
    path = os.path.abspath(filepath)
    sources = _sources()
    for src in sources:
        if src.get("kind") == "file" and os.path.abspath(src.get("value", "")) == path:
            sources.remove(src)
            src["label"] = os.path.basename(path)
            sources.insert(0, src)
            _save_sources(sources)
            return src
    src = {"id": uuid.uuid4().hex[:12], "kind": "file",
           "label": os.path.basename(path), "value": path}
    sources.insert(0, src)
    _save_sources(sources)
    return src


def remember_stored(label: str, names: list[str], source: str = "",
                    lid: str = "") -> dict:
    """把导入的名单存进 names.ini 并登记为可切换的来源，返回 source 字典。"""
    from data import name_store
    entry = name_store.save_entry(label, names, source=source, lid=lid)
    sid = "st:" + entry["id"]
    sources = _sources()
    sources = [s for s in sources if s.get("id") != sid]
    src = {"id": sid, "kind": "stored",
           "label": entry["label"], "value": entry["id"]}
    sources.insert(0, src)
    _save_sources(sources)
    return src


def remember_range(start: int, end: int) -> dict:
    """记住一个数字范围名单。"""
    label = f"{start}-{end}"
    sources = _sources()
    for src in sources:
        if src.get("kind") == "range" and src.get("value") == label:
            sources.remove(src)
            sources.insert(0, src)
            _save_sources(sources)
            return src
    src = {"id": uuid.uuid4().hex[:12], "kind": "range",
           "label": label, "value": label}
    sources.insert(0, src)
    _save_sources(sources)
    return src


def get_source(sid: str) -> dict | None:
    for src in _sources():
        if src.get("id") == sid:
            return src
    return None


def active_source_id() -> str:
    s = _settings()
    if s is None:
        return ""
    try:
        return str(s.value(KEY_ACTIVE, "") or "")
    except Exception:
        return ""


def set_active_source(sid: str) -> None:
    s = _settings()
    if s is None:
        return
    try:
        s.setValue(KEY_ACTIVE, sid)
        s.sync()
    except Exception:
        pass


def profile_source(pid: int) -> str:
    """预设绑定的名单 id；空 = 没绑（用当前名单）。"""
    if not pid:
        return ""
    s = _settings()
    if s is None:
        return ""
    try:
        raw = s.value(KEY_PROFILE, {}) or {}
        return str(raw.get(str(int(pid)), "")) if isinstance(raw, dict) else ""
    except Exception:
        return ""


def bind_profile(pid: int, sid: str) -> None:
    """把预设绑到某个名单；sid 为空 = 取消绑定。"""
    if not pid:
        return
    s = _settings()
    if s is None:
        return
    try:
        raw = s.value(KEY_PROFILE, {}) or {}
        data = dict(raw) if isinstance(raw, dict) else {}
        if sid:
            data[str(int(pid))] = sid
        else:
            data.pop(str(int(pid)), None)
        s.setValue(KEY_PROFILE, data)
        s.sync()
    except Exception:
        pass


def unbind_profile(pid: int) -> None:
    bind_profile(pid, "")


def source_names(src: dict | None) -> list[str] | None:
    """只读解析一个 source 对应的名单；取不到返回 None（不改动引擎）。

    供预设窗口按「这个预设绑定的名单」显示并保存分组：
    以前窗口永远拿引擎当前名单，绑定了别的名单的预设一保存就会被截断。
    """
    if not src:
        return None
    kind = src.get("kind")
    if kind == "stored":
        from data import name_store
        entry = name_store.get_entry(str(src.get("value", "")))
        return entry["names"] if entry else None
    if kind == "file":
        path = src.get("value", "")
        if path and os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    return [line.strip() for line in fh
                            if line.strip() and not line.strip().startswith("#")]
            except OSError:
                return None
        # 原文件被移动/删除：自动回落到 names.ini 里同一路径的快照
        from data import name_store
        entry = name_store.find_by_source(path)
        return entry["names"] if entry else None
    if kind == "range":
        try:
            a, b = str(src.get("value", "")).split("-", 1)
            start, end = int(a), int(b)
            if start > end:
                start, end = end, start
            return [str(i) for i in range(start, end + 1)]
        except Exception:
            return None
    return None


def id_mode_count(src: dict | None) -> int:
    """若 source 是学号模式的 1-N 范围，返回 N；否则返回 0。"""
    if not src or src.get("kind") != "range":
        return 0
    value = str(src.get("value", ""))
    if not value.startswith("1-"):
        return 0
    try:
        count = int(value[2:])
    except ValueError:
        return 0
    return count if count >= 1 else 0


def remember_ids(count: int) -> dict:
    """学号模式：记住 1..count 的纯数字名单（复用范围名单存储）。"""
    return remember_range(1, max(1, int(count)))


def roster_matches_profile(pid: int, current: list[str]) -> bool:
    """引擎当前名单是否就是该预设绑定的那一份。

    未绑定 → True（语义是「沿用当前名单」）；
    已绑定但来源缺失 / 文件读不到 / 内容对不上 → False。
    调用方据此避免拿另一份名单去 resize 预设的成员表 —— 那会把分组截断丢失。
    """
    if not pid:
        return True
    bound = profile_source(pid)
    if not bound:
        return True
    src = get_source(bound)
    names = source_names(src) if src else None
    if names is None:
        return False
    return list(names) == list(current)


def load_source(engine, src: dict) -> bool:
    """把一个 source 真正加载到引擎。返回是否成功。"""
    if not src:
        return False
    if src.get("kind") == "stored":
        from data import name_store
        entry = name_store.get_entry(str(src.get("value", "")))
        return bool(entry and engine.load_names(entry["names"]))
    if src.get("kind") == "file":
        path = src.get("value", "")
        if path and os.path.isfile(path):
            return bool(engine.load_names_from_file(path))
        from data import name_store
        entry = name_store.find_by_source(path)
        return bool(entry and engine.load_names(entry["names"]))
    if src.get("kind") == "range":
        try:
            a, b = str(src.get("value", "")).split("-", 1)
            engine.generate_number_list(int(a), int(b))
            return True
        except Exception:
            return False
    return False
