"""Optional PDF page rendering (pypdfium2). Failure degrades, never crashes."""

from __future__ import annotations

from settings import MAX_PDF_RENDER_PAGES, PDF_RENDER_SCALE
from ..model import PdfRender


def render_pdf_pages(
    raw: bytes,
    scale: float = PDF_RENDER_SCALE,
    max_pages: int = MAX_PDF_RENDER_PAGES,
) -> PdfRender:
    page_images: list[bytes] = []
    try:
        import io

        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(raw)
        try:
            for index in range(min(len(pdf), max_pages)):
                page = pdf[index]
                bitmap = page.render(scale=scale)
                image = bitmap.to_pil()
                buffer = io.BytesIO()
                image.save(buffer, format="PNG")
                page_images.append(buffer.getvalue())
                bitmap.close()
                page.close()
        finally:
            pdf.close()
    except Exception as exc:
        return PdfRender(page_images=page_images, render_error=f"{type(exc).__name__}: {exc}")

    return PdfRender(page_images=page_images, render_error=None)
