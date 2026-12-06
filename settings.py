"""Central configuration for Test Data Lab."""

from __future__ import annotations

from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"

PAGE_TITLE = "Test Data Lab"
PAGE_ICON = "🧪"
LAYOUT = "wide"
INITIAL_SIDEBAR_STATE = "expanded"

CSV_NAME = "test_data.csv"
XLSX_NAME = "test_data.xlsx"
PDF_NAME = "test_data.pdf"
HTML_NAME = "test_data.files/sheet001.htm"
HTML_ASSET_DIR = "test_data.files"
HTML_OUTER_NAME = "test_data.htm"
DEFAULT_STAGE = "@TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE"

MAX_TEXT_CHARS = 20_000
MAX_PDF_EMBED_BYTES = 15 * 1024 * 1024
MAX_PDF_RENDER_PAGES = 10
PDF_RENDER_SCALE = 2.0
SECTION_MARKERS = ("写真", "グラフ")
ENCODING_CANDIDATES = ("utf-8-sig", "utf-8", "big5", "gb18030", "cp932", "euc-jp")

CACHE_TTL_SECONDS = 300
