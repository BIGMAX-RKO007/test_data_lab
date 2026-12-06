"""transform/: pure functions bytes -> stable model. No st.*; no I/O."""

from __future__ import annotations

from .decode import decode_text
from .tables import parse_sectioned_rows
from .csv import parse_csv
from .excel import parse_excel
from .pdf import parse_pdf
from .pdf_render import render_pdf_pages
from .html import AssetLoader, build_html

__all__ = [
    "decode_text",
    "parse_sectioned_rows",
    "parse_csv",
    "parse_excel",
    "parse_pdf",
    "render_pdf_pages",
    "build_html",
    "AssetLoader",
]
