# Test Data Lab — `source → transform → view` 重构计划（`plan.md`）

> **状态**：设计已梳理，**尚未实施任何代码改动**。本文是唯一事实来源；下一步按本文实施 → 测试 → **提交到新分支**。
>
> **项目**：`C:\Users\FX\Projects\test_data_lab`（已 `git init`，分支 `main`，公开仓库 `https://github.com/BIGMAX-RKO007/test_data_lab`，纳管 Terraform 资源 `github_repository.test_data_lab`，`C:\Users\FX\Projects\github-infra\test_data_lab.tf`）。
>
> **当前基线**：单文件 `streamlit_app.py`（~590 行）+ `snowflake.yml` + `pyproject.toml` + `.streamlit/config.toml` + `sql/setup_stage.sql` + `data/` + `.venv`（Streamlit 1.68.0 / Python 3.12.15 本地）；本地 `streamlit run` 已冒烟通过；**尚未 `snow streamlit deploy` 实测**。

---

## 0. 一句话结论

`test_data_lab` 最终要在 **Streamlit in Snowflake（SiS, Container Runtime）** 运行。**不做 DDD、不照搬 Flink runtime、不叫 MVC、不把"single file"当成"分层"**。采用 **`source → transform → view`** 三段式：

- **`source/`**：取数；读本地 `data/` 或 Snowflake Stage；取 CSS/`imageNNN.png` 等资产；**不解析**；
- **`transform/`**：**纯处理/业务逻辑**；bytes → 稳定 `model`；`decode_*` / `parse_*` / `build_*` / PDF 文本 / PDF 渲染 / CSV↔Excel 一致性；**无 `st.*`、无 I/O**；
- **`view/`**：展示；**把 Flink 的 `sink` 改名 `view`**；`st.tabs`/`st.metric`/`st.dataframe`/`st.pdf`/`st.iframe`/`st.download_button`；**只读 model/view-state；不取数、不解析、不改业务状态**；
- **薄 `streamlit_app.py` + `app.py`**：`app.py` 做 **wiring `source→transform→view`**、用户输入/事件、`st.session_state`、统一错误、`st.cache_*`、`st.rerun/st.stop`、`st.set_page_config(最前)`；**不做渲染细节、不写解析逻辑**；
- **横切**：`model.py`、`caching.py`（`st.cache_data`/`st.cache_resource`）、`settings.py`、`.streamlit/config.toml`、`st.secrets`、`snowflake.yml`、统一错误；
- 拆成**可导入包**，把 `source/` `transform/` `view/` 等**加进 `snowflake.yml` `artifacts`**；**`main_file: streamlit_app.py` 不变**。

---

## 1. 项目现状（基线）

- **应用**：`streamlit_app.py` 单文件，`st.set_page_config(page_title="Test Data Lab", page_icon="🧪", layout="wide")`，`st.title/st.caption`，**侧边栏**（SiS 显示 + 输入 `stage` + 清缓存按钮），**4 个 `st.metric`**，**5 个 `st.tabs`**：总览 / CSV / Excel / PDF / HTML。
- **单一文件里混着三层**（见 §6 耦合点）：
  - 取数 `read_bytes`、`normalize_stage`、`stage_join`、`detect_sis_session`/`get_active_session`、`SnowflakeFile`、全局 `SIS_SESSION`、`DEFAULT_STAGE`（**source**）；
  - 解析 `decode_text`、`parse_sectioned_rows`、`load_csv`、`load_excel`、`load_pdf`、`build_html_document`（**transform**）；
  - 渲染 `render_pdf`、`format_bytes`、`data_source_sidebar`、各 Tab 内联渲染、`st.download_button`（**view**）；
  - 装配/输入/错误 `st.set_page_config`、`st.*`、`st.error/st.stop/st.rerun`、`st.cache_data.clear()`（**app wiring**）；
  - 横切 `@st.cache_data(ttl=300)`、`st.cache_resource`、`MAX_*`、`SECTION_MARKERS`。
- **数据**：同一份 test_data 四格式：`data/test_data.csv`（UTF-8 BOM，第1行「テーブル」，第2行表头，「写真」「グラフ」分节）、`data/test_data.xlsx`（1 sheet + 1 BarChart）、`data/test_data.pdf`（1 页）、`data/test_data.htm`（Big5 frameset，真正渲染 `test_data.files/sheet001.htm`，56 PNG + `stylesheet.css` + `tabstrip.htm` + `filelist.xml`）。10 行 × 9 列 + 10 字段。
- **部署**：`snowflake.yml`（`definition_version: 2`, `type: streamlit`, `main_file: streamlit_app.py`, `title`, `query_warehouse: COMPUTE_WH`, `compute_pool: SYSTEM_COMPUTE_POOL_CPU`, `artifacts: [pyproject.toml, streamlit_app.py, .streamlit/config.toml]`）；`pyproject.toml`（`requires-python ~=3.11.0`, `streamlit[snowflake]`, `pandas`, `openpyxl>=3.1`, `pypdf>=4.0`, `pypdfium2>=4.0`）；`.streamlit/config.toml`（主题 light + `#0FDC78` + `snowflake.sleep=15`）；`sql/setup_stage.sql`。
- **原 README 验收**（第 9 节）：本地 `streamlit run` 正常；总览 CSV 10 / Excel 10 / PDF 1 / HTML 56；CSV↔Excel 一致；CSV 9 列 `NUMBER(9,0)` 不拆；Excel 1 BarChart；PDF 无 Chrome 拦截；HTML 无缺图；四 Tab 可下载；SiS Stage 可改。

