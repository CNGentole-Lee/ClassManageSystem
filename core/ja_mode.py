"""ja_mode —— 日语三行名模式的开关（方案 C：独立开关，不进事件链）。

为什么不进事件链 / 预设：
    V4 的预设与事件链由 C++ 侧签名，字段一旦加进去就要重编两平台二进制并同步
    native_manifest（历史上踩过坑）。日语模式只是**渲染层**的显示开关——链里照旧
    只存中文下标，三行是揭晓那一刻派生的，没有任何数据需要落链。所以这里用
    轻量开关：QSettings 持久化 + 环境变量覆盖，切换立即生效、无需重启。

优先级（高 -> 低）::

    CLASSMANAGE_JA=1 / 0   环境变量（CI、截图脚本、临时调试用）
    QSettings  ja_mode     用户在菜单里勾选的持久化值
    默认                    关

与预设的联动见 :func:`sync_for_profile` —— 预设名带「日语 / 日文 / ja」标记时
自动打开，切到别的预设时恢复成用户自己的开关值。这样老师不需要记两个开关。
"""

from __future__ import annotations

import os

#: QSettings 里的键名（与界面语言同一个 organization/app，落在同一份 plist）
SETTINGS_KEY = "ja_mode"

#: 预设名里出现这些片段就视为「日语课预设」，切换到它时自动开三行名。
#: 只认整词或常见后缀，避免「日本史」这类课被误判。
_PROFILE_HINTS = ("日语", "日文", "日語", " japanese", "japanese", "ja课", "ja 课")

#: 进程内的「预设联动」覆盖层：sync_for_profile() 写入，enabled() 读取。
#: None = 还没同步过（让用户开关说话）；布尔值 = 预设联动给出的结论。
#: 日语课预设的「自动开」只存在这里，不写回 QSettings —— 老师切到别的预设
#: 时开关不会被永久改掉。
_profile_override: bool | None = None


def _from_env() -> bool | None:
    raw = os.environ.get("CLASSMANAGE_JA")
    if raw is None:
        return None
    return raw.strip() == "1"


def _settings():
    """拿 QSettings；Qt 不可用（tools/ 下的脚本）时返回 None。

    org / app 必须走 backup_store 的同名变量，而不是写死 "YourOrg" —— 测试用
    _settings_isolation 把它们换成测试专用命名空间，写死就会读到/写进用户的
    真实 plist（表现为「测试里日语模式莫名开着」或「测试污染用户设置」）。
    """
    try:
        from PySide6.QtCore import QSettings
        from namepicker import backup_store
    except Exception:
        return None
    try:
        return QSettings(backup_store.ORG_NAME, backup_store.APP_NAME)
    except Exception:
        return None


def _user_enabled() -> bool:
    """只读用户自己的开关（QSettings），不受预设联动覆盖层影响。"""
    s = _settings()
    if s is None:
        return False
    try:
        return str(s.value(SETTINGS_KEY, "0")).strip() in ("1", "true", "True")
    except Exception:
        return False


def enabled() -> bool:
    """当前是否显示日语三行名。

    优先级：环境变量 > 预设联动覆盖层（sync_for_profile 写入） > 用户 QSettings。
    覆盖层存在的原因：日语课预设的「自动开」只是本进程内的结论，不该写回
    QSettings（否则老师切到别的预设时开关会被永久改掉），但 draw_popup 每次
    重建卡片都直接问 enabled()，必须能从这里读到联动结果。
    """
    env = _from_env()
    if env is not None:
        return env
    if _profile_override is not None:
        return _profile_override
    return _user_enabled()


def set_enabled(value: bool) -> None:
    """写入用户开关（环境变量优先级更高，所以这里只管持久化）。

    手动改开关后清掉联动覆盖层：老师刚点了「关」，日语课预设不该马上又把它
    自动打开。
    """
    global _profile_override
    _profile_override = None
    s = _settings()
    if s is None:
        return
    try:
        s.setValue(SETTINGS_KEY, "1" if value else "0")
        s.sync()
    except Exception:
        pass


def profile_wants_ja(profile: dict | None) -> bool:
    """这个预设是不是日语课预设（按名字判断）。"""
    if not profile:
        return False
    name = str(profile.get("name", "") or "").strip().lower()
    if not name:
        return False
    return any(h in name for h in _PROFILE_HINTS)


def sync_for_profile(profile: dict | None) -> bool:
    """切预设时调用：按预设语言决定要不要开三行名。

    优先级：环境变量 > 预设语言（profile_lang，显式设置）> 预设名关键词
    （旧行为兼容）> 用户自己的开关。

    结果写进进程内覆盖层，draw_popup 调 enabled() 时就能读到联动结论。
    """
    global _profile_override
    env = _from_env()
    if env is not None:
        _profile_override = None         # 调试/CI 强制：别让联动盖掉环境变量
        return env
    # 注意：这里必须读「用户自己的开关」而不是 enabled()——后者会读覆盖层，
    # 反复 sync 时会把上一次的联动结论当成用户意图，逻辑会漂。
    user_value = _user_enabled()
    pid = int(profile.get("id", 0)) if profile else 0
    # 预设显式语言优先（新的正规途径）
    try:
        from namepicker import profile_lang
        lang = profile_lang.get_lang(pid)
    except Exception:
        lang = ""
    if lang == "ja":
        _profile_override = True
        return True
    if lang in ("zh", "en"):
        _profile_override = False        # 显式设成中/英 = 明确不要三行名
        return False
    # 没有显式语言：**跟随界面语言**（日语界面默认开三行名，其它语言默认关）
    try:
        from namepicker import i18n
        if i18n.language() == "ja":
            _profile_override = True
            return True
    except Exception:
        pass
    _profile_override = False if not user_value else True
    return _profile_override


def clear_profile_override() -> None:
    """清掉联动覆盖层（测试用 / 老师手动改开关后重新按用户意图算）。"""
    global _profile_override
    _profile_override = None
