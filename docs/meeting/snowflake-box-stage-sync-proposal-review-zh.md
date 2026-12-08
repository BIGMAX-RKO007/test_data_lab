# 方案评审会议资料 · Box 非结构化数据 → Snowflake Stage

> **会议类型**：方案评审型 / 提案建议
> **语言**：中文
> **建议时长**：30 分钟 + Q&A
> **建议输出**：Slides + 图示 + speaker notes + printable handout + appendix
> **原始技术报告**：[../snowflake-box-stage-sync.md](../snowflake-box-stage-sync.md)
> **已有 Meeting Pack**：[snowflake-box-stage-sync-meeting-pack.md](snowflake-box-stage-sync-meeting-pack.md)
> **本文状态**：讨论用草案；未代表团队已确认

---

## 0. 会议总目标

```text
先对齐：为什么做 / 要达到什么 / 不做什么 / 约束条件
再比较：有哪些可行方案 / 优缺点 / 适用条件 / tradeoff
最后确认：选择哪个方案 / 实施过程 / 验证 / rollback / owner
```

### 最终要拍板

```text
[ ] 确认推荐方案或选择替代方案
[ ] 确认目标、范围、非目标
[ ] 确认 hard constraints vs soft preferences
[ ] 确认同步匹配策略
[ ] 确认 no-delete / rename / remote-delete policy
[ ] 确认实施阶段、验证、rollback、owner
```

---

# Part 1 · 目标 + 目的

## Slide 1 · 方案评审：Box 非结构化数据 → Snowflake Stage

```mermaid
flowchart LR
    B[Box monitored folder\n非结构化源文件] --> P[同步 Procedure / Connector / Scheduler]
    P --> S[(Snowflake Stage\n原始文件 + nested assets)]
    S --> R[Streamlit / renderer\n纯展示 + 转换]
```

**一句话**

```text
定期发现 Box 中新增、修改的非结构化文件，
将 raw file + nested assets 同步到 Snowflake Stage，
同步可验证、可重试、可审计，
rendering 与 syncing 完全分离。
```

**会议产出**

```text
架构选型
业务范围
约束清单
方案对比
实施路线
验证清单
风险 + 决策
```

---

## Slide 2 · 一句话结论 + 推荐方案

### 推荐默认方案

```text
Custom Snowflake Python Stored Procedure + Snowflake Task
```

**数据流**

```mermaid
flowchart TD
    Task[Snowflake Task\n定时触发] --> Proc[Snowflake Stored Procedure\nBox→Stage sync]
    Proc --> Box[(Box API\nrecursive scan + download)]
    Proc --> StageScan[List Snowflake Stage]
    Proc --> Ledger[(synced metadata + audit)]
    Proc --> Upload[put_stream raw bytes\nauto_compress=false + overwrite=true]
    Upload --> Stage[(Snowflake Stage\nraw files + test_data.files/*)]
    Stage --> Render[Streamlit pure display\nsource→transform→view]
```

**为什么**

```text
业务匹配度高
原始文件保真
支持 nested assets
可精确 sha1 比对
可控 added / modified / unchanged / stage_only
可加 checksum + verification + audit + concurrency
Snowflake 原生 schedule + procedure
不需要 Streamlit 常驻
Streamlit rendering 可保持纯净
```

**当前代码可复用**

```text
SyncUseCase
BoxApiSource
SnowflakeStageSource
render_stage_dashboard
```

---

## Slide 3 · 当前背景 + 为什么要改

**现状**

```text
Streamlit in Snowflake Container Runtime
Box API source + Snowflake Stage source
CSV / Excel / PDF / Excel-HTML rendering
Box remote metadata + Stage diff scan
added / modified / unchanged / stage_only
scan + user confirm + sync_changed
```

**痛点 / 要解决的问题**

```text
目前 periodic sync 未落地
目前 sync + rendering 仍同处 Streamlit management panel
目前 scan + user confirm，不是 Task scheduled
缺 persistent synced ledger
缺 run lock / concurrency
缺 retry + checksum read-back + atomic replace
```

**目标不是**把 rendering 改复杂；目标是把 **sync responsibility** 与 **render responsibility** 拆清。

---

## Slide 4 · 当前实现 vs 目标架构