---

## 2. 最终目标与非目标

### 目标
1. **最终运行在 SiS Container Runtime**（`snow streamlit deploy` 或 Snowsight 工作区「コンテナで実行」），**本地同一份代码可跑**（`streamlit run streamlit_app.py`）。
2. **`source → transform → view` 解耦** + 稳定 `model`；实现 **更换数据源 / 更换处理逻辑 / 不同展示逻辑**；**可单测**（`transform` 纯函数；view 可薄）。
3. **Streamlit 风格 + Flink 命名 `source/transform/view`**（**sink→view**；**不叫 MVC**；**不用 `source/transform/sink` 里的 sink**；**不做 DDD**；**不照搬 Flink runtime**；**不声称 Streamlit 官方有此方案**）。
4. **收敛横切**：缓存、错误、配置、会话、SiS/本地差异、`st.*` 边界。
5. **保留现有运行/部署入口**（`main_file: streamlit_app.py`；`streamlit run streamlit_app.py`）。

### 非目标
- 不复制 Flink 运行时/算子/状态/检查点/watermark/并行度；不引入常驻服务/队列/数据库。
- **不做 DDD**（无 bounded context/aggregate/domain event 全套；本应用领域薄）。
- **不叫 MVC / 不照搬 textbook MVC**（用户选 `source→transform→view`；**不声称 Streamlit 官方 MVC**）。
- **不声称 Streamlit 官方有 `source/transform/view` 方案**（官方无；这是我们自己的分层命名）。
- 不一上来拆十几个文件；**先逻辑分层（Phase A）再物理拆包（Phase B）**。
- 不改 `st.*` API 名、不改 SiS `snowflake.yml` 字段、不改 Snowflake 名（`Stage`/`SnowflakeFile`/`get_active_session`/`st.connection`/`st.cache_*`…）。
- 不为"像 Flink"而搬 runtime；**`sink` 只改名 `view`**。

---

## 3. 已回答的关键问题（结论）

### Q1. 最终产物还是要运行到 SiS
- **SiS Container Runtime**；`snow streamlit deploy`；`main_file: streamlit_app.py`；`query_warehouse: COMPUTE_WH`；`compute_pool: SYSTEM_COMPUTE_POOL_CPU`。
- **Python `~=3.11.0`**（本地 3.12 仅开发）；SiS 容器按 **`pyproject.toml` dependencies** 装 pip 包；`requirements-local.txt` 只本地；**`pypdfium2` 原生库**已考虑，失败**降级 `st.pdf`/文本**不崩。
- **文件来源**：本地 `data/` ↔ SiS **Snowflake Stage** `@TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE`；`SnowflakeFile.open(..., "rb")`；**不落盘**；`PUT ... AUTO_COMPRESS=FALSE`；`test_data.files/*` 保留子目录；`ALTER STAGE ... REFRESH`。**本地 `data/` 不自动进 SiS**。
- **会话/鉴权**：`get_active_session()` 复用当前角色，**不写 token**；权限 = 当前角色；`READ ON STAGE` + `USAGE ON DATABASE/SCHEMA` 等另行 `GRANT`。
- **SiS 特有**：`.streamlit/config.toml` `snowflake.sleep`（SiS 15min；本地报 `not a valid config option` 可忽略）；**无任意外网**；`st.pdf`/`st.iframe`；`streamlit[snowflake]`。
- **对架构**：环境差异（本地 vs SiS）**收敛到 `source` + app wiring**；`transform`/`view` 不感知环境；`session` 不全局。

### Q2. Streamlit 推荐单一文件？`artifact` 是什么？合规吗？麻烦吗？
- **单一文件不是硬性规则**：Streamlit 应用本质是 Python 脚本；最简单是单 `app.py`；**支持**本地模块、`pages/`（`st.navigation`+`st.Page`）、`st.components`。"推荐单文件"=**起步最省事**；**SiS 单文件 artifact 最少**；**不是合规要求、不是唯一正确结构**。
- **单一文件 ≠ 关注点分离**：可**单文件 + 划清 `source→transform→view`**，也可**薄入口 + 可导入包**；都能跑，只是**打包差异**。
- **`artifact`**：`snowflake.yml`（`definition_version: 2`, `type: streamlit`）`entities.<name>.artifacts` 列表 = **`snow streamlit deploy` 上传到 Snowflake 管理 stage 的文件/目录**，即**应用运行时需要的源码/资源**；`main_file` 从中取；`pyproject.toml`（pip `dependencies`）与 `.streamlit/config.toml` 也通过它带上；当前最小集 = `pyproject.toml + streamlit_app.py + .streamlit/config.toml`。
- **不是**权限开关、**不是** build 系统、**不改变** `GRANT`。
- **合规**：artifact 机制本身**没有额外合规开关**；**不把 secrets/token 放进 artifacts**（`.streamlit/secrets.toml`、`.snowflake/`… 进 `.gitignore`、不上传）；SiS `get_active_session`/`st.connection` 不需 token；**Snowflake 权限/治理另行落实**；组织级额外合规**需自行核实**。
- **麻烦吗**：不麻烦但**多一步**；单文件几乎零配置；拆包要**把模块加进 `artifacts`**，否则 SiS `import` 失败；可先 `snow streamlit deploy` **最小 SiS smoke**；自己代码打 wheel 作 pip 依赖**对本项目不必要**。

