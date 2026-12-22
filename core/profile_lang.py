"""profile_lang —— 每个预设的界面语言（Python 侧旁路，不进 C++ 事件链）。

为什么旁路：
    预设的名字 / 分组 / 分数 / 抽取次数都由原生事件链签名，加字段要重编两平台
    C++ 二进制并同步 native_manifest。语言只是**渲染层**属性（决定三行名与
    界面文案），没有安全意义，放 QSettings 足够，且切预设即时生效。

存储格式：QSettings["profile_langs"] = {"<pid>": "zh"|"en"|"ja"}
    没记录的预设 = 跟随全局界面语言（i18n.language()）。

与 ja_mode 的分工：
    profile_lang 决定「这个预设的语言是什么」；
    ja_mode.sync_for_profile 负责把它翻译成「要不要开三行名」。
"""

from __future__ import annotations

from namepicker import backup_store
from namepicker import i18n

KEY = "profile_langs"


def _settings():
    """走 backup_store 的 org/app，测试隔离才会生效。"""
    try:
        from PySide6.QtCore import QSettings
        return QSettings(backup_store.ORG_NAME, backup_store.APP_NAME)
    except Exception:
        return None


def all_langs() -> dict[str, str]:
    s = _settings()
    if s is None:
        return {}
    try:
        raw = s.value(KEY, {})
        if isinstance(raw, dict):
            return {str(k): i18n.normalize(v) for k, v in raw.items()}
    except Exception:
        pass
    return {}


def get_lang(pid: int | None) -> str:
    """预设语言；没设过返回空串（= 跟随全局）。"""
    if not pid:
        return ""
    return all_langs().get(str(int(pid)), "")


def effective_lang(pid: int | None) -> str:
    """这个预设实际用的语言：显式设置 > 全局界面语言。"""
    return get_lang(pid) or i18n.language()


def set_lang(pid: int, lang: str) -> None:
    """设置预设语言；lang 为空 = 删除该预设的记录（回到跟随全局）。"""
    s = _settings()
    if s is None or not pid:
        return
    data = all_langs()
    code = i18n.normalize(lang) if lang else ""
    if code:
        data[str(int(pid))] = code
    else:
        data.pop(str(int(pid)), None)
    try:
        s.setValue(KEY, data)
        s.sync()
    except Exception:
        pass


def remove_lang(pid: int) -> None:
    set_lang(pid, "")