```mermaid
flowchart LR
    subgraph Current[当前]
      A[Streamlit render_sync_management\nscan + confirm]
      B[SyncUseCase\nscan + sync]
      C[BoxApiSource + SnowflakeStageSource]
      D[render_stage_dashboard\nread + transform + render]
      A --> B --> C
      D --> C
    end

    subgraph Target[目标]
      T[Snowflake Task] --> P[Snowflake Stored Procedure\nsync only]
      P --> S[(Stage)]
      S --> V[Streamlit render only]
    end
```

**已实现**

```text
Box recursive list + download
remote sha1 / size / modified_at
Stage list + read
put_stream auto_compress=false overwrite=true
added / modified / unchanged / stage_only
per-file failed
no-delete
raw + nested asset path safety
```

**待实现**

```text
Snowflake procedure wrapper
Snowflake task schedule
synced_files + sync_runs + sync_run_files
run lock + NO_OVERLAP + procedure lock
retry + Retry-After + backoff
download checksum verification
post-upload read-back verification
atomic replace / backup if required
large-file streaming
rename / remote-deletion policy if required
```

---

## Slide 5 · 业务目标

### Goal

```text
定期扫描 Box 监控文件夹；
发现 added + modified；
同步 raw non-structured file + nested assets 到 Snowflake Stage；
保留相对路径；
校验同步结果；
记录 per-file status + error；
rendering 只读取 Stage。
```

### Purpose

```text
减少人工下载上传
确保 Stage 保持当前
支持 Streamlit faithful rendering
让 rendering / document AI 下游读取 Snowflake raw file
发现同步失败 + 重试
提供可审计、可恢复的数据入口
```

**要确认**

```text
主要目的是 raw rendering？document search？reporting？backup？AI ingestion？
```

---

## Slide 6 · Scope + Non-goals

### In scope

```text
Box folder recursive scan
raw unstructured files
added / modified
periodic sync
Snowflake Stage
nested test_data.files/* / images / CSS / HTML sibling assets
checksum verification
audit
failure reporting + retry
Streamlit pure rendering
```

### Non-goals（默认）

```text
不自动删除 Stage-only
不自动删除 remote-deleted
不追踪 rename
不把 Excel / PDF / HTML 先转成 structured table
不在 sync procedure 里 rendering
不做 Box 双向同步
不同步 permissions / version history
不改 rendering 视觉样式
```

**要确认**

```text
remote delete / rename / retention 是否另行要求？
```

---

## Slide 7 · 成功标准

```text
业务：
  added + modified 按 SLA 进入 Stage
  unchanged 不重复上传
  rendering + nested assets 正常
  stage_only 报告，不默认删除
  failed 可见 + 可恢复
  synced / modified / unchanged / failed 状态清楚

技术：
  periodic schedule
  sha1 + size verification
  read-back checksum
  idempotent rescan
  concurrent run protection
  retry transient errors
  per-file errors sanitized
  audit history
  cache refresh

运维：
  monitoring + alerts
  runbook + rollback
  ownership + testing
```

**可量化**

```text
max sync latency
max file size
schedule interval
retry window
recovery time
failed file threshold
```

---

# Part 2 · 约束条件

## Slide 8 · Hard Constraints vs Soft Preferences

### Hard constraints（必须满足）

```text
raw bytes preserved
added + modified sync
no-delete
nested assets
checksum / size verification
failed not marked synced
rendering no Box read
rendering no implicit sync
...
```

### Soft preferences（可取舍）

```text
schedule interval
connector preference
audit detail
retry count
exact mtime matching if sha1 available
additional formats
...
```

**Hard vs Soft 要先和业务确认。**

---

## Slide 9 · 数据约束

```text
文件类型 + 大小上限
Box root folder + recursive scope
filename + Unicode + space + case
relative path + nested folder
test_data.files/* + image + CSS + HTML + PDF + XLSX + CSV
raw vs structured
remote additions + modifications
no-delete
rename / remote-deleted policy
remote file changes during scan/download
checksum matching policy
```

### Matching

```text
name + relative path
size
modified_at
remote sha1
last synced sha1
Stage current checksum
file id / version
```

**推荐**：`sha1` 优先；不可校验时用 `size + modified_at` 辅助；不要把 Snowflake `LIST.md5` 当 Box `sha1`。

---

## Slide 10 · Box 约束

```text
Box OAuth app + Box admin authorization
service account + shared folder
read permission
root folder id
recursive pagination
Box `sha1` + `size` + `modified_at` + `id`
Box rate limits / 429 + Retry-After
transient 503 + timeout
Box `202 Retry-After`
Box `302` + actual download host
source version race
webhooks reliability if used
```

