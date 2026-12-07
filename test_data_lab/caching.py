"""Streamlit 缓存包装。

`st.*` 不进 source/transform；缓存在这里；transform 保持纯函数。
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

from settings import CACHE_TTL_SECONDS, DATA_DIR, HTML_ASSET_DIR, HTML_NAME
from .model import CsvDoc, ExcelDoc, HtmlDoc, PdfDoc, PdfRender
from .source import (
    BoxApiSource,
    LocalDirSource,
    SnowflakeStageSource,
    detect_sis_session,
)
from .transform import build_html, parse_csv, parse_excel, parse_pdf, render_pdf_pages

TTL = CACHE_TTL_SECONDS


def make_source(
    sis: bool = False,
    stage: str = "",
    root: str | Path = DATA_DIR,
    kind: str | None = None,
    **box_kwargs: Any,
) -> LocalDirSource | SnowflakeStageSource | BoxApiSource:
    """选择 source；kind=local/sis/snowflake_stage/box；默认保持原 local/SiS 行为。"""
    selected = (kind or ("sis" if sis else "local")).lower()
    if selected in {"box", "box_api"}:
        return make_box_source(**box_kwargs)
    if selected in {"sis", "snowflake", "snowflake_stage"}:
        return SnowflakeStageSource(stage=stage, session=cached_sis_session(), sis=True)
    return LocalDirSource(root)


def make_box_source(**box_kwargs: Any) -> BoxApiSource:
    """构造 BoxApiSource；默认读取 `.streamlit/secrets.toml` / `st.secrets`；也可参数/env 注入；不提交、不输出。"""
    if box_kwargs:
        return BoxApiSource(**box_kwargs)
    return BoxApiSource.from_streamlit(st.secrets)


@st.cache_resource(show_spinner=False)
def cached_sis_session() -> Any | None:
    """缓存 Snowpark session；本地 None。"""
    return detect_sis_session()


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_read_bytes(name: str, stage: str, sis: bool, kind: str | None = None) -> bytes:
    """缓存 source 取数；key=name/stage/sis/kind；Box secrets 不进 key。"""
    return make_source(sis=sis, stage=stage, kind=kind).read_bytes(name)


@st.cache_data(ttl=TTL, show_spinner=False)
def cached_box_read_bytes(
    name: str,
    root_folder_id: str | None = None,
    file_map_json: str | None = None,
    base_path: str = "",
) -> bytes:
    """缓存 Box source 取数；token/client_secret 从 st.secrets/env 读取，不进 cache key、不输出。"""
    source = BoxApiSource.from_streamlit(st.secrets)
    source.root_folder_id = root_folder_id or source.root_folder_id

    if file_map_json is not None:
        import json

        try:
            file_map = json.loads(file_map_json or "{}")
            if not isinstance(file_map, dict):
                file_map = {}
        except json.JSONDecodeError:
            file_map = {}
        source.file_map = {source._norm(str(k)): str(v) for k, v in file_map.items()}

    source.base_path = base_path or source.base_path
    return source.read_bytes(name)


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
    "make_box_source",
    "cached_sis_session",
    "cached_read_bytes",
    "cached_box_read_bytes",
    "cached_parse_csv",
    "cached_parse_excel",
    "cached_parse_pdf",
    "cached_render_pdf_pages",
    "cached_build_html",
    "HTML_ASSET_DIR",
]
