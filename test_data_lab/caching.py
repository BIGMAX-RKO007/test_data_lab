"""Streamlit caching around pure source/transform functions.

`st.*` stays out of source/transform; caching is applied here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

from settings import (
    CACHE_TTL_SECONDS,
    DATA_DIR,
    HTML_ASSET_DIR,
    HTML_NAME,
)
from .model import CsvDoc, ExcelDoc, HtmlDoc, PdfDoc, PdfRender
from .source import LocalDirSource, SnowflakeStageSource, detect_sis_session
from .transform import (
    build_html,
    parse_csv,
    parse_excel,
    parse_pdf,
    render_pdf_pages,
)

TTL = CACHE_TTL_SECONDS


def make_source(sis: bool, stage: str, root: str | Path = DATA_DIR) -> LocalDirSource | SnowflakeStageSource:
    if sis:
        return SnowflakeStageSource(stage=stage, session=cached_sis_session(), sis=True)
    return LocalDirSource(root)


@st.cache_resource(show_spinner=False)
def cached_sis_session() -> Any | None:
    return detect_sis_session()


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_read_bytes(name: str, stage: str, sis: bool) -> bytes:
    return make_source(sis=sis, stage=stage).read_bytes(name)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_parse_csv(raw: bytes, name: str) -> CsvDoc:
    return parse_csv(raw, name=name)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_parse_excel(raw: bytes, name: str) -> ExcelDoc:
    return parse_excel(raw, name=name)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_parse_pdf(raw: bytes, name: str) -> PdfDoc:
    return parse_pdf(raw, name=name)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_render_pdf_pages(raw: bytes, scale: float, max_pages: int) -> PdfRender:
    return render_pdf_pages(raw, scale=scale, max_pages=max_pages)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_build_html(stage: str, sis: bool, name: str = HTML_NAME) -> HtmlDoc:
    raw = cached_read_bytes(name, stage, sis)

    def asset(rel: str) -> bytes:
        return cached_read_bytes(rel, stage, sis)

    # `asset` expects names like test_data.files/stylesheet.css / test_data.files/image001.png
    return build_html(raw=raw, name=name, asset=asset)


# re-export asset dir for callers/tests
__all__ = [
    "TTL",
    "make_source",
    "cached_sis_session",
    "cached_read_bytes",
    "cached_parse_csv",
    "cached_parse_excel",
    "cached_parse_pdf",
    "cached_render_pdf_pages",
    "cached_build_html",
    "HTML_ASSET_DIR",
]