**当前 `BoxApiSource` 基础能力**

```text
recursive list
remote sha1
download raw bytes
pagination
path safety
```

**生产仍要补**

```text
retry + rate limit handling
429 / 503 / timeout
202
token refresh retry if needed
version re-check
```

---

## Slide 11 · Snowflake 约束

```text
Snowflake region + edition
Stage type + Stage name + permission
read + write Stage
nested Stage path
directory table refresh if used
auto_compress=false
overwrite=true for modified
file size + streaming
procedure runtime + packages
external network
schedule + task timeout
concurrency
checksum read-back
```

**常见误区**

```text
COPY INTO table != raw Box→Stage sync
PUT client-local file != Box remote download
Snowflake LIST.md5 != Box sha1
Snowpipe != raw mirror
```

**当前 `SnowflakeStageSource` 基础能力**

```text
LIST + read
put_stream(auto_compress=false, overwrite=true)
relative name normalization
nested path
```

---

## Slide 12 · 同步正确性约束

```text
added 检测准确
modified 检测准确
unchanged 不重复处理
stage_only 不误判删除
name matching + path safety
content integrity
source changes during scan/download
partial upload recovery
failed per-file report
retry idempotency
run lock + NO_OVERLAP
verification + read-back
audit + replay
atomic replace? old version safety?
```

### 状态定义

```text
added       remote name not in Stage / ledger
modified    sha1 / size / remote change / Stage missing
unchanged   verified match + Stage exists
stage_only  Stage name not remote; report only
failed      per-file error; not marked synced
```

---

## Slide 13 · Rendering + Ops + Governance 约束

### Rendering

```text
Streamlit reads Stage only
CSV / XLSX / PDF / HTML / image rendering
test_data.files/* complete
HTML asset inlining
PDF rendering + fallback
format-specific transform pure
st.cache_data clear after sync
no sync side effects in rendering
```

### Ops

```text
schedule frequency
latency + timeout
retry + backoff + jitter
monitoring + alerts
audit + sanitized logs
runbook + rollback
backup + recovery + replay
testing + pilot + production rollout
```

### Governance / Org

```text
ownership
Snowflake role + Box admin responsibilities
external network + secrets
data residency + encryption + access policy
region + feature availability
cost + vendor dependency
```

---

# Part 3 · 可行性方案

## Slide 14 · Option Landscape

```mermaid
flowchart TB
    Constraints[目标 + 约束] --> A[Option A\nCustom Snowflake Procedure + Task]
    Constraints --> B[Option B\nSnowflake Openflow Connector for Box]
    Constraints --> C[Option C\nExternal Scheduler / ETL]
    Constraints --> D[Option D\nBox Webhook + Reconciliation]
    Constraints --> E[Option E\nCloud Storage Bridge]
    Constraints --> F[Option F\nCurrent Streamlit On-Demand Sync]
```

---

## Slide 15 · Option A · Custom Snowflake Stored Procedure + Task

```mermaid
flowchart LR
    Box[(Box)] --> Proc[Snowflake Python Stored Procedure]
    Proc --> Stage[(Snowflake Stage)]
    Task[Snowflake Task\nSCHEDULE + CALL] --> Proc
    Proc --> Audit[(synced metadata + audit)]
```

### 适合

```text
raw Box→Stage exact mirror
periodic
Box sha1 matching
added + modified only
no-delete
nested assets
checksum verification
custom retry + concurrency + audit
Snowflake external network allowed
```

### 复用

```text
SyncUseCase
BoxApiSource
SnowflakeStageSource
render_stage_dashboard
```

### 代价

```text
自己实现 reliability
Snowflake procedure + task + packages
Box network + connector permissions
维护 + testing + monitoring
```

---

## Slide 16 · Option B · Snowflake Openflow Connector for Box

```mermaid
flowchart LR
    Box[(Box enterprise folder)] --> L[ListBoxFile\nrecursive + incremental]
    L --> F[FetchBoxFile]
    F --> P[PutSnowflakeInternalStageFile\nraw output]
    P --> S[(Snowflake internal Stage)]

    Box --> Pre[Predefined Openflow Box flow]
    Pre --> T[tables + chunks + Cortex Search]
```

### 适合

