"""项目集中配置。

注意：本模块不是 Streamlit 的 `.streamlit/config.toml`；前者是业务常量，后者是 Streamlit 主题/SiS 配置。
"""

from __future__ import annotations

from pathlib import Path

# 应用根目录与本地样例数据目录；SiS 模式通常不用本地 data/，改读 Snowflake Stage。
APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"

# Streamlit 页面配置；st.set_page_config 只在 main() 最前调用一次。
PAGE_TITLE = "Test Data Lab"
PAGE_ICON = "🧪"
LAYOUT = "wide"
INITIAL_SIDEBAR_STATE = "expanded"

# 四种格式文件名；test_data.htm 是外层 frameset，HTML_NAME 指向真正渲染的子页。
CSV_NAME = "test_data.csv"
XLSX_NAME = "test_data.xlsx"
PDF_NAME = "test_data.pdf"
HTML_NAME = "test_data.files/sheet001.htm"
HTML_ASSET_DIR = "test_data.files"
HTML_OUTER_NAME = "test_data.htm"

# Snowflake Stage；可在 SiS 侧边栏覆盖；source.SnowflakeStageSource 使用。
DEFAULT_STAGE = "@TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE"

# 展示/渲染限额；避免超大内容拖垮页面。
MAX_TEXT_CHARS = 20_000
MAX_PDF_EMBED_BYTES = 15 * 1024 * 1024
MAX_PDF_RENDER_PAGES = 10
PDF_RENDER_SCALE = 2.0

# 分节表格解析标记；CSV/Excel 共用 parse_sectioned_rows。
SECTION_MARKERS = ("写真", "グラフ")

# 文本解码候选顺序；最后 utf-8(replace) 兜底。
ENCODING_CANDIDATES = ("utf-8-sig", "utf-8", "big5", "gb18030", "cp932", "euc-jp")

# Streamlit cache TTL；`st.cache_data(ttl=300)`。
CACHE_TTL_SECONDS = 300