### Q3. 是否照搬 Flink 架构？是否 DDD？是否 MVC / MVVM / MVI？Streamlit 有没有自己的方案？
- **不照搬 Flink runtime**。Flink=流式**引擎**（DAG 算子、长时、checkpoint/state、watermark、exactly-once、connector vs format、external sink）。Streamlit=**交互 UI 脚本框架**，**每次交互从头 rerun**，view 输出是**渲染 UI + 下载**不离开应用。
- **只借 Flink 命名 `source/transform/...`**，并把 **`sink` 改名 `view`**：**`source → transform → view`**；**`source`/`transform`/`view` 是我们自己的层名，不是 `st.*` API**。
- **不做 DDD**；**不叫 MVC**；**不强行 MVVM / MVI**。**Streamlit 官方既不强制 `source/transform/view`，也不强制 MVC**；但**Streamlit 有自己的机制**（下）。
- **Streamlit 原生机制**：rerun、`st.cache_data(ttl)`、`st.cache_resource`、`st.session_state`、`st.form`、回调、`st.fragment`、`st.rerun/st.stop`、`st.set_page_config`、`st.navigation`+`st.Page`/`pages/`、`st.tabs`、`st.components`、`st.connection`/`st.secrets`、`st.download_button`、`.streamlit/config.toml`、**SiS `get_active_session`/`SnowflakeFile`/`st.pdf`/`st.iframe`**。
- **`main_file` + `pages/` + `st.navigation` 是 Streamlit 唯一结构性约定**；其余层名由项目选。

### Q4. 8 个耦合点 → 设计（见 §6 完整表）
- 都纳入 `source→transform→view` Design v1；**解法与命名无关**；**不用 Flink runtime / DDD 名**。

---

## 4. 架构设计：**`source → transform → view`**

```
source/  ──取数──▶  transform/  ──纯转换──▶  view/
  │                    │                       ▲
  │ 读 bytes/资产       │ → model               │ render(model); st.*
  ▼                    ▼                       │
 本地 data/          纯函数无 st/I/O            不取数/不解析
 Snowflake Stage                               不改业务状态
  ▲                                                 ▲
  └──────────── app.py (薄装配/wiring) ─────────────┘
        输入/事件 · st.session_state · 选 source · 调 transform · 交给 view
        统一错误 · st.cache_* · st.rerun · st.stop · st.set_page_config

model.py · caching.py(st.cache_*) · settings.py · .streamlit · snowflake.yml (SiS)
```

**三层（精确）**：

- **source（取数层）**：`source/`；`read_bytes`/`read_asset`/`list_files`；本地 `data/` vs SiS Stage（`SnowflakeFile`/`get_active_session`/`st.connection`）；**对应 `st.connection`，但包名叫 `source/`，不是 `st.source`**；不解析；不依赖 transform/view。
- **transform（转换层）**：`transform/`；**纯函数**；`decode_*`/`parse_*`/`build_*`；CSV/Excel 共用 `parse_sectioned_rows`；PDF 文本 vs PDF 渲染**分开**；输出稳定 **`model`**；**无 `st.*`、无 I/O**；**不是 Flink operator**；不做 DDL/sink 写库。
- **view（展示层，`sink`→`view`）**：`view/`；只读 `model`/view-state；`st.tabs`/`st.metric`/`st.dataframe`/`st.image`/`st.pdf`/`st.iframe`/`st.download_button`/`st.components.v1`；`st.Page`/`st.navigation`（可选）；**不取数、不解析、不改业务状态**；**不叫 `st.sink`/`st.view`**。
- **app（薄装配）**：`streamlit_app.py` 薄入口 → `app.py main()`；**wiring**；用户输入/事件；`st.session_state`；**选 `source`**；调 `transform`；交给 `view`；统一错误；缓存；`st.rerun`。**不要求 MVC Controller 命名。**
- **`st.*` 边界**：`st.*` **只在 `view` + app wiring**；`transform` 不碰 `st.*`；`source` 不碰 `st.*`（除 app 传入的 session/connection 对象）。

**依赖方向单向**：app → source / transform / view；view → model；transform → model；source →（无上游）。**环境差异（本地 vs SiS）只在 `source` + app wiring。**

---

## 5. 命名规范（**`source → transform → view`**；**sink→view**；**不用 DDD / 不叫 MVC**）

### 结构命名

| 角色 | 包名 | 说明 |
|---|---|---|
| **入口** | `streamlit_app.py`（薄）+ `app.py` | `main()`；`main_file` 不变 |
| **source** | **`source/`** | 取数；`read_bytes`/`read_asset`/`list_files`；local + Snowflake Stage；**不是 `st.source`**；与 `st.connection` 不同 |
| **transform** | **`transform/`** | 纯 `parse_*`/`build_*`/`decode_*`；无 `st.*`、无 I/O；**不是 `st.transform`** |
| **view** | **`view/`**（原 sink/rendering） | **`sink`→`view`**；渲染 `st.*`；`render_*`；`st.tabs`/`st.Page`/`st.components`；**不是 `st.view`/`st.sink`** |
| **model** | **`model.py`**（或 `models/`） | `Table/CsvDoc/ExcelDoc/PdfDoc/PdfRender/HtmlDoc/Warning/Result…`；**非 DDD aggregate** |
| **app/wiring** | `app.py`（+ 可选轻量） | wiring；输入/事件/`st.session_state`；错误；缓存；**不强制 MVC Controller** |
| **横切** | `caching.py`、`settings.py` | `st.cache_*`；**≠ `.streamlit/config.toml`** |

### 命名映射