```text
Snowflake Openflow available
Box connector + Box admin ready
schedule + retry can use connector
no need custom matching
document search / Cortex / enrichment
raw mirroring if customized output fits
```

### 需要验证

```text
raw vs predefined document pipeline
matching semantic: docs mention mtime + size, not necessarily sha1
overwrite + compression=false
nested + output path
no-delete
supported file types
region + edition
```

### 最少 custom raw flow

```text
ListBoxFile
→ FetchBoxFile
→ PutSnowflakeInternalStageFile
```

---

## Slide 17 · Option C · External Scheduler / ETL

```mermaid
flowchart LR
    Scheduler[Airflow / Prefect / Dagster\nCelery + worker\ncustom service] --> Box[(Box API)]
    Scheduler --> S[(Snowflake Stage)]
    Scheduler --> Audit[(audit + checkpoint)]
```

### 适合

```text
Snowflake 不能访问 Box
组织边界不允许 Snowflake sync
已有 ETL platform
large-file streaming
advanced retry + atomic replace
custom workflows
```

### 代价

```text
额外基础设施
额外 owner + monitoring + secrets + network
更多 testing + runbook
```

---

## Slide 18 · Option D/E/F · 其他可行路线

### Option D · Box Webhooks + Reconciliation

```text
Box webhook 触发近实时同步
periodic full scan 补偿漏事件
适合高频变更、降低 polling
必须处理 event retry + dedup + verify + missed events + folder move
```

### Option E · Cloud Storage Bridge

```text
Box
  → S3 / Azure Blob / GCS
  → Snowflake external stage / Snowpipe / rendering stage
```

```text
适合已有 connector / cloud bridge
注意 Snowpipe 是 structured ingestion，不等于 raw rendering mirror
rendering 可能需要单独 raw Stage
```

### Option F · Current Streamlit On-Demand Sync

```text
scan + user confirm + sync_changed
适合 pilot / 手动同步 / 无 periodic
不满足 strict periodic + concurrency + pure rendering
可先用于验证 SyncUseCase，再迁移 Option A/B/C
```

---

# Part 4 · 方案对比

## Slide 19 · Evaluation Criteria

```text
业务匹配
  periodic / raw / nested / type / size / checksum / no-delete / latency

正确性
  matching accuracy
  checksum verification
  race safety
  retry + idempotency
  partial failure
  concurrency
  atomic replace
  recovery + replay

技术可行性
  region + edition
  network + connector
  procedure + scheduling
  scaling + streaming
  deployment + testing

运维
  monitoring + audit
  alerts + runbook
  ownership
  rollback + recovery

约束
  cost
  security + governance
  implementation effort
  team capability
  vendor lock-in
```

---

## Slide 20 · Comparison Matrix

| Criteria | A Procedure + Task | B Openflow Box | C External | D Webhook + reconciliation | E Cloud bridge | F Current |
|---|---|---|---|---|---|---|
| Raw Box→Stage | **强** | 需 customize | 强 | 强 | 需验证 | 好 |
| Periodic | **强** | 强 | 强 | reconciliation + event | 强 | 无 |
| added / modified | sha1 + size + mtime | docs: mtime + size | sha1 + size + mtime | sha1 + size + mtime | 验证 | sha1 + size + mtime |
| no-delete | **默认** | 验证 | 可实现 | 可实现 | 验证 | report only |
| checksum read-back | 可实现 | 验证 | 可实现 | 可实现 | 验证 | scan checks; no upload read-back |
| nested assets | **强** | 验证 | 强 | 强 | 验证 | **强** |
| rendering fit | **强** | 验证 | 强 | 强 | raw verify | **强** |
| retry | 自己加 | connector | 自己加 | 自己加 | connector | 暂无 |
| concurrency | run lock + NO_OVERLAP | connector + app lock? | run lock | run lock + dedup | connector | 暂无 |
| atomic replace | 可实现 | 验证 | 可实现 | 可实现 | 验证 | 暂无 |
| large files | streaming | connector | streaming | streaming | bridge | 全内存 |
| setup effort | 中 | 低-中 | 高 | 高 | 中 | 低 |
| customization | **高** | 中-高 | **高** | 高 | 中 | 高 |
| Snowflake can’t access Box | no | no | **yes** | receiver external | **yes** | no |

---

## Slide 21 · Recommendation

```text
默认选择 Option A:
Custom Snowflake Stored Procedure + Task
```

### Choose B if

