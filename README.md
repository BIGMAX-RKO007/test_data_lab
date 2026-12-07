# Test Data Lab · 多格式非结构化数据实验台

`test_data_lab` 用 **Streamlit** 对比同一份 `test_data` 内容在 **CSV / Excel / PDF / Excel-HTML** 四种格式下的**解析、还原和视觉呈现**差异。

- 支持 **本地模式**：直接读取项目内 `data/`，不需要 Snowflake 账号；
- 支持 **Streamlit in Snowflake（SiS, Container Runtime）模式**：通过 `SnowflakeFile` 读取 Snowflake **Stage**；
- 架构采用 **`source → transform → view`**（**不做 DDD、不照搬 Flink runtime、不叫 MVC**；把 Flink 的 `sink` 改名 **`view`**；**不声称 Streamlit 官方有此方案**）；
- `transform/` **纯函数**；`view/` 只展示；`st.*` 收敛到 app wiring + view；`st.cache_data` / `st.cache_resource` 做 5 分钟缓存。

---

## 1. 功能

| Tab | 内容 |
|---|---|
| **总览** | 文件大小、解析状态、**CSV 与 Excel 表格一致性检查**（列名 + 行数）；测试数据特点说明 |
| **CSV** | UTF-8 BOM；自动识别第 1 行「テーブル」标题 + 第 2 行表头；「写真」「グラフ」分节；**`csv.reader` 处理字段内逗号**（`NUMBER(9,0)` 不拆列）；原文展开；下载 |
| **Excel** | Sheet 选择；行/列数；嵌入图片数量；**BarChart 识别**（`openpyxl` 不直接渲染图表，看 PDF/HTML）；下载 |
| **PDF** | `pypdf` 文本提取 + 页数；**`pypdfium2` 服务端渲染页面 PNG**（scale=2.0，最多 10 页），绕开 Chrome 拦截 iframe PDF；失败降级 `st.pdf` / iframe；下载 |
| **HTML** | 渲染 Excel 导出的 `test_data.files/sheet001.htm`（不是外层 frameset `test_data.htm`）；**Big5**；内联 `stylesheet.css`；**56 张 `imageNNN.png` → base64 data URI**；移除跳转脚本；`<meta charset>`→UTF-8；缺图提示；下载 |

**其他**：侧边栏显示运行环境；本地显示 `data/` 路径；SiS 显示 Stage 输入；「清空缓存并重新读取」=`st.cache_data.clear()` + `st.rerun()`；`st.set_page_config` 页面标题 `Test Data Lab`、🧪、wide；SiS `snowflake.sleep=15` 分钟。

---

## 2. 架构：**`source → transform → view`**

```text
source/  ──取数──▶  transform/  ──纯转换──▶  view/  ──st.*──▶ 用户
   │                    │                       ▲
   │ 读 bytes/资产       │ → model               │ 只读 model
   ▼                    ▼                       │ 不取数/不解析
本地 data/           纯函数无 st/I/O             不改业务状态
Snowflake Stage
        ▲
        └──────────── app.py（薄 app wiring）────────────┘
              输入/事件 · st.session_state · 选 source · 调 transform · 交给 view
              统一错误 · st.cache_* · st.rerun · st.stop · st.set_page_config

settings.py · model.py · caching.py · errors.py · streamlit_app.py（薄入口）
```

### 角色

