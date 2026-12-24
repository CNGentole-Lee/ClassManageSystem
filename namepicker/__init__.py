"""namepicker —— 历史包名，现在是四个内部分层的**兼容外观**。

为什么保留这个包
    项目从 43 个模块挤在一个 namepicker 包，拆成 data/core/infra/ui 四层后，
    main.py、tools/ 下十几个测试脚本、以及打包配置都还写着
    ``from namepicker.xxx import ...``。保留本文件把这些旧路径透明映射到新位置，
    外部调用方一行都不用改，拆包零回归。

实现
    启动时把每个旧模块名注册为 ``sys.modules["namepicker.xxx"]``，指向新分层包里的
    真实模块。这样 ``import namepicker.xxx``、``from namepicker.xxx import Y``、
    ``from namepicker import xxx`` 三种写法都走 Python 正常的模块查找，全部命中。

    注册顺序按依赖拓扑：先注册没有 namepicker 依赖的叶子模块，再逐层深入。
    否则 ``import namepicker.config_store`` 会在它 import ``namepicker.atomic`` 时，
    发现后者还没进 sys.modules 而失败。

    新包里的模块互相 import 时也统一写 ``from namepicker.xxx import ...``，
    因此不会出现跨层的相对导入，也没有循环依赖。

    **新代码请直接 import 分层包**（``from core.name_engine import NameEngine``），
    本兼容层只为存量调用方保留，不再往里加新模块。

分层职责（依赖方向 ui → core → data → infra，infra 最底层）::

    data/    持久化与安全链：ledger/config_store/log_store/stats_store/crypto/backup/atomic/
             native_bridge/native_manifest/integrity/guard/sntp
    core/    业务核心（纯逻辑）：name_engine/profiles/name_sources/profile_lang/ja_mode/
             history_model/export_import/wipe_service
    infra/   基础设施：i18n/crash_log/startup_log/single_instance/restart/updater
    ui/      界面层：main_window/points_window/profile_dialog/draw_popup/floating_ball/
             about_dialog/dialogs/widgets/legacy_dialog/wipe_dialog/theme/anim/glyph_cache/
             ja_name/genie/macos_window/win_window

完整说明见 namepicker/_init_.md（包内文件职责说明）。
"""

from __future__ import annotations

import sys
from importlib import import_module

#: 旧模块名 -> 新分层包，**静态写死**。
# 不要在运行时 import 分层包再读 __all__ —— PyInstaller 冻结后 sys.path 里没有
# 仓库根目录，import_module("data") 会失败，导致整张映射表为空、打包 app 启动即崩
# （2026-12-22 V5.1.0 冒烟测试真实踩到）。
# 新增/移动模块时同步改这里与各层 __init__.py 的 __all__。
_MODULE_LAYER: dict[str, str] = {
    # data
    "atomic": "data", "backup_store": "data", "config_store": "data", "crypto_utils": "data",
    "guard": "data", "integrity": "data", "ledger": "data", "log_store": "data",
    "name_store": "data", "native_bridge": "data", "native_manifest": "data",
    "sntp": "data", "stats_store": "data",
    # core
    "export_import": "core", "history_model": "core", "ja_mode": "core", "name_engine": "core",
    "name_sources": "core", "profile_lang": "core", "profiles": "core", "roster_import": "core",
    "wipe_service": "core",
    # infra
    "crash_log": "infra", "i18n": "infra", "paths": "infra", "restart": "infra",
    "single_instance": "infra", "startup_log": "infra", "updater": "infra",
    # ui
    "about_dialog": "ui", "anim": "ui", "dialogs": "ui", "draw_popup": "ui",
    "floating_ball": "ui", "genie": "ui", "glyph_cache": "ui", "ja_name": "ui",
    "legacy_dialog": "ui", "macos_window": "ui", "main_window": "ui", "points_window": "ui",
    "profile_dialog": "ui", "theme": "ui", "widgets": "ui", "win_window": "ui",
    "wipe_dialog": "ui",
}

# 依赖拓扑顺序：越靠前越底层。同层内也按依赖编排，避免循环导入。
# 叶子（无本项目依赖）→ 基础 → 数据 → 核心 → 界面。
_ORDER = [
    # 叶子：不 import 任何 namepicker 模块
    "atomic", "backup_store", "crash_log", "dialogs", "export_import", "genie",
    "glyph_cache", "history_model", "macos_window", "native_bridge", "native_manifest",
    "roster_import", "single_instance", "sntp", "updater", "widgets", "legacy_dialog",
    # 基础设施
    "paths", "i18n", "startup_log", "restart",
    # 数据层
    "crypto_utils", "log_store", "config_store", "name_store", "stats_store",
    "integrity", "guard", "ledger",
    # 核心层
    "profiles", "profile_lang", "name_sources", "ja_mode", "name_engine", "wipe_service",
    # 界面层（放最后，它们 import 前面所有层）
    "theme", "anim", "ja_name", "wipe_dialog", "about_dialog", "draw_popup",
    "floating_ball", "points_window", "profile_dialog", "main_window", "win_window",
]
assert set(_ORDER) == set(_MODULE_LAYER), (
    f"拓扑表与分层清单不一致: 缺 {set(_MODULE_LAYER)-set(_ORDER)}, 多 {set(_ORDER)-set(_MODULE_LAYER)}")

for _name in _ORDER:
    _layer = _MODULE_LAYER[_name]
    _real = import_module(f"{_layer}.{_name}")
    # 关键：注册为真实子模块。`import namepicker.atomic` 与
    # `from namepicker.atomic import X` 不会触发父包 __getattr__，必须显式注册。
    sys.modules[f"{__name__}.{_name}"] = _real
    globals()[_name] = _real


def __dir__():
    return sorted(set(globals()) | set(_MODULE_LAYER))
