"""name_sources —— 名单来源记忆（Python 侧旁路，不进 C++ 事件链）。

需求背景：
    日语课用另一份名单，老师不想每次重新导入。所以：
      1. 导入过的名单都记住（文件 / 数字范围），主面板一键切换；
      2. 每个预设可绑定一个名单，切预设时自动换名单。

为什么只存"引用"不存名单内容：
    名单可能上万行，复制进 QSettings 既慢又容易和文件不同步。这里只记路径/
    范围，用时现读文件（名字 Engine 已有 load_names_from_file）。

存储（QSettings，走 backup_store 命名空间以兼容测试隔离）::
    name_sources       = [{"id":..., "kind":"file"|"range", "label":..., "value":...}, ...]
    name_source_active = <id>                       # 当前用的名单
    profile_names      = {"<pid>": <source_id>}     # 预设 → 名单绑定

换名单会触发 Engine._set_names（清历史 / 冷却），但**次数在 C++ 事件链里按
预设隔离**，不会串；main.py 的 on_names_loaded 会重新 set_names + restore_stats。
"""

from __future__ import annotations

import os
import uuid
from typing import Any

from . import backup_store

KEY_SOURCES = "name_sources"
KEY_ACTIVE = "name_source_active"
KEY_PROFILE = "profile_names"
MAX_HISTORY = 12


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


def load_source(engine, src: dict) -> bool:
    """把一个 source 真正加载到引擎。返回是否成功。"""
    if not src:
        return False
    if src.get("kind") == "file":
        path = src.get("value", "")
        if not path or not os.path.isfile(path):
            return False
        return bool(engine.load_names_from_file(path))
    if src.get("kind") == "range":
        try:
            a, b = str(src.get("value", "")).split("-", 1)
            engine.generate_number_list(int(a), int(b))
            return True
        except Exception:
            return False
    return False
