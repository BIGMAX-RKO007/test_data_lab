# Meeting Pack · Snowflake Stored Procedure + Task

> **主题**：Box 非结构化数据 → Snowflake Stage → Streamlit pure display
> **推荐方案**：Snowflake Stored Procedure + Task
> **原始报告**：[snowflake-box-stage-sync.md](../snowflake-box-stage-sync.md)
> **建议时长**：15–20 分钟 + Q&A
> **听众**：Snowflake / Box / data engineering / app teams
> **产物**：可直接讲的 slide outline + speaker notes + diagrams + discussion questions + printable summary + references

---

## 0. 会议目标

### 要确认的业务结论

1. 非结构化 Box 文件可以稳定同步到 Snowflake Stage；但可靠性来自 **scan + retry + checksum + concurrency + verification + audit**，不是只配置 external network。
2. 业务拆分为两个职责：
   ```text
   Sync: Box → Snowflake Stage
   Render: Snowflake Stage → transform → view
   ```
3. 推荐 `Snowflake Python Stored Procedure + Snowflake Task`；
4. 需要评估原生 `Snowflake Openflow Connector for Box` 是否已能满足 raw mirroring；
5. 不能连接 Box 时选择 external scheduler；
6. 只同步 added / modified；**no remote deletion；no stage-only deletion；no automatic rename tracking**。

### 会议 agenda

```text
3 min   Background + business goal
4 min   Recommended architecture
4 min   Sync matching + reliability
3 min   Alternative solutions
4 min   Current repo + rollout
4 min   Risks + Q&A + decisions
```

### 需要会后拍板

- [ ] 选择 `Stored Procedure + Task`、`Openflow Connector for Box` 或 `External scheduler`。
- [ ] 确认 periodic scan interval。
- [ ] 确认 file type / size / folder scope。
- [ ] 确认 checksum matching policy。
- [ ] 确认 no-delete policy。
- [ ] 确认 rename / remote-deletion policy。
- [ ] 确认 verification + audit requirements。
- [ ] 确认 concurrency / retry / timeout requirements。

---

# 1. Slide Deck Outline

> 每页建议只表达一个完整观点；**visual** 是建议配图；**speaker notes** 是演讲备注。
> Headline 本身应该是可独立成立的 claim，不只是 label。

---

## Slide 1 · Box 非结构化数据需要一条可靠、可验证的进入 Snowflake 的管道

**Visual**

```mermaid
flowchart LR
    B[Box folder] -->|scan + download| S[Snowflake Stage]
    S -->|read raw files| R[render / transform]
    B -. scheduled scan .-> S
```

**Key copy**

- 问题不是“能否读 Box”，而是**持续发现 added / modified → raw sync → verify → render**。
- Snowflake Stage 保存原始非结构化文件；不要求先转成结构化表。
- Streamlit 只负责展示；sync 与 rendering 分离。

**Speaker notes**

> 今天不是讨论某个 parser，而是确认数据进入 Snowflake 的架构。Box 是源，Snowflake Stage 是 raw file source of truth，Streamlit 是 rendering。同步需要定期、幂等、可验证。

**Discussion**

- 哪些 Box folder / files 必须进 Snowflake？
- 要求 raw mirroring，还是 document AI / search？

---

## Slide 2 · 两个模块：Sync Management + Pure Display

**Visual**

```mermaid
flowchart TB
    subgraph Control[Control Plane · Sync Management]
      Scan[Scan Box + Stage metadata]
      Diff[Diff added / modified / unchanged / stage_only]
      Sync[Sync added + modified]
    end

    subgraph Data[Data Plane · Pure Display]
      Source[Read Stage raw bytes + assets]
      Transform[Pure transform]
      View[Streamlit render]
    end

    Scan --> Diff --> Sync
    Sync --> Source
    Source --> Transform --> View
```

**Key copy**

| Module | Responsibility |
|---|---|
| **Sync** | Box scan / Stage scan / diff / download / upload / verify / audit |
| **Render** | source / transform / view；CSV、Excel、PDF、HTML；no Box；no sync |

