"""仓库根目录定位 —— 拆分四层后统一用它，别再数 ``dirname`` 层数。

原来模块都在 ``namepicker/`` 里，``dirname(dirname(__file__))`` 恰好是仓库根；
拆到 data/core/infra/ui 后，同样的层数会指向错误的目录（更糟的是各层深度不同，
有的对有的错）。这里改成**向上查找**：从当前文件出发，找到同时含 ``main.py``
与 ``requirements.txt`` 的目录即为仓库根，与模块处于哪一层无关。
"""

from __future__ import annotations

import os

_CACHE: str = ""


def repo_root() -> str:
    """返回仓库根目录（含 main.py 的那一层）；找不到时退回当前工作目录。"""
    global _CACHE
    if _CACHE:
        return _CACHE
    here = os.path.abspath(os.path.dirname(__file__))
    cur = here
    for _ in range(8):
        if (os.path.isfile(os.path.join(cur, "main.py"))
                and os.path.isfile(os.path.join(cur, "requirements.txt"))):
            _CACHE = cur
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            break
        cur = parent
    return os.getcwd()
