# Test Data Lab — Clean Architecture Refactor Plan / Current Blueprint

> **Branch**: `feature/sync-management-and-dashboard`.
>
> **Goal**: two independently understandable modules sharing one Snowflake Stage source of truth:
>
> 1. **Management / Control Plane** — Box remote metadata vs Stage metadata; show added / modified / unchanged / stage-only; explicitly sync changed remote files to Stage.
> 2. **Pure Display / Data Plane** — read Stage / local `data/`; parse + render CSV / Excel / PDF / Excel-HTML; no Box reads; no sync side effects.

---

## Current implemented structure

```text
test_data_lab/
├── streamlit_app.py
├── app.py                         # thin wiring; top tabs: sync management + Stage display
├── settings.py
├── README.md
├── plan.md
│
├── test_data_lab/
│   ├── application/
│   │   └── sync_use_case.py       # SyncUseCase / SyncDiff / SyncResult / FileChange
│   ├── domain/
│   │   ├── model.py               # emerging clean domain models
│   │   └── errors.py              # emerging domain errors
│   ├── model.py                   # active stable model; RawFile checksum metadata
│   ├── source/                    # concrete infrastructure adapters
│   │   ├── base.py
│   │   ├── box.py                 # Box API recursive metadata + content; remote `sha1`
│   │   ├── local.py               # local read + safe upload (local/test destination)
│   │   └── snowflake.py           # Stage LIST + read + `put_stream`; name normalization
│   ├── transform/                 # pure functions only; no st.*; no I/O
│   ├── presentation/
│   │   ├── sync_panel.py          # Management UI: scan diff → explicit confirm
│   │   └── stage_dashboard.py     # Pure Display UI
│   └── view/                      # rendering components for CSV / Excel / PDF / HTML / overview
│
└── tests/
    ├── test_sync_use_case.py
    ├── test_sync_panel.py
    ├── test_snowflake_stage_repository.py
    └── ... existing source / transform / app / Box tests
```

`infrastructure/` is reserved but concrete adapters currently live in `source/`; no duplicate rename is forced. Legacy `source→transform→view` remains inside Pure Display; `apply sync` is separate. `domain/` exists but full production model migration is not required for this refactor.

---

## Module A — Management

**Name**: `render_sync_management`.
**Application**: `SyncUseCase`.
**Remote repository protocol**: `list_files`, `read_bytes`. Box `BoxApiSource`.
**Stage repository protocol**: `list_files`, `read_bytes`, `upload_bytes`. Snowflake `SnowflakeStageSource`; `LocalDirSource` for local tests.

### Two-step user flow

1. **Scan** — call `SyncUseCase.scan_changes()`; no writes.
   * list remote recursively; list Stage; normalize relative names.
   * group remote files into `added`, `modified`, `unchanged`; Stage-only into `stage_only`.
   * render file name, size, modified time, checksum/reason.
2. **Confirm** — call `SyncUseCase.sync_files(diff.changed_names)`; no implicit scan side effects; `sync_changed()` = scan + sync convenience.
   * read remote bytes; `stage_repo.upload_bytes(name, data)`.
   * preserve nested `test_data.files/*`.
   * return `synced` + per-file `failed(name,error_type,message)`; **nothing silently swallowed**.
   * **no deletion** of Stage-only files; no remote deletion tracking.

### Metadata comparison

Ordered checks:

1. remote name absent → `added`.
2. sizes differ → `modified`.
3. verified checksum:
   * Box remote `checksum=sha1`, `checksum_algorithm=sha1`.
   * compute **SHA1 over current Stage bytes**; match → `unchanged`, mismatch → `modified`.
   * if shared checksum + algorithm are available, compare.
4. fallback to `last_modified` when checksum cannot be verified; remote newer / differing mtime according to available timestamps → `modified`, else `unchanged`.
5. report `stage_only`; no inferred remote deletion.

No secrets are rendered. No output claims checksum verification when only size/mtime fallback was used.

### Upload

```python
session.file.put_stream(
    io.BytesIO(data),
    stage_join(stage, safe_relative_name),
    auto_compress=False,
    overwrite=True,
)
```

Target `@DB.SCHEMA.STAGE/relative/path`. Local test upload uses safe paths under `data/`. Reject absolute paths / `..`. Do not require local disk in SiS.

---

## Module B — Pure Display

**Name**: `render_stage_dashboard`.
**Input**: `stage`, `is_sis` only. Stage name selection remains shared app wiring.
**Only reads** Snowflake Stage (`SnowflakeFile`, fallback `session.file.get_stream`) or local `data/`.
**Never reads Box; never calls `SyncUseCase`.**

Flow:

```text
source raw bytes + assets
      → transform pure functions
      → stable model
      → view st.* rendering
```

Tabs: **总览 / CSV / Excel / PDF / HTML**. Existing rendering and checks preserved. Cache uses existing `st.cache_data(ttl=300)`. Sync can call `st.cache_data.clear()`. Cache clearing + rerun reloads Stage.

---

## Environment

* **Local**: `LocalDirSource(DATA_DIR)`, Box → local sync only as test; Pure Display reads local `data/`.
* **SiS Container Runtime**: `SnowflakeStageSource(stage, session=get_active_session(), sis=True)`; Box → Snowflake Stage; Pure Display reads Stage. `main_file=streamlit_app.py`; artifact `test_data_lab/`; no secrets artifacts.
* **Box secrets**: `.streamlit/secrets.toml` local only / SiS secrets; fields `BOX_ACCESS_TOKEN` or `BOX_CLIENT_ID`, `BOX_CLIENT_SECRET`, `BOX_REFRESH_TOKEN`; `BOX_ROOT_FOLDER_ID`, `BOX_FILE_MAP_JSON`, `BOX_OAUTH_TOKEN_URL`, `BOX_API_BASE_URL`. Never print secrets.
* **Snowflake network**: default no arbitrary internet. Box requires Snowflake External Network Access / Egress integration for `api.box.com` (and Box OAuth endpoint if used), plus `GRANT`s. Not created by app.
* **Snowflake Stage grants**: read + write on target stage; database/schema usage. `PUT AUTO_COMPRESS=FALSE` patterns apply to Snowsight/CLI uploads; app `put_stream` uses `auto_compress=False`; `ALTER STAGE ... REFRESH` can refresh directory metadata where required.
* **Python / SiS**: `~=3.11.0`; local 3.12 development; Streamlit + `requests`, `pandas`, `openpyxl`, `pypdf`, `pypdfium2`, `streamlit[snowflake]`.

---

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m compileall -q streamlit_app.py app.py settings.py test_data_lab tests
```

Required regression coverage:

* added / modified / unchanged / stage_only.
* size, mtime, SHA1 match / mismatch, no false checksum match.
* only changed names synced; Stage-only not deleted; remote read name accuracy.
* per-file failure; no silent `pass`.
* nested `test_data.files/*`; path traversal rejected.
* Snowflake `LIST` name normalization; `put_stream` flags; checksum metadata when available.
* Pure Display no Box / no sync; existing CSV / Excel / PDF / HTML output + missing asset handling + app smoke tests.
* existing Box tests + secrets safety remain green.

---

## Non-goals

* No Flink runtime; no DDD overkill; no full rename from `source→transform→view` to a new framework; no `st.source/st.transform/st.view`.
* No remote-file deletion; no stage-only removal; no hidden auto-sync on rendering.
* No arbitrary internet claim; Snowflake external network access + grants must be configured.
* No secrets in git / artifacts / logs / cache keys.