**Speaker notes**

> Single Responsibility 的关键不是把代码拆得更多，而是让每个模块只回答一个问题。Sync 不 render；render 不 sync；render 不连接 Box。

**Discussion**

- 哪些现有 Streamlit `render_sync_management` 逻辑应迁出？

---

## Slide 3 · Recommended architecture: Snowflake Stored Procedure + Task

**Visual**

```mermaid
flowchart LR
    T[Snowflake Task\nschedule + trigger] --> P[Snowflake Python Stored Procedure\nBox→Stage sync]
    P --> B[(Box API\nrecursive folder scan + content)]
    P --> L[List / read Snowflake Stage]
    P --> U[Upload raw file\nto Snowflake Stage]
    P --> M[(Snowflake synced metadata + audit)]
    S[Snowflake Stage\nraw files + nested assets] --> R[Streamlit in Snowflake\npure rendering]

    U --> S
    B -. sha1 / size / modified_at / id .-> P
    L -. existing files .-> P
```

**Key copy**

- **Stored Procedure**：真正的 sync logic。
- **Task**：定时 `CALL` procedure；不做 rendering。
- **Snowflake Stage**：raw output + nested assets。
- **Streamlit**：只读取 Stage。

**Speaker notes**

> Procedure 可以访问 Box API，在 Snowflake-managed handler 中下载 raw bytes 并 `session.file.put_stream(...)` 到 Stage；Task 定期触发。不需要 Streamlit 常驻。不需要把 raw file 先转成 structured table。

**Decision**

```text
Recommended custom scheme
```

---

## Slide 4 · Procedure responsibilities

**Visual**

```mermaid
flowchart TB
    A[Acquire run lock] --> B[List Box recursively]
    B --> C[List Stage]
    C --> D[Load synced metadata]
    D --> E[Match name + path]
    E --> F{Diff}
    F -->|added| G[Download + upload]
    F -->|modified| G
    F -->|unchanged| H[Skip]
    F -->|stage_only| I[Report only; no delete]
    G --> J[Verify size + checksum]
    J --> K[Update synced metadata + audit]
    K --> L[Release lock + return per-file result]
    H --> L
    I --> L
```

**Key copy**

- `added + modified + unchanged + stage_only`.
- per-file `synced / failed`; no silent `pass`.
- only `added + modified` trigger download + upload.
- `no-delete`; no rename tracking.

**Speaker notes**

> 推荐 `synced_files` 保存上次成功同步的 remote `sha1` / `size` / `modified_at`；`sync_runs` + `sync_run_files` 记录每次运行。对于每个失败文件，记录 sanitized error；失败不标记 synced。

**Discussion**

- Full periodic rescan，还是 Box webhooks + periodic reconciliation？

---

## Slide 5 · 如何准确判断“修改”？

**Visual**

```mermaid
flowchart TD
    N[Same name + type=file] --> S{Size changed?}
    S -->|yes| M[modified]
    S -->|no| H{Remote sha1 available?}
    H -->|yes| C{remote sha1 == last synced sha1?}
    C -->|no| M
    C -->|yes| U[unchanged]
    H -->|no| T{modified_at / size clue?}
    T -->|changed| M
    T -->|no| U
```

**Key copy**

| Signal | Meaning |
|---|---|
| name absent in Stage / synced metadata | added |
| size differs | modified |
| remote `sha1` differs | modified |
| remote `modified_at` changes | modified if checksum cannot verify |
| remote `sha1 == last synced sha1` + Stage exists + verified | unchanged |
| name in Stage only | stage_only; reported; not deleted |

**Speaker notes**

> Box 提供 `sha1`, `size`, `modified_at`, `id`. `sha1` 优先；`mtime + size` 轻量但可能漏掉 same-size edit；Snowflake `LIST.md5` 不能当 Box `sha1`. 可先看 `synced_files.remote_sha1`, 再 read-back verify Stage content。

**Discussion**

- 是否接受“metadata scan only”，还是要 checksum verification？

