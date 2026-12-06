"""app.py: thin app wiring for source → transform → view.

Controller-like, but this project uses source→transform→view naming (not MVC).
"""

from __future__ import annotations

import streamlit as st

from settings import (
    CSV_NAME,
    DATA_DIR,
    DEFAULT_STAGE,
    HTML_NAME,
    INITIAL_SIDEBAR_STATE,
    LAYOUT,
    MAX_PDF_RENDER_PAGES,
    PAGE_ICON,
    PAGE_TITLE,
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
    cached_sis_session,
)
from test_data_lab.model import Sheet
from test_data_lab.view import (
    render_csv,
    render_excel,
    render_html,
    render_overview,
    render_pdf,
)


def _data_source_sidebar(sis_session) -> tuple[str, bool]:
    with st.sidebar:
        st.header("数据源")

        if sis_session is not None:
            st.success("SiS 运行环境")
            stage = st.text_input("Stage 名称", value=DEFAULT_STAGE)
            is_sis = True
        else:
            st.info("本地模式")
            stage = DEFAULT_STAGE
            is_sis = False
            # local path is managed by source.LocalDirSource(settings.DATA_DIR)
            st.caption(f"读取目录：`{DATA_DIR}`")

        if st.button("清空缓存并重新读取"):
            st.cache_data.clear()
            st.rerun()

        st.divider()
        st.caption("本地模式读取 data/；SiS 模式通过 SnowflakeFile 读取 Stage。HTML 预览会自动内联图片并移除跳转脚本。")

    return stage, is_sis


def main() -> None:
    st.set_page_config(
        page_title=PAGE_TITLE,
        page_icon=PAGE_ICON,
        layout=LAYOUT,
        initial_sidebar_state=INITIAL_SIDEBAR_STATE,
    )

    sis_session = cached_sis_session()
    stage, is_sis = _data_source_sidebar(sis_session)

    st.title("Test Data Lab · 多格式非结构化数据实验台")
    st.caption("同一份 test_data 内容：CSV / Excel / PDF / Excel-HTML 的解析与还原对比")

    try:
        with st.spinner("正在读取 test_data 文件..."):
            # source → transform (cached); then view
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
        st.error(f"读取 test_data 失败：{type(exc).__name__}: {exc}")
        st.stop()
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
        "CSV 是分节导出：第 1 行是「テーブル」标题，第 2 行才是表头，"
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
        render_overview(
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
        render_csv(csv_data, csv_name=CSV_NAME)

    with tab_excel:
        render_excel(excel_data, excel_name=XLSX_NAME)

    with tab_pdf:
        render_pdf(pdf_data, pdf_render)

    with tab_html:
        render_html(html_data)

    st.divider()
    st.caption(
        "本地模式：`data/` 目录；SiS 模式：Sidebar 中的 Stage。"
        " 文件读取、CSV/Excel 解析和 HTML 内联均做了 5 分钟缓存。"
    )
