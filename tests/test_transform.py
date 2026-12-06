from __future__ import annotations

from settings import DATA_DIR, HTML_ASSET_DIR, HTML_NAME
from test_data_lab.source import LocalDirSource
from test_data_lab.transform import (
    build_html,
    decode_text,
    parse_csv,
    parse_excel,
    parse_pdf,
    parse_sectioned_rows,
    render_pdf_pages,
)


def test_decode_text_utf8_sig():
    text = "テーブル 写真 グラフ"
    raw_utf8 = text.encode("utf-8-sig")
    decoded, enc = decode_text(raw_utf8)
    assert decoded == text
    assert enc == "utf-8-sig"


def test_decode_text_big5_excel_html():
    raw = (DATA_DIR / HTML_NAME).read_bytes()
    text, enc = decode_text(raw)
    assert text
    assert enc in {"big5", "utf-8-sig", "utf-8", "gb18030", "cp932", "euc-jp", "utf-8(replace)"}


def test_parse_sectioned_rows_commas_and_sections():
    rows = [
        ["テーブル"],
        ["No.", "name", "type", "comment"],
        ["1", "a", 'NUMBER(9,0)', "x,y"],
        ["写真"],
        ["2", "b", "TEXT", "z"],
        ["グラフ"],
    ]
    table = parse_sectioned_rows(rows)
    assert table.error is None
    assert table.headers == ["No.", "name", "type", "comment"]
    assert table.rows[0] == ["1", "a", "NUMBER(9,0)", "x,y"]
    assert [s.name for s in table.sections] == ["写真", "グラフ"]
    assert len(table.rows) == 2  # section markers are not data rows


def test_parse_csv_real_sample():
    raw = (DATA_DIR / "test_data.csv").read_bytes()
    doc = parse_csv(raw, name="test_data.csv")
    assert doc.error is None
    assert len(doc.rows) == 10
    assert len(doc.headers) == 9
    assert doc.rows[0][2] == "NUMBER(9,0)" or any("NUMBER(9,0)" in cell for row in doc.rows for cell in row)
    assert {s.name for s in doc.sections} >= {"写真", "グラフ"}


def test_parse_excel_real_sample():
    raw = (DATA_DIR / "test_data.xlsx").read_bytes()
    doc = parse_excel(raw, name="test_data.xlsx")
    assert len(doc.sheets) == 1
    sheet = next(iter(doc.sheets.values()))
    assert sheet.error is None
    assert len(sheet.rows) == 10
    assert len(sheet.headers) == 9
    assert "BarChart" in sheet.charts


def test_csv_excel_consistency():
    csv_doc = parse_csv((DATA_DIR / "test_data.csv").read_bytes())
    excel_doc = parse_excel((DATA_DIR / "test_data.xlsx").read_bytes())
    sheet = next(iter(excel_doc.sheets.values()))
    assert csv_doc.headers == sheet.headers
    assert len(csv_doc.rows) == len(sheet.rows)


def test_parse_pdf_real_sample():
    raw = (DATA_DIR / "test_data.pdf").read_bytes()
    doc = parse_pdf(raw, name="test_data.pdf")
    assert doc.pages == 1
    assert isinstance(doc.text, str)


def test_render_pdf_pages_real_sample():
    raw = (DATA_DIR / "test_data.pdf").read_bytes()
    rendered = render_pdf_pages(raw)
    # pypdfium2 installed in local env; if not, render_error set and app degrades
    if rendered.render_error is None:
        assert len(rendered.page_images) >= 1
    else:
        assert rendered.page_images == []


def test_build_html_real_sample_inlines_56_images():
    source = LocalDirSource(DATA_DIR)
    raw = source.read_bytes(HTML_NAME)
    doc = build_html(raw=raw, name=HTML_NAME, asset=source.read_asset)
    assert doc.embedded_images == 56, doc.missing_images[:5]
    assert doc.missing_images == []
    assert "<script" not in doc.document.lower()
    assert "data:image/png;base64," in doc.document
    assert "charset=utf-8" in doc.document.lower()
    assert HTML_ASSET_DIR in HTML_NAME