---

## Slide 6 · What is uploaded?

**Visual**

```mermaid
flowchart LR
    BoxFile[Box raw file] --> Download[Raw bytes]
    Download --> Temp[optional temp upload]
    Temp --> Verify[size + sha1]
    Verify --> Replace[replace / overwrite target]
    Replace --> Stage[Snowflake Stage target path]

    Root[Box monitored root] --> Relative[relative path]
    Relative --> Stage
```

**Key copy**

- `stage_name + stage_path_prefix + remote_relative_name`.
- `test_data.files/*`, CSS, images, nested HTML assets, PDF, XLSX, etc.
- `auto_compress=false`; `overwrite=true` for modified.
- `PUT AUTO_COMPRESS=FALSE`; Snowpark `put_stream(auto_compress=False, overwrite=True)`.
- Reject `..`, absolute path, invalid names.
- `raw bytes`; no text re-encoding; no transformation.

**Speaker notes**

> HTML rendering needs sibling `test_data.files`; Excel HTML needs `sheet001.htm`, `stylesheet.css`, images; PDF / XLSX are binary. 不要为了同步而先做渲染。rendering happens after raw file lands in Stage.

**Discussion**

- 要 atomic replace 吗？old version backup / temp + verify + replace？

---

## Slide 7 · Reliability controls

**Visual**

```mermaid
flowchart TB
    R[Retry transient errors\n429 / 503 / timeout / 202\nRetry-After + backoff + jitter] --> Q[Idempotent rescan]
    Q --> L[Run lock + concurrency protection]
    Q --> C[Race check\ndownload checksum + remote version]
    Q --> V[Verify\nsize + SHA1 read-back]
    Q --> A[Atomic replace if required]
    Q --> U[Audit + sanitized errors + alerting]
```

**Key copy**

1. **Retry** transient Box + network errors; honor `Retry-After`.
2. **Timeouts**：procedure + Box + task.
3. **Run lock**：no concurrent sync of same Stage file.
4. **Race**：remote may change between scan / download / replace.
5. **Checksum**：downloaded SHA1 == remote SHA1; read-back SHA1 == remote SHA1.
6. **State commit**：only after upload + verify + per-file result.
7. **Audit**：run id、file、remote sha1、size、status、retry、error sanitized.

**Speaker notes**

> Snowflake external access best practices explicitly say retries / exceptions are handler responsibility. Schedule `NO_OVERLAP` prevents overlapping Task runs but does not replace procedure run lock for manual / other concurrent triggers.

**Risk discussion**

- Which failures are retried vs permanently failed?

---

## Slide 8 · Task scheduling

**Visual**

```mermaid
flowchart LR
    Schedule[SCHEDULE\n5 MINUTES / CRON] --> Task[Snowflake Task]
    Task --> Call[CALL sync_box_to_stage(@STAGE)]
    Call --> Result[sync_runs + sync_run_files + per-file result]
    Result --> Monitor[TASK_HISTORY + audit + alerting]
```

**Key copy**

```sql
CREATE OR REPLACE TASK sync_box_to_stage_task
    WAREHOUSE = COMPUTE_WH
    SCHEDULE = '5 MINUTES'
    OVERLAP_POLICY = NO_OVERLAP
    USER_TASK_TIMEOUT_MS = 3600000
    SUSPEND_TASK_AFTER_NUM_FAILURES = 5
AS
    CALL sync_box_to_stage('@MY_DB.MY_SCHEMA.MY_STAGE');

ALTER TASK sync_box_to_stage_task RESUME;
```

**Speaker notes**

> Snowflake `CREATE TASK` 支持 `SCHEDULE`, `CALL`, `OVERLAP_POLICY`, `USER_TASK_TIMEOUT_MS`, `SUSPEND_TASK_AFTER_NUM_FAILURES`, `TASK_AUTO_RETRY_ATTEMPTS`. `TASK_AUTO_RETRY_ATTEMPTS` 重试整个 task graph，不是 per-file Box retry. Newly created tasks are suspended; `RESUME`.

