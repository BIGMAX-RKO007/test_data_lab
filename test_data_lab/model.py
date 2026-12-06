"""Stable intermediate models for Test Data Lab (not DDD aggregates)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Generic, Literal, TypeVar

T = TypeVar("T")


@dataclass(frozen=True)
class Section:
    name: str
    after_row: int


@dataclass
class Table:
    """Shared table model for CSV + Excel."""

    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    error: str | None = None


@dataclass
class CsvDoc:
    raw: bytes
    text: str
    encoding: str
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    error: str | None = None


@dataclass
class Sheet:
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
    raw: bytes
    sheets: dict[str, Sheet] = field(default_factory=dict)


@dataclass
class PdfDoc:
    """PDF text/page-count model. Rendering is separate: PdfRender."""

    raw: bytes
    pages: int
    text: str


@dataclass
class PdfRender:
    page_images: list[bytes] = field(default_factory=list)
    render_error: str | None = None


@dataclass
class HtmlDoc:
    raw: bytes
    document: str
    encoding: str
    embedded_images: int = 0
    missing_images: list[str] = field(default_factory=list)
    missing_details: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Warning:
    message: str
    where: str | None = None


@dataclass(frozen=True)
class RawFile:
    name: str
    size: int = 0
    last_modified: str = ""


@dataclass(frozen=True)
class SourceInfo:
    kind: Literal["local", "snowflake_stage"]
    location: str
    sis: bool = False


@dataclass
class AppContext:
    source: object
    stage: str = ""
    sis: bool = False
    cache_ttl: int = 300


@dataclass
class Result(Generic[T]):
    """Small Result type; app can also use typed exceptions."""

    ok: bool
    value: T | None = None
    error: str | None = None

    @classmethod
    def success(cls, value: T) -> "Result[T]":
        return cls(ok=True, value=value)

    @classmethod
    def failure(cls, error: str) -> "Result[T]":
        return cls(ok=False, error=error)
