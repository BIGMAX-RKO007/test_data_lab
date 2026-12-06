"""PDF text/page-count parser. Rendering is separate in pdf_render.py."""

from __future__ import annotations

import io

import pypdf

from settings import PDF_NAME
from ..model import PdfDoc


def parse_pdf(raw: bytes, name: str = PDF_NAME) -> PdfDoc:
    del name
    reader = pypdf.PdfReader(io.BytesIO(raw))
    text = "\n\n".join((page.extract_text() or "") for page in reader.pages)
    return PdfDoc(raw=raw, pages=len(reader.pages), text=text)
