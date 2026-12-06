"""PDF 文本/页数解析。页面渲染是独立 pdf_render.py。"""

from __future__ import annotations

import io

import pypdf

from settings import PDF_NAME
from ..model import PdfDoc


def parse_pdf(raw: bytes, name: str = PDF_NAME) -> PdfDoc:
    """bytes → PdfDoc（pypdf 文本 + 页数）；不渲染页面图。"""
    del name
    reader = pypdf.PdfReader(io.BytesIO(raw))
    text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
    return PdfDoc(raw=raw, pages=len(reader.pages), text=text)