**Discussion**

- schedule interval vs max sync duration vs source change frequency？

---

## Slide 9 · Streamlit pure rendering

**Visual**

```mermaid
flowchart LR
    S[Snowflake Stage raw file + test_data.files/*] --> Src[SnowflakeStageSource.read_bytes]
    Src --> T[pure transform]
    T --> V[Streamlit render]

    CSV[CSV] --> T
    XLSX[Excel] --> T
    PDF[PDF] --> T
    HTML[Excel HTML + assets] --> T
```

**Key copy**

- `render_stage_dashboard(stage, is_sis)`。
- **Local**: `data/`.
- **SiS**: Snowflake Stage.
- no Box reads.
- no sync.
- clear `st.cache_data`.
- existing rendering: CSV / Excel / PDF / HTML / images / charts / sections / asset inlining.

**Speaker notes**

> `render_stage_dashboard` 读取 CSV/XLSX/PDF raw + HTML + nested assets; PDF render; CSV/Excel consistency; HTML inline. Stage sync updates Stage; rendering doesn’t mutate business state. `st.cache_data` clear after sync.

**Discussion**

- Should rendering failure for one tab isolate other tabs? (current `_render_safe`.)

---

## Slide 10 · Native alternative: Snowflake Openflow Connector for Box

**Visual**

```mermaid
flowchart LR
    B[Box enterprise folder] --> L[ListBoxFile\nrecursive + incremental]
    L --> F[FetchBoxFile]
    F --> P[PutSnowflakeInternalStageFile\nraw Stage output]
    P --> S[(Snowflake internal Stage)]

    B --> Predefined[Predefined Openflow Box flow]
    Predefined --> T[tables + chunks + Cortex Search]
```

**Key copy**

- **Openflow Connector for Box** can reduce custom Box API + retry + scheduling.
- Raw mirroring customization:
  ```text
  ListBoxFile → FetchBoxFile → PutSnowflakeInternalStageFile
  ```
- `Compression Enabled=false`.
- `File Prefix` / `File Name` / `Stage` / `Database` / `Schema`.
- predefined connector flow often targets **document parsing / chunking / Cortex Search**, not raw rendering.
- matching semantics differ: documented `mtime + size`, not necessarily Box `sha1`.
- check connector region / edition / deployment availability.

**Speaker notes**

> 如果你只要 document AI / Cortex Search，Openflow 可能更省事；如果你要 faithful raw rendering + exact sha1 matching + no-delete + nested raw assets，验证 connector customization。

**Discussion**

- Is Openflow Connector for Box available in our Snowflake account / region?

---

## Slide 11 · Choose architecture

**Visual**

```mermaid
quadrantChart
    title Choice by output + operational complexity
    x-axis Simpler setup --> More control
    y-axis Structured document output --> Raw rendering output
    quadrant-1 Custom rendering
    quadrant-2 Connector + rendering
    quadrant-3 Connector only
    quadrant-4 Custom pipeline
    "Openflow predefined" : [0.30, 0.35]
    "Openflow customized raw" : [0.55, 0.78]
    "Custom Procedure + Task" : [0.75, 0.85]
    "External scheduler" : [0.65, 0.70]
    "Cortex Search" : [0.40, 0.30]
```

**Comparison**

| Criteria | Custom Procedure + Task | Openflow Box Connector | External scheduler |
|---|---|---|---|
| Exact raw Box → Stage | yes; implement | possible customized; verify | yes; implement |
| Faithful rendering assets | yes; mirror nested | verify | yes; implement |
| Periodic | Snowflake Task | connector schedule | scheduler |
| added / modified | implement checksum diff | connector incremental | implement checksum diff |
| no-delete | choose; current pattern reports only | verify | choose |
| Large files | implement streaming | verify | implement |
| Retry / checksum / atomic | implement | verify | implement |
| Cortex Search | optional separate pipeline | predefined strength | optional separate pipeline |
| Snowflake can't access Box | no; choose external | no; choose external | yes |
| Less code | no | possibly | no |