| 不用 | 用 | 说明 |
|---|---|---|
| Flink `sink` | **`view`** | 你要的改名；输出层是 View，不写外部系统 sink |
| Flink `source` | **`source/`**（本文选择）| 取数；**不是 `st.source`**；也可叫 `connection/`，但本文 `source` |
| Flink `transform` | **`transform/`** | 纯转换；**不是 `st.transform`**；**不照搬 Flink operator** |
| `rendering/` / `views/` / `sinks/` | **`view/`**（本文）| 展示层 |
| `connections/`/`services/`（MVC 命名） | **`source/` + `transform/`** | 本文不叫 MVC；若想 MVC 见 §16 备注 |
| DDD 名（aggregate/entity/value-object/domain-event/bounded-context…） | `model + transform + source` | **不做 DDD** |
| `AssetReader` | `AssetLoader`/`asset` 参数 | 注入 `build_html` |
| `SIS_SESSION` | `session`；`st.cache_resource`；`get_active_session()` | 去全局可变 |
| `is_sis` | `sis`/`mode` | |
| `config.py` | `settings.py` + `.streamlit/config.toml` + `st.secrets` + `snowflake.yml` | `config` 撞名 |
| `cache.py` | `caching.py`；`st.cache_data`/`st.cache_resource` | |
| （保留）`load_*`/`parse_*`/`render_*` | 函数名非层名 | 现代码已有 |

### **不要改**的名字
- `st.connection`；`st.cache_data`/`st.cache_resource`；`st.session_state`；`st.Page`/`st.navigation`；`st.tabs`；`st.form`；`st.fragment`；`st.component`；`st.download_button`；`st.set_page_config`；`st.pdf`；`st.iframe`。
- Snowflake：`Stage`、`SnowflakeFile`、`get_active_session`、`st.connection("snowflake")`、`SYSTEM_COMPUTE_POOL_CPU`、`query_warehouse`。
- SiS `snowflake.yml`：`definition_version`/`type`/`main_file`/`query_warehouse`/`compute_pool`/`artifacts`；**`main_file: streamlit_app.py`**。
- `.streamlit/config.toml`（主题/`snowflake.sleep`）vs `settings.py`；`.streamlit/secrets.toml`（不 artifact、不入 git）。
- `st.tabs` 当前用法不必强行升级 `pages/`；`pages/` 可选；**`view/`（展示层）与 `pages/`/`st.Page`（页面）不同层**。
- **不要**用 `st.source`/`st.transform`/`st.view`/`st.sink`；**不要**把 `source/transform/view` 说成 Streamlit 官方名；**不要**混回 MVC/DDD/Flink runtime 名。

---

## 6. 8 个耦合点 → 设计对应（`source→transform→view` Design v1）

| # | 当前耦合点（证据） | 设计（`source→transform→view` + Streamlit 原生；解法不变） |
|---|---|---|
| **1** | **取数与转换耦合**：`load_csv/load_excel/load_pdf/build_html_document` 内部直接 `read_bytes(...)` | **`source` 取数→bytes；app 再调 `transform.parse_*`；换 `source` 不动 `transform`** |
| **2** | **转换内藏取数**：`build_html_document` 为内联 CSS/`imageNNN.png` 回调 `read_bytes` | `build_html(raw, name, asset: AssetLoader)`；**注入取资产**；`source` 提供 `read_asset`；资产缺失→**warning 不崩**；**transform 不直接取数** |
| **3** | **转换与 `st.cache_*` 耦合**：`@st.cache_data` 贴 `load_*`，key=`(stage,is_sis)` | `transform` 纯函数；**`st.cache_data` 外层 `caching.py`**；`st.cache_resource` 缓存 session；key=`raw+name+opts+version`；app 调 `st.cache_data.clear()`；**缓存内不 `st.*`** |
| **4** | **展示与转换混写**：Tab 内夹 `pd.DataFrame`+`st.*`；`render_pdf` 混渲染+回退 | **view** 只读 `model`；`pd.DataFrame` 转换归导出/轻适配；**PDF 渲染(transform) vs PDF 展示(view)**；`st.pdf→iframe` 回退归 view；**view 不改业务状态**；**`sink→view`** |
| **5** | **硬编码文件名/阶段**：`CSV_NAME/XLSX_NAME/PDF_NAME/HTML_NAME/HTML_ASSET_DIR/DEFAULT_STAGE/SECTION_MARKERS` | `settings.py` + `source` 配置；文件名/Stage/资产目录/分节标记/上限**参数化**；app 传入 |
| **6** | **全局可变/隐式上下文**：`SIS_SESSION` 全局；`st.set_page_config` 顶层副作用；`st.error/st.stop`；SiS/本地分支散落 | `AppContext`/`session` 显式；去 `SIS_SESSION`；`st.set_page_config` 只在 `main` 前；`st.*` 只在 **view + app wiring**；`st.stop` 只 app；**`st.session_state` app**；环境探测收敛到 `source`/app |
| **7** | **错误处理不一致**：CSV/Excel 塞 `dict["error"]`；PDF 塞 `render_error`；HTML 塞 `missing_images`；顶层 `try/except st.error+st.stop`；HTML 资产 `except: pass` | 统一 `SourceError/ParseError/RenderError`（或 `ConnectionError`）**或** `Result[T,Err]`；`Warning` 显式（`missing_images` 等）；**可降级(渲染/缺图/缺CSS) vs 不可降级(读不到源→app `st.error+st.stop`)**；不静默吞 |
| **8** | **转换混多种产物**：`load_pdf` 同时文本提取 + 页面渲染成 PNG（`pypdfium2` 可选 fallback） | `parse_pdf`（`pypdf` 文本/页数）与 `render_pdf_pages`（`pypdfium2` 独立可选、失败降级）**分开**；其他一次产多份也拆；**view 按需取** |

