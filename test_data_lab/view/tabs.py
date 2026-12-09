"""Tab views：展示 CSV / Excel / HTML / 总览。"""

from __future__ import annotations

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from settings import CSV_NAME, MAX_TEXT_CHARS, XLSX_NAME
from ..model import CsvDoc, ExcelDoc, HtmlDoc, Sheet


def format_bytes(size: int) -> str:
    """字节数友好显示。"""
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.2f} MB"


def render_overview(
    *,
    csv_doc: CsvDoc,
    excel_doc: ExcelDoc,
    pdf_pages: int,
    pdf_text_len: int,
    html_doc: HtmlDoc,
    pdf_size: int,
    html_size: int,
    pdf_name: str,
    html_name: str,
    first_sheet_name: str | None,
    first_sheet: Sheet | None,
    csv_name: str = CSV_NAME,
    excel_name: str = XLSX_NAME,
) -> None:
    """总览：文件大小/解析状态 + CSV↔Excel 一致性 + 测试数据特点。"""
    st.subheader("文件与解析状态")

    sheet_count = len(excel_doc.sheets)
    status_rows = [
        {
            "格式": "CSV",
            "文件": csv_name,
            "大小": format_bytes(len(csv_doc.raw)),
            "解析结果": csv_doc.error or f"{len(csv_doc.rows)} 行 × {len(csv_doc.headers)} 列",
        },
        {
            "格式": "Excel",
            "文件": excel_name,
            "大小": format_bytes(len(excel_doc.raw)),
            "解析结果": (
                f"{sheet_count} 个 Sheet"
                if (first_sheet is None or first_sheet.error is None)
                else first_sheet.error
            ),
        },
        {
            "格式": "PDF",
            "文件": pdf_name,
            "大小": format_bytes(pdf_size),
            "解析结果": f"{pdf_pages} 页，文本 {pdf_text_len} 字符",
        },
        {
            "格式": "HTML",
            "文件": html_name,
            "大小": format_bytes(html_size),
            "解析结果": f"{html_doc.encoding}，内联 {html_doc.embedded_images} 张图片",
        },
    ]
    st.dataframe(pd.DataFrame(status_rows), width="stretch", hide_index=True)

    st.subheader("CSV 与 Excel 表格一致性")
    first = first_sheet or Sheet(title=first_sheet_name or "")
    if csv_doc.error or first.error:
        st.warning("CSV 或 Excel 解析失败，无法做一致性检查。")
    else:
        header_match = csv_doc.headers == first.headers
        row_match = len(csv_doc.rows) == len(first.rows)
        comparison = pd.DataFrame(
            [
                {"项目": "列名", "CSV": " / ".join(csv_doc.headers), "Excel": " / ".join(first.headers), "一致": "是" if header_match else "否"},
                {"项目": "数据行数", "CSV": str(len(csv_doc.rows)), "Excel": str(len(first.rows)), "一致": "是" if row_match else "否"},
            ]
        )
        st.dataframe(comparison, width="stretch", hide_index=True)
        if header_match and row_match:
            st.success(f"CSV 与 Excel 的表格部分一致：{len(csv_doc.rows)} 行 × {len(csv_doc.headers)} 列。")
        else:
            st.warning("CSV 与 Excel 的表格部分存在差异，请查看上面的对比结果。")

    st.subheader("这批测试数据的特点")
    st.markdown(
        """
        - 数据来源是 Snowflake `DATABASES` 视图的 `DESCRIBE TABLE` 结果，共 10 个字段；
        - **CSV** 只包含表格部分，`写真` / `グラフ` 只是分节标记；
        - **Excel** 包含表格和 1 个柱状图；
        - **PDF** 是完整的视觉导出版，适合确认最终版式；
        - **HTML** 是 Excel 的 frameset 子页，图片和日文字形以 PNG 形式存在。
        """
    )


def render_csv(doc: CsvDoc, csv_name: str = CSV_NAME) -> None:
    """渲染 CSV Tab。"""
    st.subheader("CSV 解析结果")
    if doc.error:
        st.error(doc.error)
        return

    st.caption(f"编码：{doc.encoding} · {len(doc.rows)} 行 × {len(doc.headers)} 列")
    st.dataframe(pd.DataFrame(doc.rows, columns=doc.headers), width="stretch", hide_index=True)

    if doc.sections:
        names = "、".join(section.name for section in doc.sections)
        st.info(f"检测到分节标记：{names}。CSV 中没有对应的图片或图表数据。")

    with st.expander("查看原始 CSV 文本"):
        st.code(doc.text[:MAX_TEXT_CHARS], language="csv")

    st.download_button("下载原始 CSV", data=doc.raw, file_name=csv_name, mime="text/csv")


def render_excel(doc: ExcelDoc, excel_name: str = XLSX_NAME) -> None:
    """渲染 Excel Tab。"""
    st.subheader("Excel 解析结果")
    sheet_names = list(doc.sheets)
    selected_sheet = st.selectbox("工作表", sheet_names, index=0)
    sheet = doc.sheets[selected_sheet]

    meta_cols = st.columns(3)
    meta_cols[0].metric("数据行", len(sheet.rows))
    meta_cols[1].metric("嵌入图片", sheet.images)
    meta_cols[2].metric("图表", len(sheet.charts))

    if sheet.error:
        st.error(sheet.error)
    else:
        st.caption(f"尺寸：{sheet.max_row} 行 × {sheet.max_column} 列 · {len(sheet.rows)} 行 × {len(sheet.headers)} 列")
        st.dataframe(pd.DataFrame(sheet.rows, columns=sheet.headers), width="stretch", hide_index=True)

        if sheet.sections:
            names = "、".join(section.name for section in sheet.sections)
            st.info(f"检测到分节标记：{names}。图表位于「グラフ」区域。")

        if sheet.charts:
            st.info(f"图表类型：{', '.join(sheet.charts)}。openpyxl 不能直接渲染图表，请切换到 PDF 或 HTML Tab 查看视觉效果。")

    st.download_button(
        "下载原始 Excel",
        data=doc.raw,
        file_name=excel_name,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


def render_html(doc: HtmlDoc, raw_html_name: str = "sheet001.htm") -> None:
    """HTML Tab：渲染 Excel 导出子页。"""
    st.subheader("HTML 预览（Excel 导出子页）")
    st.caption(f"编码：{doc.encoding} · 已内联 {doc.embedded_images} 张图片 · 已移除跳转脚本与外部样式链接")

    if hasattr(st, "iframe"):
        st.iframe(doc.document, height=1100, width="stretch")
    else:
        components.html(doc.document, height=1100, scrolling=True)

    with st.expander("查看原始 HTML（解码后前 20,000 字符）"):
        st.code(doc.document[:MAX_TEXT_CHARS], language="html")

    st.download_button("下载原始 HTML 子页", data=doc.raw, file_name=raw_html_name, mime="text/html")

    st.caption(
        "这里渲染的是 `test_data.files/sheet001.htm`，而不是外层 frameset `test_data.htm`；"
        "外层 frameset 只负责标签栏，单 Sheet 时没有额外信息。"
    )