**Recommendation**

```text
Custom exact raw sync + pure rendering
    → Custom Stored Procedure + Task
```

---

## Slide 12 · Snowflake also has other display options

**Visual**

```mermaid
mindmap
  root((Snowflake display))
    Streamlit in Snowflake
      raw rendering
      custom UI
      interactive checks
    Snowsight
      worksheets
      dashboards
    Snowflake Notebooks
      SQL + Python
      analysis + charts
    Applications
      Native Apps
      SPCS containers
      App Runtime
    BI
      Tableau
      Power BI
      Looker
      Sigma
    Cortex
      Document AI
      Search
      Q&A
```

**Key copy**

| Need | Better fit |
|---|---|
| faithful raw CSV / XLSX / PDF / HTML comparison | **Streamlit in Snowflake** |
| KPI / charts / tables | Snowsight Dashboards |
| analysis / notebooks | Snowflake Notebooks |
| package + share app | Snowflake Native Apps |
| arbitrary web app / container | Snowpark Container Services |
| Node / Next.js app | Snowflake App Runtime |
| external BI | Tableau / Power BI / Looker / etc |
| document search / extraction | Snowflake Cortex |

**Speaker notes**

> 不选择 Streamlit 时，先判断是 structured BI 还是 raw rendering。Snowsight dashboards 不会天然还原 XLSX / PDF / HTML。

---

## Slide 13 · Current repo status

**Visual**

```mermaid
flowchart TB
    subgraph Existing[Currently implemented]
      App[app.py]
      SyncPanel[render_sync_management\nscan + confirm]
      Stage[render_stage_dashboard]
      SyncUseCase[SyncUseCase\nadded/modified/unchanged/stage_only\nsha1/size/mtime\nper-file result\nno-delete]
      Box[BoxApiSource\nrecursive list + read + sha1 + path safety]
      Snowflake[SnowflakeStageSource\nLIST + read + put_stream\nauto_compress=false + overwrite=true]
      Transform[CSV / XLSX / PDF / HTML transforms]
    end

    subgraph Missing[Still to implement]
      Procedure[Snowflake procedure wrapper]
      Task[Snowflake Task schedule]
      Ledger[synced_files + sync_runs + sync_run_files]
      Lock[run lock + concurrency]
      Retry[retry + retry-after + backoff + 202 + 429 + 5xx]
      Verify[download + read-back checksum verification]
      Atomic[temp + verify + replace]
      Scale[large-file streaming]
    end
```

**Key copy**

### Already

- `SyncUseCase.scan_changes()`
- `SyncUseCase.sync_files(names)`
- `SyncUseCase.sync_changed()`
- added / modified / unchanged / stage_only
- Box `sha1`, size, `modified_at`
- checksum matching for applicable scans
- per-file failed
- nested `test_data.files/*`
- raw `put_stream`
- `auto_compress=false`; `overwrite=true`
- scan + **user confirmation** (currently inside Streamlit)
- local `data/` + SiS Stage
- pure rendering

### Not yet

- periodic Task / procedure wrapper
- persistent ledger
- audit log
- run lock
- retry / atomic replace
- full read-back verification
- rename / delete policy
- large-file streaming

**Speaker notes**

> 当前 app 的 periodic + reliability 论证不等于 periodic implementation. 当前 sync 是 scan + user confirm; streamlit sync panel 尚未拆出；今天推荐的是目标架构。

---

## Slide 14 · Rollout + verification

**Visual**

```mermaid
gantt
    title Suggested phased rollout
    dateFormat  YYYY-MM-DD
    section Pilot
    Small raw files + nested assets        :p1, 2026-12-08, 3d
    added / modified / unchanged tests      :p2, after p1, 3d
    checksum + concurrency + retry tests    :p3, after p2, 4d
    section Snowflake
    Create procedure + test CALL            :s1, after p3, 3d
    Create suspended Task + test EXECUTE    :s2, after s1, 2d
    Enable schedule + monitoring            :s3, after s2, 3d
    section Production
    Large-file + failure + recovery tests   :f1, after s3, 4d
    Runbook + alerts + no-delete policy     :f2, after f1, 3d
```

