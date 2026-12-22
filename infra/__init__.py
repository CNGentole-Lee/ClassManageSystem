"""infra —— 基础设施（跨层共用）：i18n 三语文案、崩溃/启动日志、单实例、
重启与更新检查。位于依赖链最底层，不 import 其它三层。

历史背景：这些模块原来都在 namepicker/ 单包里，按职责拆到四层后，
namepicker/__init__.py 作为兼容外观把旧路径映射到这里。
新代码请直接 `from infra import xxx`。
"""

# 兼容层（namepicker/__init__.py）据此注册旧模块路径。
__all__ = [
    "crash_log",
    "i18n",
    "restart",
    "single_instance",
    "startup_log",
    "updater",
    "paths",
]
