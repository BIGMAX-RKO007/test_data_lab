"""Streamlit 缓存包装。

`st.*` 不进 source/transform；缓存在这里；transform 保持纯函数。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

from settings import CACHE_TTL_SECONDS, DATA_DIR, HTML_ASSET_DIR, HTML_NAME
from .model import CsvDoc, ExcelDoc, HtmlDoc, PdfDoc, PdfRender
from .source import LocalDirSource, SnowflakeStageSource, detect_sis_session
from .transform import build_html, parse_csv, parse_excel, parse_pdf, render_pdf_pages

TTL = CACHE_TTL_SECONDS


def make_source(sis: bool, stage: str, root: str | Path = DATA_DIR) -> LocalDirSource | SnowflakeStageSource:
    """选择 source；SiS 用 SnowflakeStageSource；本地用 LocalDirSource。"""
    if sis:
        return SnowflakeStageSource(stage=stage, session=cached_sis_session(), sis=True)
    return LocalDirSource(root)


@st.cache_resource(show_spinner=False)
def cached_sis_session() -> Any | None:
    """缓存 Snowpark session；本地 None。"""
    return detect_sis_session()


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_read_bytes(name: str, stage: str, sis: bool) -> bytes:
    """缓存 source 取数；key=name/stage/sis。"""
    return make_source(sis=sis, stage=stage).read_bytes(name)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_parse_csv(raw: bytes, name: str) -> CsvDoc:
    """缓存纯 CSV transform；key=raw+name。"""
    return parse_csv(raw, name=name)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_parse_excel(raw: bytes, name: str) -> ExcelDoc:
    """缓存纯 Excel transform；key=raw+name。"""
    return parse_excel(raw, name=name)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_parse_pdf(raw: bytes, name: str) -> PdfDoc:
    """缓存纯 PDF 文本 transform；key=raw+name。"""
    return parse_pdf(raw, name=name)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_render_pdf_pages(raw: bytes, scale: float, max_pages: int) -> PdfRender:
    """缓存 PDF 渲染；失败也返回 PdfRender(render_error)。"""
    return render_pdf_pages(raw, scale=scale, max_pages=max_pages)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_build_html(stage: str, sis: bool, name: str = HTML_NAME) -> HtmlDoc:
    """缓存 HTML transform；资产通过 cached_read_bytes 注入；不在 transform 内取数。"""
    raw = cached_read_bytes(name, stage, sis)

    def asset(rel: str) -> bytes:
        return cached_read_bytes(rel, stage, sis)

    return build_html(raw=raw, name=name, asset=asset)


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