**Pilot test checklist**

```text
added / same-size modified / size modified / unchanged
stage_only / remote delete / rename policy
nested test_data.files/*
auto_compress=false
checksum read-back
partial per-file failure
retry idempotency
concurrent run
source changes during scan/download
large file
rendering cache refresh
```

**Snowflake test checklist**

```text
CREATE PROCEDURE + CALL
CREATE TASK + EXECUTE TASK
RESUME + schedule
OVERLAP_POLICY=NO_OVERLAP
TASK_HISTORY + audit
LIST @stage + LIST @stage/test_data.files
Streamlit renders synced raw files
```

---

## Slide 15 · Risks + decisions + Q&A

**Visual**

```mermaid
flowchart LR
    Risk[Risk] --> R1[Box rate limits]
    Risk --> R2[Token / source changes]
    Risk --> R3[Partial upload]
    Risk --> R4[Concurrency]
    Risk --> R5[Large files]
    Risk --> R6[Mismatch + overwrite]
    Risk --> R7[Cost]

    R1 --> C1[Retry + backoff + quota monitor]
    R2 --> C2[Re-check + version + rescan]
    R3 --> C3[Checksum + temp + verify + restore]
    R4 --> C4[Run lock + NO_OVERLAP]
    R5 --> C5[Streaming + size policy]
    R6 --> C6[Checksum + no-delete + atomic replace]
    R7 --> C7[Schedule + checksum + compute tuning]
```

**Discussion questions**

1. Required raw file types? folder scope? file size limits?
2. Schedule interval? Box webhooks + reconciliation?
3. Checksum matching vs mtime + size?
4. no-delete confirmed? rename / remote-deleted policy?
5. Partial failure vs all-or-nothing per run?
6. Concurrency + atomic replacement requirements?
7. Custom procedure vs Openflow vs external scheduler?
8. Cost constraints? Snowflake warehouse + Box API + Openflow / SPCS?
9. Streamlit + other display channels?

---

# 2. Printable Meeting Handout

## One-page summary

```text
Goal
  Periodic Box non-structured files → Snowflake Stage → Streamlit rendering

Recommended
  Snowflake Python Stored Procedure + Snowflake Task + Streamlit pure display

Procedure responsibilities
  scan Box + Stage
  match name + relative path
  detect added + modified
  preserve raw bytes + nested assets
  upload changed files
  verify size + checksum
  record synced + failed
  no auto-delete

Diff
  added       remote not in Stage / ledger
  modified    sha1 / size / remote change / Stage missing
  unchanged   verified match
  stage_only  Stage not remote; report only
  failed      per-file error; not marked synced

Matching
  prefer Box sha1
  fallback size + modified_at when checksum cannot verify
  persist last synced remote sha1 + size + modified_at
  do not confuse Snowflake LIST md5 with Box sha1

Task
  SCHEDULE
  CALL sync_box_to_stage(@STAGE)
  OVERLAP_POLICY=NO_OVERLAP
  timeout / retry / suspension
  RESUME / SUSPEND / EXECUTE TASK / TASK_HISTORY

Reliability
  retry + Retry-After + backoff + jitter
  retry-after 429 / 503 / timeout / 202
  run lock
  scan/download race check
  checksum verification
  temp + verify + replace if atomicity needed
  audit + sanitized errors + alerting

Upload
  auto_compress=false
  overwrite=true for modified
  raw bytes
  relative path + nested test_data.files/*
  no remote-file deletion

Rendering
  source Stage / data
  pure transform
  view render
  no Box
  no sync
  CSV / Excel / PDF / HTML + assets
  clear st.cache_data

Alternatives
  Openflow Connector for Box
  External scheduler
  Snowsight / Notebooks / Native Apps / SPCS / BI / Cortex
```

## Speaker script

### Opening

