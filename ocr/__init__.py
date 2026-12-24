"""ocr —— 图片分组识别（独立顶层包，不属于 namepicker 兼容层）。

用途：拍一张或多张手写的分组名单，按页序合并、识别字迹并与**当前名单**一一对应地自动分组。
模块：

    recognizer.py   封装 RapidOCR（Apache-2.0），随程序内置依赖，开箱即用。
    grouping.py     纯逻辑：文本行 → 分组 → 名单约束匹配（不依赖 OCR 库，可单测）。
    review_dialog.py 公示弹窗：分组结果列出来给人核对，**不自动关闭**。

设计原则（见 .workbuddy/dev-notes/ocr-grouping-plan.md）：
    * 名单约束匹配 —— 只在给定名单里找对应，不做自由文本输出。
    * 全局唯一分配 —— 一个人只进一组，避免近似名互相抢占。
    * 识别失败的人保留未分组，并在公示弹窗里单独列出。
    * 结果与 profile_lang/name_sources 一样是渲染/交互层旁路，不进事件链。
    * 公示后只填入界面，仍要用户点「保存」才写链。
"""

from __future__ import annotations

from .fusion import match_groups_fused, match_groups_fused_ex
from .grouping import GroupedResult, GroupLine, match_groups, parse_lines
from .recognizer import recognize, recognize_many, recognize_pages, recognize_pages_ex
from .review_dialog import ReviewDialog

__all__ = [
    "GroupedResult", "GroupLine", "match_groups", "match_groups_fused",
    "match_groups_fused_ex", "parse_lines",
    "recognize", "recognize_many", "recognize_pages", "recognize_pages_ex", "ReviewDialog",
]

#: OCR 引擎随安装包自带；这里仅做健康检查（依赖损坏/精简环境时返回 False）。
def recognizer_available() -> bool:
    try:
        import rapidocr  # noqa: F401
        import onnxruntime  # noqa: F401
        return True
    except ImportError:
        return False
