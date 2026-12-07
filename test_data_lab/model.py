"""稳定中间模型。

source 产出原始 bytes；transform 产出这些 model；view 只读 model。
这些 dataclass 不是 DDD aggregate；不包含 Streamlit/Snowflake 对象。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Generic, Literal, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Section:
    """分节标记位置：写真 / グラフ；after_row 表示位于第 N 个数据行之后。"""

    name: str
    after_row: int


@dataclass
class Table:
    """CSV + Excel 共用表格模型；error 不为空表示未找到表头等解析问题。"""

    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    error: str | None = None


@dataclass
class CsvDoc:
    """CSV 文档模型；raw 用于下载；text/encoding 用于原文展示。"""

    raw: bytes
    text: str
    encoding: str
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    error: str | None = None


@dataclass
class Sheet:
    """Excel 单个工作表模型；charts 只记录类型名，不渲染图表。"""

    title: str
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    max_row: int = 0
    max_column: int = 0
    images: int = 0
    charts: list[str] = field(default_factory=list)
    error: str | None = None


@dataclass
class ExcelDoc:
    """Excel 文档模型；raw 用于下载。"""

    raw: bytes
    sheets: dict[str, Sheet] = field(default_factory=dict)


@dataclass
class PdfDoc:
    """PDF 文本/页数模型。页面渲染是独立 PdfRender，不混在 PdfDoc。"""

    raw: bytes
    pages: int
    text: str


@dataclass
class PdfRender:
    """PDF 页面渲染结果；page_images 是 PNG bytes；render_error 不为空则 view 降级。"""

    page_images: list[bytes] = field(default_factory=list)
    render_error: str | None = None


@dataclass
class HtmlDoc:
    """Excel 导出 HTML 子页模型；document 已内联 CSS/图片、移除脚本。"""

    raw: bytes
    document: str
    encoding: str
    embedded_images: int = 0
    missing_images: list[str] = field(default_factory=list)
    missing_details: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Warning:
    """显式 warning；不静默 pass。"""

    message: str
    where: str | None = None


@dataclass(frozen=True)
class RawFile:
    """source 文件清单。"""

    name: str
    size: int = 0
    last_modified: str = ""
    checksum: str = ""
    checksum_algorithm: str = ""


@dataclass(frozen=True)
class SourceInfo:
    """source 描述。"""

    kind: Literal["local", "snowflake_stage", "box"]
    location: str
    sis: bool = False


@dataclass
class AppContext:
    """应用上下文；显式传递，不做全局可变状态。"""

    source: object
    stage: str = ""
    sis: bool = False
    cache_ttl: int = 300


@dataclass
class Result(Generic[T]):
    """简单 Result；项目也可选择类型化异常。"""

    ok: bool
    value: T | None = None
    error: str | None = None

    @classmethod
    def success(cls, value: T) -> "Result[T]":
        return cls(ok=True, value=value)

    @classmethod
    def failure(cls, error: str) -> "Result[T]":
        return cls(ok=False, error=error)
