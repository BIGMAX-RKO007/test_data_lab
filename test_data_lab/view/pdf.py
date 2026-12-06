"""PDF view（sink→view）。PDF 渲染/文本已在 transform；这里只展示。"""

from __future__ import annotations

import base64

import streamlit as st
import streamlit.components.v1 as components

from settings import MAX_PDF_EMBED_BYTES, MAX_TEXT_CHARS
from ..model import PdfDoc, PdfRender


def render_pdf(
    doc: PdfDoc,
    render: PdfRender | None = None,
    *,
    max_pdf_embed_bytes: int = MAX_PDF_EMBED_BYTES,
) -> None:
    """展示 PDF 页面图 + 文本 + 下载；渲染失败降级，不取数/不解析。"""
    st.subheader("PDF 预览")
    from .tabs import format_bytes

    st.caption(f"{doc.pages} 页 · {format_bytes(len(doc.raw))}")

    page_images = render.page_images if render else []
    render_error = render.render_error if render else None

    if page_images:
        # 服务端渲染页面图，绕开 Chrome 拦截 iframe PDF。
        for index, image in enumerate(page_images, 1):
            st.image(image, caption=f"第 {index} 页 / 共 {doc.pages} 页", width="stretch")
        if doc.pages > len(page_images):
            st.info(f"为保证性能，仅渲染前 {len(page_images)} 页；其余页面可下载原文件查看。")
        st.caption("为避免 Chrome 拦截 iframe 内的 PDF 查看器，这里使用服务端渲染的页面图片；原始 PDF 仍可下载。")
    else:
        st.warning(f"PDF 页面渲染失败：{render_error}")
        if len(doc.raw) <= max_pdf_embed_bytes:
            _render_pdf_fallback(doc.raw)

    with st.expander("查看 PDF 提取文本"):
        st.code(doc.text[:MAX_TEXT_CHARS] or "(未提取到文本)", language="text")

    st.download_button("下载原始 PDF", data=doc.raw, file_name="test_data.pdf", mime="application/pdf")


def _render_pdf_fallback(data: bytes) -> None:
    """PDF 渲染失败兜底：st.pdf → st.iframe → components.html。"""
    try:
        st.pdf(data)
        return
    except Exception:
        pass

    encoded = base64.b64encode(data).decode("ascii")
    if hasattr(st, "iframe"):
        st.iframe(f"data:application/pdf;base64,{encoded}", height=820)
    else:
        components.html(
            f'<iframe src="data:application/pdf;base64,{encoded}" width="100%" height="800" style="border:0"></iframe>',
            height=820,
            scrolling=True,
        )