---

## 7. 核心抽象（接口）

```python
# source/base.py —— 取数层（包名 source；不叫 st.source；对应 st.connection）
class Source(Protocol):
    def read_bytes(self, name: str) -> bytes: ...        # 主文件 / 资产
    def read_asset(self, name: str) -> bytes: ...       # 额外资产（CSS/图片…），供 transform 注入
    def list_files(self) -> list[RawFile]: ...          # 本地 rglob / Snowflake LIST
    def describe(self) -> SourceInfo: ...               # 类型/位置/模式（本地 / SiS Stage）

AssetLoader = Callable[[str], bytes]                    # 注入给 build_html 的资产读取器

# transform/ —— 纯函数，产出稳定 model，无 st.*、无 I/O（不照搬 Flink operator）
def parse_csv(raw: bytes, name: str, opts: CsvOpts = ...) -> CsvDoc: ...
def parse_excel(raw: bytes, name: str) -> ExcelDoc: ...
def parse_pdf(raw: bytes, name: str) -> PdfDoc: ...
def render_pdf_pages(raw: bytes, scale: float = 2.0, max_pages: int = 10) -> PdfRender: ...
def build_html(raw: bytes, name: str, asset: AssetLoader) -> HtmlDoc: ...
def decode_text(data: bytes) -> tuple[str, str]: ...
def parse_sectioned_rows(rows: list[list[str]]) -> Table: ...

# view/ —— 展示层（sink→view；不叫 st.view/st.sink；只读 model，不解析、不取数）
def render_overview(...) -> None: ...
def render_csv(doc: CsvDoc, ...) -> None: ...
def render_excel(doc: ExcelDoc, ...) -> None: ...
def render_pdf(doc: PdfDoc, render: PdfRender | None, ...) -> None: ...
def render_html(doc: HtmlDoc, ...) -> None: ...

# app.py —— 薄装配
def main() -> None: ...        # st.*; wiring source→transform→view; events; cache; errors; st.rerun
```

---

## 8. 领域模型（`model`，稳定中间模型是关键；**非 DDD aggregate**）

- `DocBase`；`Table(headers, rows, sections, error)`（**CSV/Excel 共用**，原 `parse_sectioned_rows` 产物）；`Section(name, after_row)`；
- `CsvDoc(raw, text, encoding, headers, rows, sections, error)`；
- `ExcelDoc(raw, sheets)`；`Sheet(title, headers, rows, sections, max_row, max_column, images, charts, error)`；
- `PdfDoc(raw, pages, text)`（**文本/页数**）；`PdfRender(page_images, render_error)`（**渲染**，与 `PdfDoc` 分开）；
- `HtmlDoc(raw, document, encoding, embedded_images, missing_images, missing_details, warnings)`；
- `Warning`；`Result[T, Err]`；`RawFile(name, size, last_modified)`；
- `AppContext(source, config, session, cache, theme, ...)`。**环境差异不渗透到 transform。**

---

## 9. 缓存设计（`st.cache_*`，SiS 也成立）

- `@st.cache_data(ttl=300, show_spinner=False)` 缓存**纯 `transform` 输出**或**`source` 取数**；key=`raw bytes + name + opts + parser_version`；**参数可哈希**；**缓存函数内不调 `st.*`**；不缓存会被外部改的 mutable。
- `@st.cache_resource` 缓存 **Snowpark `session`/连接**（`get_active_session` 结果）。
- app 侧边栏"清空缓存并重新读取"=`st.cache_data.clear()` + `st.rerun()`（保留）；`st.cache_resource.clear()`。
- **SiS**：Stage 更新→`ALTER STAGE ... REFRESH` + 清缓存；TTL 300 与 `snowflake.sleep=15min` 休眠协调。
- 当前 `load_csv/load_excel/load_pdf/build_html_document/read_bytes` 上的 `@st.cache_data(ttl=300)` 要**移到外层 `caching.py`**，`transform` 变纯。

---

## 10. 错误模型（统一；**app 呈现，source/transform 抛出，view 不吞**）

- `SourceError`（读不到源/权限/Stage 不存在；或 `ConnectionError`）→ app `st.error + st.stop`。
- `ParseError`（找不到表头/坏文件）→ **类型化 + 部分降级**（保留 `error` 精神但不再散乱字符串）。
- `RenderError`（PDF 渲染等）→ **可降级**：`st.pdf`/iframe/仅文本；**不崩**。
- `Warning`（HTML 缺图/缺 CSS 等）→ **显式展示，不静默 `pass`**。
- app 统一 `try/except` + `st.error`；**source/transform 抛类型化异常 或返回 `Result`**；消除 `dict["error"]`/`render_error`/`missing_*` 三套并存 + `except: pass`。
- **可降级 vs 不可降级** 在类型/文档里写清。

---

## 11. SiS 打包与部署（最终产物视角；**与 `source/transform/view` 正交**）

### 11.1 `snowflake.yml`（拆包后；**不改 SiS 字段**）

