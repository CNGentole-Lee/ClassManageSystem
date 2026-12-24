"""core —— 业务核心（纯逻辑）：名单管理与公平抽取、预设分组、名单来源、
日语模式与导出导入。不含 Qt 控件，通过信号/返回值与界面交互。
依赖方向：使用 data 与 infra，被 ui 使用。

历史背景：这些模块原来都在 namepicker/ 单包里，按职责拆到四层后，
namepicker/__init__.py 作为兼容外观把旧路径映射到这里。
新代码请直接 `from core import xxx`。
"""

# 兼容层（namepicker/__init__.py）据此注册旧模块路径。
__all__ = [
    "export_import",
    "history_model",
    "ja_mode",
    "name_engine",
    "name_sources",
    "roster_import",
    "profile_lang",
    "profiles",
    "wipe_service",
]
