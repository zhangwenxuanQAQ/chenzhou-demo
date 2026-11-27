# -*- coding: utf-8 -*-
"""
全局常量配置
集中管理跨模块使用的常量（提示词、枚举、默认值等）。
"""
from constants.prompts import (  # noqa: F401
    ITEM_RECOGNIZE_SYSTEM_PROMPT,
    FILLING_AUTO_FILL_SYSTEM_PROMPT,
    FILLING_TOOL_SYSTEM_PROMPT,
    QA_REPORTS_SYSTEM_PROMPT,
)

__all__ = [
    "ITEM_RECOGNIZE_SYSTEM_PROMPT",
    "FILLING_AUTO_FILL_SYSTEM_PROMPT",
    "FILLING_TOOL_SYSTEM_PROMPT",
    "QA_REPORTS_SYSTEM_PROMPT",
]