```yaml
definition_version: 2
entities:
  test_data_lab:
    type: streamlit
    main_file: streamlit_app.py        # 薄入口；不变
    title: "Test Data Lab"
    query_warehouse: COMPUTE_WH
    compute_pool: SYSTEM_COMPUTE_POOL_CPU
    artifacts:
      - streamlit_app.py
      - app.py
      - settings.py
      - pyproject.toml
      - .streamlit/config.toml
      - test_data_lab/                 # source/ transform/ view/ model.py caching.py ...   （sink→view）
      # 不把 secrets.toml / token 放进 artifacts；SiS 用 get_active_session / st.connection；GRANT 另配
```

- **`artifacts` 只管打包，不管合规**；**新包目录 `source/transform/view` 必须加进 `artifacts`**，否则 SiS `import` 失败。
- **单文件 Phase A 阶段**：保持现 `artifacts` 即可；**Phase B 拆包后**再加包目录。
- **不上传 secrets**；`.gitignore` 排除 `.venv/`/`.streamlit/secrets.toml`/`.snowflake/`；本地 `data/` 通常不进 SiS（SiS 用 `source`→Stage）。

### 11.2 `pyproject.toml`
`requires-python ~=3.11.0`；`dependencies = ["streamlit[snowflake]","pandas","openpyxl>=3.1","pypdf>=4.0","pypdfium2>=4.0"]`；`name=test-data-lab`。**本地 `requirements-local.txt` 不用于 SiS**；**不要把本地-only 包当 SiS 依赖**。`pypdfium2` 失败有降级。

### 11.3 `.streamlit/`
`config.toml`：主题 + `snowflake.sleep`（SiS 15；本地忽略）；`secrets.toml`：**本地 only，不 artifact、不入 git**；SiS 用 `get_active_session`/`st.connection`。

### 11.4 Snowflake Stage + 权限（`sql/setup_stage.sql`，已有模板）
`CREATE DATABASE/SCHEMA/STAGE`（`DIRECTORY ENABLED`, `SNOWFLAKE_SSE`）；`PUT ... AUTO_COMPRESS=FALSE OVERWRITE=TRUE`；`test_data.files/*` 保留；`ALTER STAGE ... REFRESH`；`LIST`；**`GRANT USAGE ON DATABASE/SCHEMA`, `GRANT READ ON STAGE`**；`PUT` 仅 SnowSQL/CLI。**与 artifact 无关，另行授予。**

### 11.5 SiS 启动/部署
`snow streamlit deploy`；或 Snowsight 工作区选「コンテナで実行」放 `streamlit_app.py`+`pyproject.toml`+`.streamlit/config.toml`+包目录→Deploy（`COMPUTE_WH`）；默认 Stage `@TEST_DATA_DB.TEST_DATA.TEST_DATA_STAGE`，侧边栏可改；**权限继承当前 Snowflake 用户**；本地 `streamlit run streamlit_app.py`（Snowpark 未装→`get_active_session=None`→本地 `data/`）。

---

## 12. 目标目录结构（Phase B 后；现在仍是单文件，仅作目标）

```
test_data_lab/                 # 项目 + 可导入包（与外层目录同名；SiS 加进 artifacts）
├── streamlit_app.py           # 薄入口；main_file 不变
├── app.py                     # app wiring: st.*; st.navigation/st.tabs; 输入/事件; source→transform→view; 错误; 缓存
├── settings.py                # 常量/类型化配置（≠ .streamlit/config.toml）
├── pyproject.toml
├── requirements-local.txt     # 本地 only
├── snowflake.yml              # SiS；artifacts 带齐
├── .streamlit/
│   ├── config.toml            # 主题 + snowflake.sleep
│   └── secrets.toml           # 本地 only；不 artifact；不入 git
├── .gitignore                 # .venv/ __pycache__/ secrets…
├── sql/setup_stage.sql
├── data/                      # 本地样例（SiS 不自动带）
│   ├── test_data.csv / test_data.xlsx / test_data.pdf / test_data.htm
│   └── test_data.files/…
├── test_data_lab/             # ← 可导入包
│   ├── __init__.py
│   │   # ── source ──
│   ├── source/ (base.py local.py snowflake.py)               # 取数
│   │   # ── transform ──
│   ├── transform/ (decode.py tables.py csv.py excel.py pdf.py pdf_render.py html.py)  # 纯转换
│   ├── model.py                                              # 稳定模型
│   │   # ── view (sink→view) ──
│   ├── view/ (tabs.py pdf.py …)                              # 渲染；可选 pages/ components
│   │   # ── 横切 ──
│   └── caching.py
├── tests/                     # transform 纯函数单测 + source fake + view smoke + app e2e
└── plan.md                    # 本文档
```

---

## 13. 测试与验收（Definition of Done）

### 13.1 保留原 README 验收（回归基线）
本地 `streamlit run streamlit_app.py` 正常；总览 **CSV 10 / Excel 10 / PDF 1 / HTML 56**；**CSV↔Excel 一致**；CSV 9 列 `NUMBER(9,0)` 不拆；Excel 1 BarChart 提示；PDF 无 Chrome 拦截；HTML 无缺图；四 Tab 可下载；`snowflake.sleep` 本地提示可忽略；**SiS 侧边栏 Stage 可改**。

