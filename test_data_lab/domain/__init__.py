"""Clean Architecture Domain Package.

纯领域层：零外部依赖（无 Streamlit、无 I/O）。
"""

from __future__ import annotations

from test_data_lab.domain.errors import (
    AppError,
    ConnectionError,
    ParseError,
    RenderDegraded,
    RenderError,
    SourceError,
)
from test_data_lab.domain.model import (
    AppContext,
    CsvDoc,
    ExcelDoc,
    HtmlDoc,
    PdfDoc,
    PdfRender,
    RawFile,
    Result,
    Section,
    Sheet,
    SourceInfo,
    Table,
    Warning,
)

__all__ = [
    "AppError",
    "SourceError",
    "ConnectionError",
    "ParseError",
    "RenderError",
    "RenderDegraded",
    "Section",
    "Table",
    "CsvDoc",
    "Sheet",
    "ExcelDoc",
    "PdfDoc",
    "PdfRender",
    "HtmlDoc",
    "Warning",
    "RawFile",
    "SourceInfo",
    "AppContext",
    "Result",
]