- **source**：`test_data_lab/source/`；只取**原始字节/资产/文件清单**；不解析；不依赖 view/transform。
  - `LocalDirSource`：读本地 `data/`；
  - `SnowflakeStageSource`：读 Snowflake Stage；`SnowflakeFile.open(..., "rb")`；**不落本地盘**；`session.file.get_stream` 兜底；`LIST`；
  - `BoxApiSource`：**Box API source**；参考 Box OAuth + Box REST 地址格式；`GET https://api.box.com/2.0/folders/{folder_id}/items?fields=id,name,type,size,modified_at,sha1`；`GET https://api.box.com/2.0/files/{file_id}/content` + `Authorization: Bearer ...` + follow redirects；可递归 `LIST` 匹配 `test_data.*` / `test_data.files/*`；也可 `BOX_FILE_MAP_JSON` 显式映射 file id；OAuth `POST https://api.box.com/oauth2/token`（`grant_type=authorization_code` / `refresh_token`）；**过期 key 不可用；不硬编码；secrets 走 env/`.streamlit/secrets.toml` 本地 only**；
  - `make_source(kind="box")` / `make_box_source(...)`；`BoxApiSource.from_streamlit(st.secrets)`；`BoxApiSource.from_secrets(...)`；`BoxApiSource.from_env()`；`cached_box_read_bytes(...)`；**`.streamlit/secrets.toml` + `st.secrets` 已接入，不只是环境变量**；默认 local/SiS 不变；
  - `get_active_session()`：SiS 复用当前用户会话；本地无 Snowpark → `None`；
  - `st.connection("snowflake", type="snowflake")` 是 Streamlit API，**不等于 `st.source`**；本项目 source 层自己命名。
- **transform**：`test_data_lab/transform/`；**纯函数，无 `st.*`、无 I/O**；输出稳定 `model`。
  - `decode_text`：`utf-8-sig → utf-8 → big5 → gb18030 → cp932 → euc-jp`；最后 `utf-8(replace)`；
  - `parse_sectioned_rows`：找 `No. / name` 表头；CSV/Excel **共用**；分节 `写真`/`グラフ`；字段数对齐；
  - `parse_csv` / `parse_excel` / `parse_pdf`；
  - `render_pdf_pages`：**与 PDF 文本提取分开**；`pypdfium2`；失败返回 `render_error`，**不崩**；
  - `build_html`：**注入 `AssetLoader`**；内联 CSS + `imageNNN.png`；不直接 `read_bytes`；缺图不崩，输出 `missing_images`。
- **view**：`test_data_lab/view/`；**`sink`→`view`**；只读 `model`；`st.tabs`/`st.metric`/`st.dataframe`/`st.image`/`st.pdf`/`st.iframe`/`st.download_button`/`st.components.v1`；**不取数、不解析、不改业务状态**；`st.Page`/`st.navigation` 可选，本项目用 `st.tabs`。
- **app wiring**：`app.py main()`；**`st.*` 只在 app wiring + view**；`st.set_page_config` 最前；选择 `source`；**`source→transform→view`**；统一 `st.error + st.stop`；`st.cache_data.clear() + st.rerun`。
- **薄入口**：`streamlit_app.py`；`main_file` 不变；SiS 仍 `streamlit run streamlit_app.py`。
- **model**：`test_data_lab/model.py`；`Table/CsvDoc/Sheet/ExcelDoc/PdfDoc/PdfRender/HtmlDoc/Section/Warning/RawFile/SourceInfo/AppContext/Result`；**稳定中间模型，非 DDD aggregate**。
- **caching**：`test_data_lab/caching.py`；`@st.cache_data(ttl=300)`；`@st.cache_resource`；缓存 **source 取数** + **纯 transform 输出**；key 含 name/stage/sis/raw/opts；**缓存函数内不 `st.*`**。
- **errors**：`SourceError`（别名 `ConnectionError`）、`ParseError`、`RenderError`、`RenderDegraded`；**可降级 vs 不可降级**；不静默 `pass`。
- **settings**：`settings.py`；文件名/Stage/上限/分节/缓存/页面配置；**≠ `.streamlit/config.toml`**。

### 命名说明

- `source → transform → view` **借 Flink 命名/分层，但不照搬 Flink runtime**；`sink`→`view`。
- **不做 DDD；不叫 MVC；不强行 MVVM/MVI；不是 Streamlit 官方强制方案。**
- **不改 `st.*` API 名**；不用 `st.source/st.transform/st.view/st.sink`；`st.tabs` 不必改 `pages/`；`view/` 与 `pages/`/`st.Page`/`st.component` 不同层。
- **不改 Snowflake/SiS 名**：`Stage`、`SnowflakeFile`、`get_active_session`、`st.connection`、`SYSTEM_COMPUTE_POOL_CPU`、`query_warehouse`。
- **不改 SiS `snowflake.yml` 字段**；`main_file: streamlit_app.py`。
- `.streamlit/config.toml`（主题/`snowflake.sleep`）vs `settings.py`；`.streamlit/secrets.toml` **不入 git、不进 artifacts**。
- 详见 `plan.md`。