```text
我们要把 Box 里的非结构化文件持续同步到 Snowflake Stage，然后用 Streamlit 展示。
核心原则是 single responsibility：同步只负责 Box→Stage；展示只读取 Stage。
我们评估了 Snowflake Stored Procedure + Task、Snowflake Openflow Connector for Box 和 external scheduler。
针对 raw file preservation + added/modified + checksum + no-delete + pure rendering，
推荐 Snowflake Stored Procedure + Task。
```

### Middle

```text
每轮任务 recursive scan Box + list Stage + read synced metadata。
用 name + relative path + size + modified_at + sha1 找 added + modified。
下载 raw bytes，用 session.file.put_stream 写入 Stage；auto_compress=false；overwrite=true。
写入后 verify size + checksum；成功才更新 synced_files。
失败 per-file report；不静默；不把 failed 当 synced。
不删除 remote-deleted 或 stage-only；rename 按 added + stage_only，除非后续定义 policy。
```

### Reliability

```text
Snowflake Task NO_OVERLAP + procedure run lock。
retry Box transient errors + Retry-After + backoff + jitter。
scan/download race check + read-back checksum。
如果失败可能留下 partial file，用 temp + verify + replace。
记录 run id + per-file audit + sanitized error；监控 TASK_HISTORY。
```

### Close

```text
当前 test_data_lab 已实现 SyncUseCase + BoxApiSource + SnowflakeStageSource + pure rendering。
SyncUseCase 目前 scan + user confirm；no periodic procedure/task yet。
下一步 pilot + implement procedure + task + ledger + lock + retry + verification。
```

---

# 3. Optional output formats

I can convert this pack into:

| Format | Best for |
|---|---|
| **HyperFrames slideshow** | runnable discrete slides + presenter notes + navigation + diagrams |
| **Marp / Reveal slides** | lightweight HTML slides from Markdown |
| **PowerPoint `.pptx`** | colleague review / corporate meetings |
| **PDF handout** | print / email / meeting pack |
| **Draw.io / Mermaid diagrams** | editable architecture diagrams |
| **One-page cheat sheet** | quick team sharing |

**Recommended next choice**: confirm **HyperFrames slideshow**, then generate ~15 slides + presenter notes + diagrams.
This meeting pack itself is Markdown + Mermaid and can also be used as a source for Marp / PPTX / PDF conversion.

---

# 4. Official references

## Snowflake

