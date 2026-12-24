"""data —— 持久化与安全链：事件链、配置、日志、次数、加密与原生模块桥接。
这一层不依赖 Qt（backup_store 用 QSettings，属 Qt 基础库而非控件）。
依赖方向：被 core / ui / infra 使用，自身只依赖 infra。

历史背景：这些模块原来都在 namepicker/ 单包里，按职责拆到四层后，
namepicker/__init__.py 作为兼容外观把旧路径映射到这里。
新代码请直接 `from data import xxx`。
"""

# 兼容层（namepicker/__init__.py）据此注册旧模块路径。
__all__ = [
    "atomic",
    "backup_store",
    "config_store",
    "crypto_utils",
    "guard",
    "integrity",
    "ledger",
    "log_store",
    "name_store",
    "native_bridge",
    "native_manifest",
    "sntp",
    "stats_store",
]