```text
Snowflake Openflow Connector for Box available
region + edition + admin ready
connector matching + output fit
无需 exact custom sha1 + no-delete + raw rendering
```

### Choose C / D / E if

```text
Snowflake external network disabled
组织边界不允许 Snowflake 连接 Box
已有 ETL / connector / cloud bridge
large-file streaming
高级 retry / atomic replace / webhook
```

### Pilot baseline

```text
Option F current Streamlit scan + confirm
用于先验证 matching + raw upload + rendering
再迁移 periodic production path
```

---

# Part 5 · Implementation Process

## Slide 22 · Common Phase 0 · 前置确认 + Pilot

```text
1. 确认 goal + scope + non-goals + success criteria
2. 确认 hard constraints + soft preferences
3. 确认 Box folder + recursive + type + max size
4. 确认 checksum matching policy
5. 确认 no-delete + rename + remote-delete
6. 确认 schedule + SLA + timeout + concurrency
7. 确认 rendering + nested assets
8. 确认 ops + governance + testing
```

### Pilot fixtures

```text
added
same-size modified
size modified
unchanged
stage_only
remote delete / rename
nested test_data.files/*
CSV / XLSX / PDF / HTML / image
partial failure
concurrent run
large file
```

---

## Slide 23 · Option A · Full Implementation Track

```mermaid
flowchart TD
    A[Confirm constraints + pilot]
    B[Prepare Stage + rendering fixtures]
    C[Create synced_files + sync_runs + sync_run_files + run lock]
    D[Package Python handler + dependencies + imports]
    E[CREATE PROCEDURE sync_box_to_stage]
    F[CALL procedure manually]
    G[Test matching + raw + verify + failure + retry + concurrency]
    H[CREATE TASK suspended]
    I[EXECUTE TASK test]
    J[RESUME schedule + monitor + alerts]
    K[Connect Streamlit read-only + cache + rendering]
    L[Production pilot + observe + tune]
    M[Production + runbook + rollback + handoff]

    A --> B --> C --> D --> E --> F --> G --> H --> I --> J --> K --> L --> M
```

### Procedure checklist

```text
recursive scan Box + pagination
list Stage + relative names
read synced metadata
match name + path + size + modified_at + sha1
find added + modified
download raw bytes
retry transient errors + Retry-After + backoff + jitter
upload auto_compress=false
overwrite=true for modified
preserve nested assets
verify size + checksum read-back
re-check remote version / checksum race
record per-file result + sanitized error
release run lock in finally
return JSON summary
```

### Task checklist

```sql
SCHEDULE
CALL sync_box_to_stage(@STAGE)
OVERLAP_POLICY=NO_OVERLAP
USER_TASK_TIMEOUT_MS
SUSPEND_TASK_AFTER_NUM_FAILURES
TASK_AUTO_RETRY_ATTEMPTS   -- optional; verify idempotency
```

```sql
ALTER TASK sync_box_to_stage_task RESUME;
EXECUTE TASK sync_box_to_stage_task;
ALTER TASK sync_box_to_stage_task SUSPEND;
```

---

## Slide 24 · Option B · Implementation Track

```mermaid
flowchart TD
    A[Verify connector + region + edition]
    B[Confirm Box app + Box admin + service account + folder sharing]
    C[Create connector + target + schema + Stage]
    D[Configure source folder + recursive + schedule + filters]
    E[Choose predefined document flow OR customized raw flow]
    F[Customize raw: ListBoxFile → FetchBoxFile → PutSnowflakeInternalStageFile]
    G[Set compression=false + destination + overwrite + filename + prefix]
    H[Test matching + nested + output + failed + replay + no-delete + checksum]
    I[Enable schedule + monitor + reconciliation + periodic rescan]
    J[Verify rendering + rollback + handoff]

    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

**Predefined connector**

```text
只在 document search / Cortex / enrichment output fit 时使用
不要默认假设 raw rendering assets mirrored
```

**Customized raw connector**

```text
验证 FlowFile content type + binary preservation
验证 output Stage + path + filename
验证 overwrite + retry + failed replay
验证 checksum read-back + no-delete
```

---

## Slide 25 · Option C · Implementation Track

```mermaid
flowchart TD
    A[Confirm scheduler + runtime + owner]
    B[Connect Box API + Snowflake Stage]
    C[Build remote + Stage + ledger reads]
    D[Implement matching + download + upload + verify + retry + lock + audit]
    E[Test idempotency + partial + concurrency + race + recovery]
    F[Schedule + monitor + alerts + permissions + network]
    G[Pilot + verification + rollback + handoff]
    A --> B --> C --> D --> E --> F --> G
