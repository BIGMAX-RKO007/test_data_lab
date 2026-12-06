"""transform 纯函数测试：真实 data/ 样例 + 合成分节。"""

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
    # UTF-8 BOM 应被 utf-8-sig 去掉。
    text = "テーブル 写真 グラフ"
    raw_utf8 = text.encode("utf-8-sig")
    decoded, enc = decode_text(raw_utf8)
    assert decoded == text
    assert enc == "utf-8-sig"


def test_decode_text_big5_excel_html():
    # Excel HTML 子页是 Big5；decode_text 应能解出非空文本。
    raw = (DATA_DIR / HTML_NAME).read_bytes()
    text, enc = decode_text(raw)
    assert text
    assert enc in {"big5", "utf-8-sig", "utf-8", "gb18030", "cp932", "euc-jp", "utf-8(replace)"}


def test_parse_sectioned_rows_commas_and_sections():
    # 字段内逗号不拆列；分节标记不当数据行。
    rows = [
        ["テーブル"],
        ["No.", "name", "type", "comment"],
        ["1", "a", "NUMBER(9,0)", "x,y"],
        ["写真"],
        ["2", "b", "TEXT", "z"],
        ["グラフ"],
    ]
    table = parse_sectioned_rows(rows)
    assert table.error is None
    assert table.headers == ["No.", "name", "type", "comment"]
    assert table.rows[0] == ["1", "a", "NUMBER(9,0)", "x,y"]
    assert [s.name for s in table.sections] == ["写真", "グラフ"]
    assert len(table.rows) == 2


def test_parse_csv_real_sample():
    # 真实 CSV：10 行 × 9 列；分节；NUMBER(9,0)。
    raw = (DATA_DIR / "test_data.csv").read_bytes()
    doc = parse_csv(raw, name="test_data.csv")
    assert doc.error is None
    assert len(doc.rows) == 10
    assert len(doc.headers) == 9
    assert any("NUMBER(9,0)" in cell for row in doc.rows for cell in row)
    assert {s.name for s in doc.sections} >= {"写真", "グラフ"}


def test_parse_excel_real_sample():
    # 真实 Excel：1 sheet；10×9；BarChart 识别。
    raw = (DATA_DIR / "test_data.xlsx").read_bytes()
    doc = parse_excel(raw, name="test_data.xlsx")
    assert len(doc.sheets) == 1
    sheet = next(iter(doc.sheets.values()))
    assert sheet.error is None
    assert len(sheet.rows) == 10
    assert len(sheet.headers) == 9
    assert "BarChart" in sheet.charts


def test_csv_excel_consistency():
    # CSV 与 Excel 表格部分一致。
    csv_doc = parse_csv((DATA_DIR / "test_data.csv").read_bytes())
    excel_doc = parse_excel((DATA_DIR / "test_data.xlsx").read_bytes())
    sheet = next(iter(excel_doc.sheets.values()))
    assert csv_doc.headers == sheet.headers
    assert len(csv_doc.rows) == len(sheet.rows)


def test_parse_pdf_real_sample():
    # 真实 PDF：1 页；文本字符串。
    raw = (DATA_DIR / "test_data.pdf").read_bytes()
    doc = parse_pdf(raw, name="test_data.pdf")
    assert doc.pages == 1
    assert isinstance(doc.text, str)


def test_render_pdf_pages_real_sample():
    # pypdfium2 可渲染；失败则 render_error 且 app 可降级。
    raw = (DATA_DIR / "test_data.pdf").read_bytes()
    rendered = render_pdf_pages(raw)
    if rendered.render_error is None:
        assert len(rendered.page_images) >= 1
    else:
        assert rendered.page_images == []


def test_build_html_real_sample_inlines_56_images():
    # 真实 Excel HTML：56 张 PNG 内联；无缺图；去脚本；charset utf-8。
    source = LocalDirSource(DATA_DIR)
    raw = source.read_bytes(HTML_NAME)
    doc = build_html(raw=raw, name=HTML_NAME, asset=source.read_asset)
    assert doc.embedded_images == 56, doc.missing_images[:5]
    assert doc.missing_images == []
    assert "<script" not in doc.document.lower()
    assert "data:image/png;base64," in doc.document
    assert "charset=utf-8" in doc.document.lower()
    assert HTML_ASSET_DIR in HTML_NAME
