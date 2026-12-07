"""领域异常定义（Domain Errors）。

分层错误：SourceError、ParseError、RenderError。
"""

from __future__ import annotations


class AppError(Exception):
    """应用错误基类。"""


class SourceError(AppError):
    """source / infrastructure：读不到本地文件/Stage/资产，或权限/连接失败。"""


ConnectionError = SourceError


class ParseError(AppError):
    """transform：字节无法解析为目标 domain model。"""


class RenderError(AppError):
    """presentation：展示或渲染失败。"""


class RenderDegraded(RenderError):
    """渲染部分失败，但应用可降级展示。"""