```

### Option D add-on

```text
Box webhook registration + filtering + verification + dedup
event retry + failed event recovery
periodic reconciliation full scan
folder move / rename / delete policy
```

### Option E add-on

```text
Box→cloud-storage sync
cloud event / schedule
Snowflake integration + folder mapping
raw rendering copy
checksum verification + no-delete policy
```

---

## Slide 26 · Option F · Pilot Track + Migration

```text
1. scan Box + Stage
2. review added / modified / unchanged / stage_only
3. user confirm changed
4. sync changed
5. verify Stage + rendering
6. clear st.cache_data
```

### Migration to production

```text
Option F pilot
  → Option A procedure + task   [recommended]
  → or Option B connector
  → or Option C external scheduler
```

---

# Part 6 · Verification + Rollout + Rollback

## Slide 27 · Common Verification

```text
Business
  added synced
  modified overwritten
  unchanged skipped
  stage_only not deleted
  remote-deleted not deleted
  rename policy correct
  failed visible + recoverable
  rendering + nested assets complete

Technical
  checksum + size read-back
  raw binary preserved
  nested paths preserved
  auto_compress=false
  overwrite only where intended
  retry + recovery
  partial upload recovery
  run lock + NO_OVERLAP
  concurrency protection
  audit + TASK_HISTORY
  cache + rendering output correct
```

---

## Slide 28 · Rollout + Rollback

### Rollout

```text
1. pilot in dev + test Stage + test Box folder
2. test small + representative + nested
3. test failure + retry + recovery + concurrency + race
4. test schedule disabled + manual run first
5. verify checksum + rendering + output
6. production pilot + monitoring + no-delete
7. enable schedule
8. observe runs + failed + rate limits + cost
9. tune schedule + timeout + retry + lock TTL
10. runbook + handoff + ownership + rollback
```

### Rollback / Recovery

```text
Suspend task / disable scheduler / connector
Stop source trigger
Leave no-delete in place
Recover failed / partial from Box
Re-run idempotent sync for failed names
Restore old version from backup only if replacement policy allows
Clear rendering cache
Review audit + failed per-file output
```

**不要**因 rollback 删除 Stage-only，除非明确允许。

---

## Slide 29 · Risks

| 风险 | 缓解 |
|---|---|
| source changes during scan/download | re-check sha1 / version + verify + rescan |
| partial upload | checksum + temp + verify + restore / replace |
| concurrent runs | run lock + NO_OVERLAP + idempotency |
| Box rate limits | Retry-After + backoff + quota + schedule tuning |
| transient failure | retry + audit + replay + failed list |
| unsupported / large file | scope + max size + streaming + tests |
| checksum can’t verify | read-back + size + persisted remote sha1 |
| accidental delete | no-delete + tests + no `REMOVE` |
| rendering missing assets | recursive + nested + test |
| connector output mismatch | customized raw flow + tests |
| cost | schedule + checksum + warehouse + API + connector tuning |

---

## Slide 30 · Decisions + Q&A

```text
Decision
  Recommended option:
  Rejected options + reason:
  Scope:
  Constraints:
  Checksum matching:
  no-delete / rename / remote-deleted:
  Schedule + SLA:
  Retry + concurrency + atomic replace:
  Verification + audit + monitoring:
  Rollout + rollback:
  Owner + implementation phases:
```

**Q&A**

```text
问题
关注
拍板
```

---

# Printable Handout

```text
Goal
  Box raw non-structured files → Snowflake Stage → pure rendering

Recommended
  Snowflake Python Stored Procedure + Snowflake Task

Flow
  scan Box + Stage
  match name + relative path + size + modified_at + sha1
  find added + modified
  download raw bytes
  put_stream auto_compress=false overwrite=true
  verify size + checksum read-back
  record synced + failed
  no auto-delete / no rename

Diff
  added
  modified
  unchanged
  stage_only
  failed

Options
  A Custom Snowflake Procedure + Task
  B Snowflake Openflow Connector for Box
  C External Scheduler / ETL
  D Box Webhooks + Reconciliation
  E Cloud Storage Bridge
  F Current Streamlit On-Demand Sync