---

## 3. 目录结构

```text
test_data_lab/
├── streamlit_app.py              # 薄入口；main_file 不变；from app import main; main()
├── app.py                        # app wiring: source → transform → view
├── settings.py                   # 常量/配置；不是 .streamlit/config.toml
├── plan.md                       # 架构计划
├── README.md                     # 本文档
│
├── test_data_lab/                # 可导入包；SiS artifacts 带上
│   ├── __init__.py
│   ├── source/                   # source：LocalDirSource / SnowflakeStageSource / BoxApiSource / Source
│   │   ├── base.py
│   │   ├── local.py
│   │   └── snowflake.py
│   ├── transform/                # transform：纯函数
│   │   ├── decode.py
│   │   ├── tables.py
│   │   ├── csv.py
│   │   ├── excel.py
│   │   ├── pdf.py
│   │   ├── pdf_render.py
│   │   └── html.py
│   ├── view/                     # view（sink→view）
│   │   ├── tabs.py
│   │   └── pdf.py
│   ├── model.py                  # 稳定模型
│   ├── caching.py                # st.cache_data / st.cache_resource
│   └── errors.py                 # 类型化错误
│
├── tests/                        # pytest + Streamlit AppTest
│   ├── test_app.py
│   ├── test_source.py
│   └── test_transform.py
│
├── .github/workflows/ci.yml     # GitHub Actions CI
├── .gitignore
├── .streamlit/
│   ├── config.toml               # 主题 + snowflake.sleep；不含 secret
│   ├── secrets.toml              # 本地 only；不入 git；不进 SiS artifact
│   └── secrets.toml.example      # Box/Snowflake secrets 示例；不含真实值
├── .venv/                        # 本地虚拟环境；不入 git；不进 SiS artifact
├── sql/setup_stage.sql           # Snowflake Database/Schema/Stage/PUT/GRANT 模板
├── snowflake.yml                 # Snowflake CLI v2 / SiS Container Runtime 部署
├── pyproject.toml                # SiS 容器运行时依赖；requires-python ~=3.11.0
├── requirements-local.txt        # 本地/CI only；不用于 SiS
└── data/                         # 本地样例；SiS 通常读 Stage，不自动带
    ├── test_data.csv             # UTF-8 BOM；10 行 × 9 列 + 10 字段；分节
    ├── test_data.xlsx            # 1 sheet + 1 BarChart；10 行 × 9 列
    ├── test_data.pdf             # 1 页视觉导出
    ├── test_data.htm             # Big5 Excel frameset 外层
    └── test_data.files/          # sheet001.htm + 56 PNG + stylesheet.css + tabstrip.htm + filelist.xml
```

> `test_data.htm` 是 Excel 导出的**外层 frameset**；应用实际渲染 **`test_data.files/sheet001.htm`**。两者必须保持同目录层级。
>
> `test_data.files/` 不能漏；尤其 56 张 `imageNNN.png` + `stylesheet.css`。

---

## 4. 数据说明

### CSV
- UTF-8 BOM；第 1 行「テーブル」标题，第 2 行才是表头；
- 10 行 × 9 列；字段示例 `NUMBER(9,0)`；
- `csv.reader` 而非 `split(",")`，**字段内逗号**不拆列；
- 「写真」「グラフ」是分节标记，**不是数据行**；CSV 中没有实际图片/图表数据。

### Excel
- 1 个 sheet `test_data`；10 行 × 9 列；
- 1 个 `BarChart`；`openpyxl` **不能直接渲染图表**；看 PDF/HTML；
- 本样例无嵌入图片。

### PDF
- 1 页视觉导出；`pypdf` 抽取文本；`pypdfium2` 服务端渲染 PNG；最多前 10 页；
- `pypdfium2` 失败不崩；`st.pdf`/iframe 回退；≤15MB 才内嵌 fallback。

### Excel-HTML
- Big5；`test_data.files/sheet001.htm`；
- 56 张 PNG → data URI；内联 CSS；移除 `<script>`/`<link>`；缺图提示；
- 外层 `test_data.htm` frameset 只有标签栏，单 sheet 无额外信息。