1. [CREATE PROCEDURE](https://docs.snowflake.com/en/sql-reference/sql/create-procedure)
2. [Writing stored procedures with SQL and Python](https://docs.snowflake.com/en/developer-guide/stored-procedure/python/procedure-python-overview)
3. [Stored Procedures overview](https://docs.snowflake.com/en/developer-guide/stored-procedure/stored-procedures-overview)
4. [Snowpark Python `FileOperation.put_stream`](https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.FileOperation.put_stream)
5. [Snowpark Python `FileOperation.put`](https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.FileOperation.put)
6. [Snowpark Python `FileOperation.get_stream`](https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.FileOperation.get_stream)
7. [Snowflake Stages](https://docs.snowflake.com/en/user-guide/stages)
8. [CREATE STAGE](https://docs.snowflake.com/en/sql-reference/sql/create-stage)
9. [PUT](https://docs.snowflake.com/en/sql-reference/sql/put)
10. [GET](https://docs.snowflake.com/en/sql-reference/sql/get)
11. [LIST](https://docs.snowflake.com/en/sql-reference/sql/list)
12. [REMOVE](https://docs.snowflake.com/en/sql-reference/sql/remove)
13. [CREATE TASK](https://docs.snowflake.com/en/sql-reference/sql/create-task)
14. [ALTER TASK](https://docs.snowflake.com/en/sql-reference/sql/alter-task)
15. [EXECUTE TASK](https://docs.snowflake.com/en/sql-reference/sql/execute-task)
16. [CALL](https://docs.snowflake.com/en/sql-reference/sql/call)
17. [Tasks overview](https://docs.snowflake.com/en/user-guide/tasks-intro)
18. [Task history](https://docs.snowflake.com/en/sql-reference/functions/task_history)
19. [Task error notifications](https://docs.snowflake.com/en/user-guide/tasks-errors)
20. [External Network Access overview](https://docs.snowflake.com/en/developer-guide/external-network-access/external-network-access-overview)
21. [External Network Access best practices](https://docs.snowflake.com/en/developer-guide/external-network-access/external-network-access-best-practices)
22. [CREATE EXTERNAL ACCESS INTEGRATION](https://docs.snowflake.com/en/sql-reference/sql/create-external-access-integration)
23. [CREATE NETWORK RULE](https://docs.snowflake.com/en/sql-reference/sql/create-network-rule)
24. [Snowflake Openflow Connector for Box](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/box/about)
25. [`ListBoxFile`](https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/listboxfile)
26. [`FetchBoxFile`](https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/fetchboxfile)
27. [`PutSnowflakeInternalStageFile`](https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/putsnowflakeinternalstagefile)
28. [COPY INTO table](https://docs.snowflake.com/en/sql-reference/sql/copy-into-table)
29. [COPY INTO location](https://docs.snowflake.com/en/sql-reference/sql/copy-into-location)
30. [Snowpipe](https://docs.snowflake.com/en/user-guide/data-load-snowpipe-intro)
31. [Streamlit in Snowflake](https://docs.snowflake.com/en/developer-guide/streamlit/about-streamlit)
32. [Streamlit runtime environments](https://docs.snowflake.com/en/developer-guide/streamlit/app-development/runtime-environments)
33. [Snowsight Dashboards](https://docs.snowflake.com/en/user-guide/ui-snowsight-dashboards)
34. [Snowflake Notebooks](https://docs.snowflake.com/en/user-guide/ui-snowsight/notebooks)
35. [Snowflake Native Apps](https://docs.snowflake.com/en/developer-guide/native-apps/native-apps-about)
36. [Snowpark Container Services](https://docs.snowflake.com/en/developer-guide/snowpark-container-services/overview)
37. [Snowflake App Runtime](https://docs.snowflake.com/en/developer-guide/app-runtime/overview)

## Box

38. [Box `GET /folders/{folder_id}/items`](https://developer.box.com/reference/get-folders-id-items/)
39. [Box `GET /files/{file_id}`](https://developer.box.com/reference/get-files-id/)
40. [Box `GET /files/{file_id}/content`](https://developer.box.com/reference/get-files-id-content/)
41. [Box `GET /files/{file_id}/versions`](https://developer.box.com/reference/get-files-id-versions/)
42. [Box webhooks](https://developer.box.com/reference/post-webhooks/)
43. [Box API rate limits](https://developer.box.com/guides/api-calls/permissions-and-errors/rate-limits/)
44. [Box API pagination](https://developer.box.com/guides/api-calls/pagination/)
45. [Box OAuth](https://developer.box.com/guides/authentication/oauth2/)

## Rendering

46. [Streamlit `st.cache_data`](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data)
47. [Streamlit `st.rerun`](https://docs.streamlit.io/develop/api-reference/execution-flow/st.rerun)
48. [Mermaid diagrams](https://github.com/mermaid-js/mermaid)

---

# 5. Source mapping

| Slide | Source section in `snowflake-box-stage-sync.md` |
|---|---|
| Slides 1–3 | §0, §1 |
| Slide 4 | §2 Procedure responsibilities |
| Slide 5 | §3 matching + `SyncUseCase` |
| Slide 6 | §6 `put_stream` / `PUT` / `LIST` + raw assets |
| Slide 7 | §4 reliability + checksum + concurrency |
| Slide 8 | §5 task template |
| Slide 9 | `render_stage_dashboard` + original app structure |
| Slide 10 | §8.2 Openflow Connector for Box |
| Slide 11 | §8 choose architecture |
| Slide 12 | §8.4 other display choices |
| Slide 13 | §7 current repo status |
| Slide 14 | §9 verification checklist |
| Slide 15 | risks + discussion + FAQ + references |
