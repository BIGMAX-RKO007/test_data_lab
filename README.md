# Test Data Lab · 非结构化数据同步与实验台

`test_data_lab` 面向 **CSV / Excel / PDF / Excel-HTML** 等非结构化文件，提供两个清晰分离的 Streamlit 模块：

1. **外部元数据对比与同步管理（Management / Control Plane）**
   * Box API 远端元数据 vs Snowflake Stage（本地开发时 vs `data/`）现状。
   * 输出 **新增 added**、**修改 modified**、**无变化 unchanged**、**Stage 独有 stage_only**。
   * **先扫描差异，再由用户确认**；仅上传新增/修改文件；不自动删除 Stage 独有文件。
2. **Stage 数据展示（Pure Display / Data Plane）**
   * 只读取 Snowflake Stage / 本地 `data/`。
   * `source → transform → view`：读取原始字节 → 纯函数解析 → 渲染；**不连接 Box，不执行同步，不隐式读取外部元数据**。

---

## 架构

```text
[ Streamlit Presentation ]
  ├── render_sync_management      → Application SyncUseCase → Box Remote Repository + Stage Repository
  └── render_stage_dashboard     → Source Stage/Local → Transform → View

test_data_lab/
├── app.py                        # thin Streamlit wiring; two top-level tabs
├── application/
│   └── sync_use_case.py          # metadata diff + sync orchestration; no Streamlit
├── domain/                       # core models/errors; incremental migration
├── infrastructure/               # reserved; concrete adapters currently in source/
├── presentation/
│   ├── sync_panel.py             # management UI
│   └── stage_dashboard.py        # pure Stage data display UI
├── source/                       # infrastructure adapters
│   ├── base.py
│   ├── local.py                  # local data; test/local destination; path-safe upload
│   ├── snowflake.py              # Snowflake Stage list/read + put_stream upload
│   └── box.py                    # Box API recursive list + read; remote metadata incl. sha1
├── transform/                    # pure parsing/render prep; no st.*; no I/O
├── view/                         # rendering components for Stage data
└── model.py                      # stable intermediate model incl. checksum metadata
```

### Sync matching rules

* Match relative names (`test_data.files/...` included); normalize `\` / `/`.
* `added`: remote name absent in Stage.
* `modified`: remote/Stage size differs; or remote **SHA1** checksum differs from checksum computed from Stage bytes; or other verifiable checksum differs; or modification time appears newer / differs when checksum cannot be verified.
* `unchanged`: no detectable difference; verified SHA1 match takes priority over mtime.
* `stage_only`: Stage name absent remotely; reported, **not removed**.
* Checksum cannot be verified → fall back to available metadata; no false checksum equality claim.

### Sync write rules

* Only names returned in `added + modified` are passed to `sync_files`.
* `upload_bytes` writes remote bytes to Stage; Snowflake uses `session.file.put_stream(..., auto_compress=False, overwrite=True)`.
* Nested `test_data.files/*` assets are supported; path traversal is rejected.
* Per-file failures are returned in `SyncResult.failed`; one failed file does not silently discard other results.
* Streamlit caches are cleared after at least one file is synced.

---

## UI

Top-level tabs:

* **外部元数据同步管理**
  1. `扫描 Box 与 Stage 元数据差异`
  2. `确认同步新增/修改到目标 Stage` (disabled until changed items exist)
  * Shows added/modified/unchanged/stage-only details; result reports synced + failed.
* **Stage 数据展示**
  * Existing **总览 / CSV / Excel / PDF / HTML** tabs.
  * CSV + Excel consistency; UTF-8 BOM; section markers; embedded image/chart info; PDF rendering + fallback; Big5 HTML + asset inlining.
  * This module does not sync or read Box.

---

## Local development

```powershell
cd C:\Users\FX\Projects\test_data_lab
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

* Local source: `data/`.
* Local scan/sync destination: `data/` (for testing); production destination: Snowflake Stage.
* No Snowflake account is required for pure local display of existing `data/`.

### Box secrets (never commit real values)

`.streamlit/secrets.toml` (local only, git-ignored) or SiS secrets. Example fields: see `.streamlit/secrets.toml.example`.

```toml
BOX_ACCESS_TOKEN = ""
# or BOX_CLIENT_ID / BOX_CLIENT_SECRET / BOX_REFRESH_TOKEN
BOX_ROOT_FOLDER_ID = "0"
BOX_FILE_MAP_JSON = "{}"
```

No token/client secret is printed or used in cache keys. `.env` contains placeholders only; no real secrets.

---

## Tests / verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q streamlit_app.py app.py settings.py test_data_lab tests
```

Coverage includes SyncUseCase added/modified/unchanged/stage-only, SHA1 match/mismatch, selected sync, `sync_changed`, per-file failures, no-delete behavior, Snowflake LIST normalization, `put_stream`, path safety, app rendering, Stage display, and existing transform tests.

---

## Streamlit in Snowflake

* `snowflake.yml` `main_file: streamlit_app.py`; artifacts include `test_data_lab/`, `app.py`, `settings.py`, `pyproject.toml`, `.streamlit/config.toml`.
* In SiS, choose Stage name; Box → Snowflake Stage sync; then Stage display reads synced files.
* Required stage access (current role): read + write to target Stage; Box credentials via SiS secrets.
* **Snowflake cannot access arbitrary external internet by default.** Box API requires Snowflake **External Network Access / Egress integration** allowing `api.box.com` (and Box OAuth/upload endpoints if used); Box token endpoint shown by `BOX_OAUTH_TOKEN_URL`. This repository does not create network rules or grants.
* No `.streamlit/secrets.toml`, `.env`, `.venv`, output, cache, `__pycache__`, real token, or secret is uploaded.
* See `sql/setup_stage.sql`, `snowflake.yml`, `pyproject.toml`, `.streamlit/secrets.toml.example`, `plan.md`.