**数据来源**：Snowflake `DATABASES` 视图 `DESCRIBE TABLE` 结果，共 10 个字段。

---

## 5. 前置条件

### 本地
- Python **3.11+**（CI/SiS 用 **3.11**；本地常用 **3.12.15** 开发）；
- [uv](https://docs.astral.sh/uv/)（推荐）；或 Python `venv` + `pip`；
- **不需要 Snowflake**（本地模式）；
- 运行/测试本地默认 `streamlit`、`pandas`、`openpyxl`、`pypdf`、`pypdfium2`；`pytest` 测试。

### SiS（仅部署时需要）
- Snowflake 账号；role 有 **CREATE DATABASE/SCHEMA/STAGE**、**CREATE STREAMLIT** 等；
- 可用 warehouse `COMPUTE_WH`；**`SYSTEM_COMPUTE_POOL_CPU`**；
- SnowSQL 或 **Snowflake CLI `snow`**；**`snow connection` 已配置**；
- 已建 `TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE`；上传 `test_data.*` + `test_data.files/*`；
- role 有 `USAGE ON DATABASE/SCHEMA` + **`READ ON STAGE`**；
- **`PUT` 仅 SnowSQL/Snowflake CLI**，Snowsight worksheet 不支持；
- Python **`~=3.11.0`**；SiS 容器按 `pyproject.toml` 装包；`streamlit[snowflake]`；`pypdfium2` Linux wheel + 降级。

---

## 6. 本地启动

```powershell
cd C:\Users\FX\Projects\test_data_lab

# 建 venv（如不用现有 .venv）
uv venv .venv --python 3.12 --no-python-downloads

# 安装本地依赖
uv pip install --python .\.venv\Scripts\python.exe -r requirements-local.txt

# 启动
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

浏览器 `http://localhost:8501`；8501 被占用 Streamlit 自动换端口；`Ctrl + C` 停止。

也可直接调用 console script：`.\.venv\Scripts\streamlit.exe run streamlit_app.py`（但 README 推荐 `python -m streamlit`）。

### 企业网络 / 代理
- `uv`/`pip` 可能遇到 HTTPS 解密代理（MITM）自签证书、DNS；
- 设置 `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY`；`UV_SYSTEM_CERTS=1`；`--system-certs`；`--no-python-downloads`；
- **代理账号密码不要提交 Git**；
- 最终降级：`python -m venv .venv` → `.\.venv\activate` → `pip install -r requirements-local.txt` → `python -m streamlit run streamlit_app.py`。

---

## 7. 测试

```powershell
# 语法编译
.\.venv\Scripts\python.exe -m compileall -q streamlit_app.py app.py settings.py test_data_lab tests

# 单测 + Streamlit AppTest
.\.venv\Scripts\python.exe -m pytest -q
```

当前测试覆盖：
- `transform` 纯函数 + 真实样例：CSV 10×9、Excel 10×9 + BarChart、PDF 1 页、HTML 56 内联、Big5、分节、`NUMBER(9,0)`、CSV↔Excel 一致、PDF fallback、HTML 缺图；
- `source`：本地读取/资产/list_files/缺失 `SourceError`/`@stage` 规范化；
- `Streamlit.testing.v1.AppTest`：完整 app 无 `exception`、无 `error`、标题/metric 正确；
- 本地 `streamlit run` HTTP 200 + 无 app-level traceback；已知 `"snowflake.sleep" is not a valid config option` 本地可忽略。

**已知 harmless 提示**：本地 `.streamlit/config.toml` 有 SiS `snowflake.sleep`，本地 Streamlit 不认识；`snowflake.sleep` 本地忽略；usage stats 提示可忽略。

---

## 8. GitHub Actions CI

文件：`.github/workflows/ci.yml`。

- 名称 `CI`；
- 触发 `push`（`main`, `feature/**`）、`pull_request`、`workflow_dispatch`；
- `ubuntu-latest` + **Python 3.11**；
- `pip install -r requirements-local.txt`；
- `python -m compileall ...`；
- `python -m pytest -q`；
- `permissions: contents: read`；**不需要 Snowflake secrets**；
- 当前分支已 push 并 **CI passed**；
- Node 20 deprecation annotation 可忽略（actions 被 forced Node 24）；以后可升 `actions/checkout@v5` / `actions/setup-python@v6`。

---

## 9. Streamlit in Snowflake 部署

### 9.1 `snowflake.yml`

```yaml
definition_version: 2
entities:
  test_data_lab:
    type: streamlit
    main_file: streamlit_app.py
    title: "Test Data Lab"
    query_warehouse: "COMPUTE_WH"
    compute_pool: "SYSTEM_COMPUTE_POOL_CPU"
    artifacts:
      - pyproject.toml
      - streamlit_app.py
      - app.py
      - settings.py
      - .streamlit/config.toml
      - test_data_lab/
```

- `artifacts` = `snow streamlit deploy` 上传的**源码/资源清单**；**只管打包，不管合规**；**不是权限开关**；**不是 build 系统**；
- **必须带齐** `app.py`、`settings.py`、`test_data_lab/`，否则 SiS `import` 失败；
- **不上传 secrets**；**`.streamlit/secrets.toml` 不 artifact**；`.venv/` 不 artifact；
- `pyproject.toml` 给 SiS 容器装 pip 包；`requirements-local.txt` 不用于 SiS；
- `.streamlit/config.toml` 主题 + `snowflake.sleep`；
- `main_file` 不变；`st.tabs` 不必改 `pages/`。

### 9.2 `pyproject.toml`

```toml
[project]
name = "test-data-lab"
version = "0.1.0"
requires-python = "~=3.11.0"
dependencies = [
    "streamlit[snowflake]",
    "pandas",
    "openpyxl>=3.1",
    "pypdf>=4.0",
    "pypdfium2>=4.0",
]
```

### 9.3 Snowflake Stage（`sql/setup_stage.sql`）

```sql
CREATE DATABASE IF NOT EXISTS TEST_DATA_DB;
CREATE SCHEMA IF NOT EXISTS TEST_DATA_DB.TEST_DATA;

CREATE STAGE IF NOT EXISTS TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE
  DIRECTORY = (ENABLE = TRUE)
  ENCRYPTION = (TYPE = 'SNOWFLAKE_SSE');

-- PUT 仅 SnowSQL / Snowflake CLI；二进制必须 AUTO_COMPRESS=FALSE
PUT file://.../data/test_data.csv
  @TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE AUTO_COMPRESS=FALSE OVERWRITE=TRUE;
PUT file://.../data/test_data.xlsx
  @TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE AUTO_COMPRESS=FALSE OVERWRITE=TRUE;
PUT file://.../data/test_data.pdf
  @TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE AUTO_COMPRESS=FALSE OVERWRITE=TRUE;
PUT file://.../data/test_data.htm
  @TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE AUTO_COMPRESS=FALSE OVERWRITE=TRUE;
PUT file://.../data/test_data.files/*
  @TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE/test_data.files AUTO_COMPRESS=FALSE OVERWRITE=TRUE;

ALTER STAGE TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE REFRESH;
LIST @TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE;
LIST @TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE/test_data.files;
```

授权：

```sql
GRANT USAGE ON DATABASE TEST_DATA_DB TO ROLE <APP_ROLE>;
GRANT USAGE ON SCHEMA TEST_DATA_DB.TEST_DATA TO ROLE <APP_ROLE>;
GRANT READ ON STAGE TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE TO ROLE <APP_ROLE>;
```

### 9.4 Snowflake CLI 部署

```powershell
# 先配置连接；不要把 secret 写进 git
snow connection add
snow connection test

cd C:\Users\FX\Projects\test_data_lab
snow streamlit deploy
```

如果没有 `snow`，可用 `uvx` 临时运行（**Python 3.12**，避免 `pyyaml` 在 3.14 上源码构建）：

```powershell
uvx --python C:\Users\FX\AppData\Local\mise\installs\python\3.12.15\python.exe `
  --from snowflake-cli snow connection test
uvx --python C:\Users\FX\AppData\Local\mise\installs\python\3.12.15\python.exe `
  --from snowflake-cli snow streamlit deploy
```

### 9.5 Snowsight 手动部署

1. Workspaces → Streamlit → 新建应用；
2. Python 环境选 **「コンテナで実行」**；
3. 放入 `streamlit_app.py`、`app.py`、`settings.py`、`pyproject.toml`、`.streamlit/config.toml`、`test_data_lab/`（或使用 `snowflake.yml` artifacts）；
4. 「実行」验证；「展開 (Deploy)」；选目标 Database/Schema + `COMPUTE_WH`。

部署后默认 Stage `@TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE`，侧边栏可改；**权限继承当前 Snowflake 用户**；本地 `data/` **不自动进 SiS**，SiS 读 Stage；**本地无 Snowpark→`get_active_session=None`→本地 `data/`**。

### 9.6 SiS 注意

- `get_active_session()`；**不写 token**；`SnowflakeFile` **不落盘**；
- `SnowflakeFile` 失败可 `session.file.get_stream`；
- `st.connection("snowflake", type="snowflake")` 可用，本项目 source 层不强绑；
- `.streamlit/secrets.toml` 本地 only；**SiS 不需要 token**；**`.env` 不过滤**，提交的是空 placeholder；**不提交真实 secret**；Box source 会读 `st.secrets` + 环境变量 + `.env`；
- `snowflake.sleep` SiS 15；本地 warning 可忽略；
- `st.pdf`/`st.iframe`；`pypdfium2` 失败降级，不崩；
- `PUT AUTO_COMPRESS=FALSE`；`test_data.files/*` 保留；`ALTER STAGE ... REFRESH`；
- **`artifacts` 只管打包，不管合规**；Snowflake `GRANT`/治理另行落实；组织级额外合规需自行核实。

---

## 10. 配置

- `settings.py`：`CSV_NAME/XLSX_NAME/PDF_NAME/HTML_NAME/HTML_ASSET_DIR/DEFAULT_STAGE`、`MAX_TEXT_CHARS=20000`、`MAX_PDF_EMBED_BYTES=15MB`、`MAX_PDF_RENDER_PAGES=10`、`PDF_RENDER_SCALE=2.0`、`SECTION_MARKERS=("写真","グラフ")`、`CACHE_TTL_SECONDS=300`、`ENCODING_CANDIDATES`、页面配置；
- `.streamlit/config.toml`：`base=light`、`primaryColor=#0FDC78`、`snowflake.sleep=15`；
- `.streamlit/secrets.toml`：本地 only，不入 git，不 artifact；
- `snowflake.yml`：SiS；
- `pyproject.toml`：SiS 依赖；
- `requirements-local.txt`：本地/CI；
- `.gitignore`：`.venv/`、`__pycache__/`、`.pytest_cache/`、`.streamlit/secrets.toml`、`.snowflake/`、`output/`、`bundle/`、OS 文件；
- **不提交 secrets / token / `.venv` / `__pycache__` / `output` / `state.json` / `terraform.tfvars`**。

---

## 11. 常见问题

| 现象 | 处理 |
|---|---|
| `"snowflake.sleep" is not a valid config option` | 本地可忽略；SiS 专属配置 |
| PDF Tab `This page has been blocked by Chrome` | 已用服务端 `pypdfium2`；旧页面重启/Ctrl+F5；`pypdfium2` 失败回退 `st.pdf`/iframe |
| HTML 空白 / 图片缺失 | 确认 `test_data.files/` 全上传；`sheet001.htm` 与 `test_data.htm` 同层级；`PUT AUTO_COMPRESS=FALSE`；SiS `READ ON STAGE`；`ALTER STAGE ... REFRESH`；清缓存 |
| CSV 列错位 | 用项目 `csv.reader` 逻辑；别 `split(",")`；确认第2行表头；分节标记不是数据 |
| Excel BarChart 不显示 | `openpyxl` 不渲染图表；看 PDF/HTML；`BarChart` 仅识别 |
| PDF 渲染失败 | `pypdfium2` 失败不崩；`st.pdf`/iframe；≤15MB；下载原文件；SiS 确认 Linux wheel |
| 上传后文件仍是 gzip | `PUT` 必须 `AUTO_COMPRESS=FALSE`；二进制别压缩 |
| Stage 权限错误 | `READ ON STAGE` + `USAGE ON DATABASE/SCHEMA` |
| `pypdfium2` 安装失败 | SiS 已降级；最后可移除依赖，用 `st.pdf` + `pypdf` 文本 |
| SiS `import` 失败 | 检查 `snowflake.yml artifacts` 带齐 `app.py`/`settings.py`/`test_data_lab/`；Python 3.11 |
| `Connection default is not configured` | `snow connection add` + `snow connection test`；不要提交 secrets |
| `snow` 不在 PATH | `uvx --python <3.12> --from snowflake-cli snow ...`；别用 Python 3.14 构建 pyyaml |
| `uv` 企业代理 / 证书 | `UV_SYSTEM_CERTS=1`、proxy env、`--no-python-downloads`、`--system-certs` |
| `snowflake.sleep` 本地提示 | 可忽略；SiS 用 |
| SiS 读不到 `data/` | SiS 读 Stage；本地 `data/` 不自动 artifact；`test_data.files` 要上传 |
| CI Node 20 deprecated | warning；不是失败；可升 action 版本 |
| `st.pdf`/`st.iframe` 兼容 | `hasattr(st, ...)` + `st.components.v1` fallback |

---

## 12. 验收清单

- [ ] 本地 `streamlit run streamlit_app.py` 正常；HTTP 200；无 app-level exception；
- [ ] `python -m pytest -q` **16 passed**（以实际为准）；`compileall` 通过；
- [ ] GitHub Actions **CI passed**；
- [ ] 总览 CSV **10**、Excel **10**、PDF **1**、HTML **56**；
- [ ] **CSV↔Excel 一致**；CSV 9 列；`NUMBER(9,0)` 未拆；
- [ ] Excel 1 BarChart 提示；
- [ ] PDF 无 Chrome 拦截；页面图；文本；下载；
- [ ] HTML Big5 正常；56 图无缺；去脚本；内联 CSS；下载；
- [ ] 四 Tab 可下载；清空缓存可重读；
- [ ] SiS `snow streamlit deploy` 成功；artifacts 齐全；Python 3.11；`get_active_session`；`SnowflakeFile` 读 Stage；`READ ON STAGE`；`pypdfium2` 降级；无 secrets；
- [ ] SiS 侧边栏 Stage 可改；本地 `data/` vs SiS Stage 都能跑；
- [ ] 无 `.venv`/`__pycache__`/`output`/secrets 提交；
- [ ] `source→transform→view`；`transform` 纯；`st.*` 边界；`sink→view`；无 DDD/Flink runtime/MVC 命名；
- [ ] 中文注释；README；`plan.md`；`snowflake.yml`；`pyproject.toml`；`.streamlit/config.toml`；`sql/setup_stage.sql` 齐。

---

## 13. Git / 分支

- 项目独立维护；`streamlit_app.py` 薄入口；
- `.gitignore`；不提交 secrets/`.venv`/`__pycache__`/`output/`/`.pytest_cache`；
- 当前 feature branch；**不直推 main**；commit → push；
- `github-infra`（Terraform `github_repository.test_data_lab`, `public`）**不在本项目代码提交内修改**；
- `plan.md` 架构计划随项目提交。

---

## 14. 扩展：更换数据源 / 处理 / 展示

- **更换数据源**：实现 `source.Source`（`read_bytes/read_asset/list_files/describe`），如 `S3Source`/`HttpSource`/`SnowparkTableSource`；只在 app wiring 选择；**transform/view 不动**；
- **更换处理逻辑**：替换 `transform/*` 纯函数或新增 transform；输出**同一 `model`**；**view 不动**；
- **不同展示**：同一 `model` → 不同 `view`；`st.tabs`/`st.navigation`/`st.Page`；导出 Markdown/HTML/PDF/CSV；**source/transform 不动**；
- **缓存**：`st.cache_data` 缓存取数 + 纯转换；`st.cache_resource` 缓存 session；清缓存；
- 先保持薄 `streamlit_app.py`；不必改 SiS `main_file`/`artifacts` 字段；新增模块加 artifacts。
