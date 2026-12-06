"""类型化错误：source/transform/view 分层错误。

app 统一呈现；transform 纯函数可返回 model.error / render_error，也可抛类型化异常。
"""

from __future__ import annotations


class AppError(Exception):
    """应用错误基类。"""


class SourceError(AppError):
    """source：读不到本地文件/Stage/资产，或权限/Stage 不存在。"""


# 文档/计划里有时叫 ConnectionError；本项目 source 层主名 SourceError。
ConnectionError = SourceError


class ParseError(AppError):
    """transform：字节无法解析为目标 model。"""


class RenderError(AppError):
    """view/render 辅助：展示或渲染失败。"""


class RenderDegraded(RenderError):
    """渲染部分失败，但 app 可降级（例如 PDF 用 st.pdf/iframe/仅文本）。"""
