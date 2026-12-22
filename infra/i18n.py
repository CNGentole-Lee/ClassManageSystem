"""i18n —— 中文 / English / 日本語 三语界面文案。

用法（第三参是日语；省略时日语回退英文）::

    from namepicker.i18n import tr
    label.setText(tr("彻底重置", "Reset all", "すべてリセット"))
    status.setText(tr("已加载 {n} 个名字", "{n} names loaded", "{n} 個の名前を読み込みました", n=count))
    legacy.setText(tr("旧措辞", "Old wording"))       # 日语自动回退英文

需要长期留存、跨版本可比对的中英双版本（操作日志 / C++ 错误串）用
:func:`both`，它刻意只产中英二元组，不随界面语言漂移::

    zh, en = both("第{d}组", "Group {d}", d=index)

语言切换是热切换（retranslate + 脏标记，不重启），由 main.py 调度；
预设可以绑定自己的语言，切预设即切界面语言。详见 main_window.retranslate()
与 ja_mode.py。

为什么不用 Qt 的 .ts/.qm：
    * 本程序的字符串几乎都带参数与业务语义，用 `tr(zh, en, ja)` 就地维护更直观；
    * tools/ 下大量脚本不依赖 Qt，也能用同一套。
"""

from __future__ import annotations

import locale
import os
from typing import NamedTuple

#: 支持的语言代码 → 语言菜单里显示的名字
#: ja（日本語）是完整界面语言；日志/协议/二进制错误串仍固定中英，不走 tr 的第三参。
SUPPORTED = {"zh": "中文", "en": "English", "ja": "日本語"}
DEFAULT = "zh"

_lang = DEFAULT


def normalize(lang: str | None) -> str:
    """把各种写法归一到 "zh" / "en" / "ja"。

    ja 要排在 en 之前判断：日语代码是 ja / ja_JP / japanese，
    而 "Japanese" 里不含 "en"，但 "ja" 前缀必须先截住，避免落回 zh。
    """
    code = (lang or "").strip().lower().replace("-", "_")
    if code.startswith("ja") or code in ("japanese", "日本語"):
        return "ja"
    if code.startswith("en"):
        return "en"
    return "zh"


def set_language(lang: str | None) -> str:
    """设置当前语言，返回归一后的代码。"""
    global _lang
    _lang = normalize(lang)
    return _lang


def language() -> str:
    return _lang


def is_zh() -> bool:
    return _lang == "zh"


def tr(zh: str, en: str | None = None, ja: str | None = None, **kwargs) -> str:
    """按当前语言返回文案。

    优先级：当前语言有对应文本就用它；否则回退英文；再回退中文。
    `ja` 缺省时日语回退到 `en`（所以存量 `tr(zh,en)` 调用无需立刻改也能工作）。

    日志 / 协议 / C++ 错误串请继续用 :func:`both` 或固定英文，不要塞进这里——
    那些内容要长期留存、跨版本可比对，不随界面语言漂移。
    """
    if _lang == "ja":
        text = ja if ja is not None else (en if en is not None else zh)
    elif _lang == "en":
        text = en if en is not None else zh
    else:
        text = zh
    return text.format(**kwargs) if kwargs else text


class Bi(NamedTuple):
    """一条双语文案（中文, English）。"""
    zh: str
    en: str


def both(zh: str, en: str, **kwargs) -> Bi:
    """同时生成两种语言（用于操作日志等需要长期留存的文本）。"""
    if kwargs:
        return Bi(zh.format(**kwargs), en.format(**kwargs))
    return Bi(zh, en)


def as_pair(value) -> tuple[str, str]:
    """把 Bi / (zh, en) / 纯字符串统一成 (zh, en)。"""
    if isinstance(value, Bi):
        return value.zh, value.en
    if isinstance(value, tuple) and len(value) == 2:
        return str(value[0]), str(value[1])
    text = "" if value is None else str(value)
    return text, text


def system_language() -> str:
    """按系统语言猜一个初始值（不依赖 Qt，tools 也能用）。"""
    name = ""
    try:
        name = locale.getdefaultlocale()[0] or ""
    except Exception:
        name = ""
    if not name:
        for key in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
            value = os.environ.get(key)
            if value:
                name = value
                break
    return normalize(name)


def translator_for_qt(app, lang: str) -> None:
    """按语言装载 / 卸载 Qt 自带控件的中文翻译。

    Qt 默认就是英文，所以 en 模式不需要额外翻译；zh 模式才装载 qtbase_zh_CN。
    语言在运行中切换时，先卸掉旧的翻译器再装新的。
    """
    try:
        from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
    except Exception:
        return
    old = getattr(app, "_cmd_translator", None)
    if old is not None:
        app.removeTranslator(old)
        app._cmd_translator = None
    if normalize(lang) != "zh":
        return
    translator = QTranslator(app)
    path = QLibraryInfo.location(QLibraryInfo.TranslationsPath)
    if (translator.load(QLocale(QLocale.Chinese, QLocale.China), "qtbase", "_", path)
            or translator.load("qtbase_zh_CN", path)):
        app.installTranslator(translator)
        app._cmd_translator = translator