### 13.2 `source→transform→view` 分层后新增测试
- **`transform` 纯函数单测**（不需 Streamlit runtime）：`parse_sectioned_rows`、`parse_csv/excel/pdf`、`build_html`（**Big5、缺图、缺 CSS、56 图内联、去脚本、`<meta charset>`→utf-8、`test_data.files` 子页**）、`decode_text`（`utf-8-sig/big5/...` 顺序 + `replace` 兜底）、`render_pdf_pages` **fallback**、`parse_pdf` 文本与渲染**分开**、CSV↔Excel 一致性。
- **`source`**：`LocalDirSource` 临时目录；`SnowflakeStageSource` 用 **fake session**（不连真 Snowflake）；`read_asset`；`PUT AUTO_COMPRESS=FALSE` 约定；本地 `data/` vs SiS Stage。
- **`view`**：小模型渲染冒烟；`render_pdf` `st.pdf→iframe` 回退；**view 不解析/不取数/不改业务状态**；`st.download_button`。
- **app wiring**：输入→source→transform→view；**`st.cache_*` 行为**；**缓存清除**；**错误 `st.error+st.stop`**；`st.session_state`；`st.set_page_config`。
- **app 端到端**：本地 + **SiS**。
- **结构自检**：**`source→transform→view`**；无 Flink runtime；无 DDD；`transform` 无 `st.*`/I/O；`st.*` 仅 **view + app wiring**；`st.set_page_config` 仅 `main` 前；`main_file` 不变；**`sink→view`**；`main_file: streamlit_app.py`。

### 13.3 SiS smoke test（Q1/Q2 验证）
`snow streamlit deploy` 成功；**artifacts 齐全无 `import` 失败**；**Python 3.11**；`streamlit[snowflake]`/`pypdfium2` 装上；`get_active_session`；`SnowflakeFile` 读 Stage；**Stage 权限**；`test_data.files` 56 图；`pypdfium2` 失败降级 `st.pdf`；**无 secrets 上传**。

### 13.4 本轮之前已验证（基线，非本次改动）
项目已 `git init` + 公开仓库 + 72 文件提交；SnowflakeBlog 里 test_data_lab 已移出；**github-infra Terraform** `github_repository.test_data_lab`（`public`）apply 成功；**本地 `streamlit run` 冒烟 200 + 无 app 错误**；**`.venv` 重建** Streamlit 1.68.0 + console script + activate 路径正确；**`plan.md` 已保存**。

---

## 14. 落地节奏 + 实施 / 测试 / 提交新分支

### Phase
- **Phase 0**：保持单文件 + 现 `snowflake.yml`；**SiS 最小 `snow streamlit deploy` smoke**，确认 Container Runtime/3.11/`pypdfium2`/Stage 权限/`artifacts` 基线。
- **Phase A（逻辑分层，仍单文件；`source→transform→view` 划边界）**：`st.*` 收敛 **view + app wiring**；**transform 抽纯函数**；**`source` 注入**（尤其 `build_html` 的 `AssetLoader`）；**PDF 拆文本 vs 渲染**；**统一错误**；**配置集中 `settings.py`**；**去 `SIS_SESSION`**；**`st.cache_*` 外移**；**source/transform/view 命名清晰**；**sink→view**。**不改 artifacts。**
- **Phase B（物理拆包）**：拆 **`source/ transform/ view/ model.py caching.py`** + 薄 `streamlit_app.py`+`app.py` + `settings.py`；**更新 `snowflake.yml artifacts`**；**补 `tests/`**；**SiS 再实测**。
- **Phase C（Streamlit 原生增强）**：`st.navigation`/`st.Page`、`st.fragment`、`st.form`、`st.connection`、`st.cache_*` 细化、多页/不同 view，按需；**不改回 sink / 不混 MVC / 不上 DDD**。

### 下一步（你说"OK 开始实施"后执行）
1. **`git checkout -b feature/source-transform-view`**（从 `main`；**新分支**，不直推 `main`）。
2. 按本文 **Phase → Phase A → Phase B** 实施；保留薄 `streamlit_app.py`；**`source→transform→view`**。
3. **`git add` + 本地 diff review**（确认无 `.venv`/secrets/`__pycache__`/旧 Flink runtime/DDD 名/`sink` 残留/旧硬路径）。
4. **测试**：§13 单测 + 本地 `streamlit run` + §13.1 验收 + **SiS `snow streamlit deploy` smoke**；**失败不当作完成**，如实报告。
5. **提交到新分支**（不 commit 到 `main`；**不**把 secrets/`.venv`/`state.json`/`terraform.tfvars` 带进；**本文 `plan.md` 随分支提交**）；**不自动 push/merge**，除非另行确认；（可选）开 PR。
6. **github-infra Terraform 不变**；如需分支保护 `protect=true`/纳管 `managed_repositories`，**另行确认后**再动 `github-infra`。

---

## 15. 明确不要改的名字（避免误伤）

- **不要**把 `st.connection` 叫 `st.source`；**不要**改 `st.cache_data/cache_resource`；**不要**把 `st.Page/st.navigation` 叫 `view/sink`；**不要**有 `st.view`/`st.sink`/`st.transform`/`st.source`。
- **`source→transform→view` 是我们自己的层名，不是 Streamlit 官方 API；不声称 Streamlit 官方有此方案。**
- **不要**改 Snowflake `Stage/SnowflakeFile/get_active_session/st.connection/...`；**不要**改 SiS `snowflake.yml` 字段；**`main_file` 仍是 `streamlit_app.py`**。
- **不要**把 `.streamlit/config.toml` 与 `settings.py` 混；**不要**把 `st.tabs` 强行改 `pages/`（可选）。
- **不要**搬 Flink **runtime**；**`sink` 只改名 `view`**；**不要**用 DDD 名；**`artifacts`** 不是权限/合规开关；**不上传 secrets**。
- **保留**现有 `load_*`/`parse_*`/`render_*` 函数名；**`view`（展示层）与 Streamlit `pages/`/`st.Page`/`st.component` 不同层**。