Choose A if exact raw + checksum + no-delete + nested + pure rendering
Choose B if connector output + matching fit
Choose C/D/E if Snowflake can’t access Box or org boundary / ETL / large file
Choose F for pilot only

Reliability
  Retry-After + backoff + jitter
  429 / 503 / timeout / 202
  run lock + NO_OVERLAP
  scan/download race check
  checksum + size verification
  temp + verify + replace if atomicity needed
  audit + sanitized errors + monitoring + replay
  rollback + recovery

Rendering
  Stage only
  CSV / XLSX / PDF / HTML + nested test_data.files/*
  pure source→transform→view
  clear st.cache_data
```

---

# Appendix

## Suggested meeting agenda（30 min）

```text
3 min   Opening + executive summary
4 min   Goal + purpose + scope + non-goals
3 min   Success criteria
4 min   Constraints hard / soft
3 min   Current baseline
7 min   Options overview
4 min   Comparison + recommendation
5 min   Option A implementation track
4 min   Option B / C short tracks
4 min   Verification + rollout + rollback + risks
3 min   Decisions + Q&A
```

## Suggested slide titles

```text
01 方案评审：Box → Snowflake Stage
02 一句话结论 + 推荐方案
03 当前背景 + 为什么要改
04 当前实现 vs 目标架构
05 业务目标 + Purpose
06 Scope + Non-goals
07 成功标准
08 Hard Constraints vs Soft Preferences
09 数据约束
10 Box 约束
11 Snowflake 约束
12 同步正确性约束
13 Rendering + Ops + Governance
14 Option Landscape
15 Option A
16 Option B
17 Option C
18 Option D/E/F
19 Evaluation Criteria
20 Comparison Matrix
21 Recommendation
22 Common Pilot
23 Option A implementation
24 Option B implementation
25 Option C implementation
26 Option F pilot + migration
27 Verification
28 Rollout + Rollback
29 Risks
30 Decisions + Q&A
```

## Official references

### Snowflake

- [CREATE PROCEDURE](https://docs.snowflake.com/en/sql-reference/sql/create-procedure)
- [Writing stored procedures with SQL and Python](https://docs.snowflake.com/en/developer-guide/stored-procedure/python/procedure-python-overview)
- [Snowpark `FileOperation.put_stream`](https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.FileOperation.put_stream)
- [Snowflake Stages](https://docs.snowflake.com/en/user-guide/stages)
- [LIST](https://docs.snowflake.com/en/sql-reference/sql/list)
- [PUT](https://docs.snowflake.com/en/sql-reference/sql/put)
- [CREATE TASK](https://docs.snowflake.com/en/sql-reference/sql/create-task)
- [ALTER TASK](https://docs.snowflake.com/en/sql-reference/sql/alter-task)
- [EXECUTE TASK](https://docs.snowflake.com/en/sql-reference/sql/execute-task)
- [TASK_HISTORY](https://docs.snowflake.com/en/sql-reference/functions/task_history)
- [External Network Access](https://docs.snowflake.com/en/developer-guide/external-network-access/external-network-access-overview)
- [Snowflake Openflow Connector for Box](https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/box/about)
- [`ListBoxFile`](https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/listboxfile)
- [`FetchBoxFile`](https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/fetchboxfile)
- [`PutSnowflakeInternalStageFile`](https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/putsnowflakeinternalstagefile)
- [Streamlit in Snowflake](https://docs.snowflake.com/en/developer-guide/streamlit/about-streamlit)
- [COPY INTO table](https://docs.snowflake.com/en/sql-reference/sql/copy-into-table)
- [Snowpipe](https://docs.snowflake.com/en/user-guide/data-load-snowpipe-intro)

### Box

- [Box `GET /folders/{folder_id}/items`](https://developer.box.com/reference/get-folders-id-items/)
- [Box `GET /files/{file_id}`](https://developer.box.com/reference/get-files-id/)
- [Box `GET /files/{file_id}/content`](https://developer.box.com/reference/get-files-id-content/)
- [Box `GET /files/{file_id}/versions`](https://developer.box.com/reference/get-files-id-versions/)
- [Box webhooks](https://developer.box.com/reference/post-webhooks/)
- [Box API rate limits](https://developer.box.com/guides/api-calls/permissions-and-errors/rate-limits/)
- [Box API pagination](https://developer.box.com/guides/api-calls/pagination/)
- [Box OAuth](https://developer.box.com/guides/authentication/oauth2/)
