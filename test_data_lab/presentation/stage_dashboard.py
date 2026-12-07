"""Presentation: Data Plane — read-only Stage / local display + transforms + view rendering."""

from __future__ import annotations

import streamlit as st

from settings import (
    CSV_NAME,
    DATA_DIR,
    HTML_NAME,
    MAX_PDF_RENDER_PAGES,
    PDF_NAME,
    PDF_RENDER_SCALE,
    XLSX_NAME,
)
from test_data_lab.caching import (
    cached_build_html,
    cached_parse_csv,
    cached_parse_excel,
    cached_parse_pdf,
    cached_read_bytes,
    cached_render_pdf_pages,
)
from test_data_lab.model import Sheet
from test_data_lab.view import render_csv, render_excel, render_html, render_overview, render_pdf


def _render_safe(label: str, renderer, **kwargs) -> None:
    """Catch rendering failures per tab; report them; do not take down other tabs."""
    try:
        renderer(**kwargs)
    except Exception as exc:
        st.error(f"{label} 渲染失败：{type(exc).__name__}: {exc}")


def render_stage_dashboard(*, stage: str, is_sis: bool) -> None:
    """Render only data already in Stage/local `data/`; no remote sync; no Box reads; no extra parsing in view."""
    try:
        with st.spinner("正在读取 test_data 文件..."):
            csv_raw = cached_read_bytes(CSV_NAME, stage, is_sis)
            excel_raw = cached_read_bytes(XLSX_NAME, stage, is_sis)
            pdf_raw = cached_read_bytes(PDF_NAME, stage, is_sis)

            csv_data = cached_parse_csv(csv_raw, CSV_NAME)
            excel_data = cached_parse_excel(excel_raw, XLSX_NAME)
            pdf_data = cached_parse_pdf(pdf_raw, PDF_NAME)
            pdf_render = cached_render_pdf_pages(
                pdf_raw,
                scale=PDF_RENDER_SCALE,
                max_pages=MAX_PDF_RENDER_PAGES,
            )
            html_data = cached_build_html(stage=stage, sis=is_sis, name=HTML_NAME)
    except Exception as exc:
        source = stage if is_sis else str(DATA_DIR)
        st.error(f"读取 {source} test_data 失败：{type(exc).__name__}: {exc}")
        if not is_sis:
            st.info("本地模式请确认 `data/` 下有 test_data.csv / test_data.xlsx / test_data.pdf / test_data.htm / test_data.files/*。")
        return

    first_sheet_name = next(iter(excel_data.sheets), None)
    first_sheet = excel_data.sheets.get(first_sheet_name, Sheet(title=first_sheet_name or "")) if first_sheet_name else None

    metric_cols = st.columns(4)
    metric_cols[0].metric("CSV 数据行", len(csv_data.rows), help="不含标题行和分节标记")
    metric_cols[1].metric(
        "Excel 数据行",
        len(first_sheet.rows) if first_sheet else 0,
        help=f"Sheet: {first_sheet_name or '-'}",
    )
    metric_cols[2].metric("PDF 页数", pdf_data.pages)
    metric_cols[3].metric("HTML 内联图片", html_data.embedded_images, help="已转为 data URI 的图片数量")

    st.warning(
        "CSV 是分节导出：第 1 行是「テーブル」标题，第 2 行才是表头；"
        "后面还有「写真」「グラフ」分节；解析器已自动识别，不会把标题当数据。"
    )
    st.info("Excel 中有 1 个 BarChart，openpyxl 无法直接渲染图表；完整视觉效果请查看 PDF 或 HTML Tab。")
    if html_data.missing_images:
        first_missing = html_data.missing_images[0]
        detail = html_data.missing_details.get(first_missing, "")
        st.error(
            f"HTML 有 {len(html_data.missing_images)} 张图片未找到："
            f"{', '.join(html_data.missing_images[:5])}；首个错误：{detail}"
        )

    tab_overview, tab_csv, tab_excel, tab_pdf, tab_html = st.tabs(["总览", "CSV", "Excel", "PDF", "HTML"])

    with tab_overview:
        _render_safe(
            "总览",
            render_overview,
            csv_doc=csv_data,
            excel_doc=excel_data,
            pdf_pages=pdf_data.pages,
            pdf_text_len=len(pdf_data.text),
            html_doc=html_data,
            pdf_size=len(pdf_raw),
            html_size=len(html_data.raw),
            pdf_name=PDF_NAME,
            html_name=HTML_NAME,
            first_sheet_name=first_sheet_name,
            first_sheet=first_sheet,
            csv_name=CSV_NAME,
            excel_name=XLSX_NAME,
        )

    with tab_csv:
        _render_safe("CSV", render_csv, doc=csv_data, csv_name=CSV_NAME)

    with tab_excel:
        _render_safe("Excel", render_excel, doc=excel_data, excel_name=XLSX_NAME)

    with tab_pdf:
        _render_safe("PDF", render_pdf, doc=pdf_data, render=pdf_render)

    with tab_html:
        _render_safe("HTML", render_html, doc=html_data)

    st.caption("本模块只读取 Stage/`data/` 并展示；不连接 Box，不执行同步。解析与 HTML 内联均做 5 分钟缓存。")