---

## 16. 诚实限定

- **`source → transform → view` 借 Flink 的命名/分层，但不是照搬 Flink runtime**；**不是 DDD**；**不叫 MVC**；**`sink` 改名 `view`**；**不是百分百 textbook 任何架构**。
- **Streamlit 官方不强制 `source/transform/view`，也不强制 MVC**；官方只给 `st.*` + rerun + `st.cache_*` + `st.session_state` + `st.connection` + `st.Page/pages` + `st.component` + `main_file`/`artifacts`（SiS）；**"没有官方方案"=我们自己选名，不是不能做**。
- **`st.*` 只在 view + app wiring；transform 纯；source 只取数；app 薄装配。**
- **`artifacts` 只管打包，不管合规**；**不传 secrets** + Snowflake `GRANT` + 治理**另行落实**；组织级额外合规**需自行核实**。
- **本轮仅改 `plan.md`，未实施代码、未建分支、未部署、未 commit**；**本文基于已读取的真实代码/配置 + 已讨论内容**；**SiS `snow streamlit deploy` 尚未本轮实测**。
- **备注**：若你更想要 **MVC 命名**（`models/services/connections` + `views/components/pages` + `controllers`），可以改回 MVC 版；但**当前你选的是 `source→transform→view`**。

---

## 17. 开放问题（实施前/中确认）

1. **Phase A 先单文件划 `source→transform→view` 边界**，还是直接 **Phase B 拆包**？（推荐 A→B。）
2. 当前 **`st.tabs`** 保持，还是升级 **`st.navigation` + `st.Page` + `pages/`**？（默认保持 `st.tabs`。）
3. **source 包名 `source/`** 还是 `connection/`？（本文 `source/`；`st.connection` 仍是 API 名。）
4. **view 包名 `view/`** 还是 `views/`？（本文 `view/`；你要求 `sink→view`。）
5. **model 单文件 `model.py`** 还是 `models/` 目录？（推荐 `model.py` 或 `models/`，保持一致。）
6. `model` 类型用 **dataclass** 还是 **pydantic**？（推荐 dataclass，少依赖。）
7. 错误用 **`Result`** 还是 **类型化异常**？（保持一致；app 统一 `st.error+st.stop`。）
8. SiS `artifacts` 用 **目录 glob** 还是**显式文件**？（以 `snow` 文档为准；当前显式列表。）
9. `data/` 是否随 SiS artifact 带？还是 SiS **只读 Stage**？（推荐 SiS 只读 Stage；本地 `source` 用 `data/`。）
10. `github-infra` 是否在本轮加 `protect=true`/纳管 `test_data_lab`？（**另行确认，不在本次改动**。）
11. 新分支名？（推荐 `feature/source-transform-view`。）

---

## 附录：当前文件 → `source→transform→view` 目标位置（Phase B 映射，仅供参考）

| 现在（单文件 `streamlit_app.py`） | 目标 |
|---|---|
| `st.set_page_config`/`st.title`/`st.tabs`/sidebar/`st.*` 顶层/`st.rerun/st.stop` | `app.py main()` app wiring |
| `data_source_sidebar` | app wiring + `view/` 片段 |
| 用户输入 `stage`/`st.session_state`/`st.form`/回调/`st.query_params` | app wiring |
| `DEFAULT_STAGE/.../MAX_*/SECTION_MARKERS` | `settings.py` |
| `read_bytes`（本地 `data/` vs `SnowflakeFile`） | **`source/`** base+local+snowflake |
| `normalize_stage/stage_join` | `source/snowflake.py` |
| `get_active_session`/`SIS_SESSION`/`detect_sis_session` | `source/snowflake.py` + app `session()`（`st.cache_resource`） |
| `decode_text` | `transform/decode.py` |
| `parse_sectioned_rows` | `transform/tables.py` |
| `load_csv` | `transform/csv.py parse_csv` + `source` 取数 + `caching` |
| `load_excel` | `transform/excel.py parse_excel` |
| `load_pdf`（文本 + 渲染混） | `transform/pdf.py parse_pdf` + `transform/pdf_render.py render_pdf_pages` |
| `build_html_document`（内部取 CSS/图） | `transform/html.py build_html(..., asset=AssetLoader)` |
| `render_pdf`（`st.pdf→iframe`） | `view/pdf.py` |
| `format_bytes` | `view/` 或 `transform` 小工具 |
| 各 Tab 渲染 | `view/tabs.py`（`render_overview/csv/excel/pdf/html`）+ optional `view/` components |
| `st.download_button` | `view/`（不叫 sink） |
| `@st.cache_data(ttl=300)` | `caching.py`（`st.cache_data`）+ `st.cache_resource` |
| `st.cache_data.clear()+st.rerun()` | app wiring（清缓存按钮） |
| `st.error/st.stop` | app 统一 + 类型化异常/`Result` |
| `streamlit_app.py` | 薄入口 + `app.py` + `test_data_lab/` 包 |
| `snowflake.yml` | 保留字段；**`artifacts` 加 `source/transform/view` 包目录** |
| `pyproject.toml` | 不变（3.11 + SiS deps） |
| `.streamlit/config.toml` | 不变（主题 + `snowflake.sleep`） |
| `sql/setup_stage.sql` | 不变（Stage + PUT + GRANT 模板） |
| `.gitignore` | 加包/缓存/secrets 排除 |
