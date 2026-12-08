# Snowflake Stored Procedure + Task：Box 非结构化数据 → Snowflake Stage

> **目标**：定期从 Box 监控文件夹扫描非结构化文件；将**新增、修改**的文件同步到 Snowflake **Stage**；**不自动删除** Stage 独有文件；Streamlit in Snowflake 只读取 Stage 进行展示。
> **范围**：本文只讨论业务方案，不展开 secrets、token、network policy 配置；假设 Box API read + Snowflake Stage read/write + Snowflake external network access 已经可用。
> **本文不是已实现 SQL，而是可落地的设计模板。** 真正实现需要根据 Snowflake Python Stored Procedure、Box SDK / REST API 和实际 Stage 命名写 handler。

---

## 1. 总结

推荐：

```text
Snowflake Task
  定时触发
      ↓
Snowflake Python Stored Procedure
  sync_box_to_stage(@STAGE)
      ↓
  1. recursive scan Box folder
  2. scan Snowflake Stage
  3. compare remote / synced metadata
  4. find added + modified
  5. download raw bytes
  6. write raw file to Snowflake Stage
  7. verify + audit + return per-file result
      ↓
Snowflake Stage
      ↓
Streamlit pure display
  source → transform → view
```

**Single Responsibility**

| 模块 | 唯一职责 |
|---|---|
| **Stored Procedure** | Box → Stage sync；metadata diff；download；upload；per-file result；**不 rendering** |
| **Task** | schedule / periodic trigger；**不做业务比较、不做 rendering** |
| **Snowflake Stage** | raw non-structured file storage；source of truth |
| **Streamlit** | read Stage / local `data/` → transform → render；**不连接 Box；不执行 sync** |

适用于 **CSV / Excel / PDF / HTML / 图片 / Word / 其他 raw files**；
Procedure **不解析 CSV / XLSX / PDF / HTML**；这些工作属于 Streamlit 或其他 transform layer。

---

## 2. Snowflake Stored Procedure：业务边界

### 输入 / 输出

```text
Input:
  stage_name                  e.g. @MY_DB.MY_SCHEMA.MY_STAGE
  box_root_folder_id          Box monitored folder id
  stage_path_prefix           optional destination prefix
  sync_mode                   incremental | full_reconciliation

Output JSON:
  run_id
  scan_started_at
  scan_finished_at
  added_count
  modified_count
  unchanged_count
  stage_only_count
  synced_count
  failed_count
  failed_files:
    - name
    - error_type
    - message_sanitized
```

### Procedure 应做

1. **Remote scan**
   - recursive list Box files.
   - preserve Box **relative path** inside monitored root.
   - read remote metadata:
     ```text
     id
     name
     type=file
     size
     modified_at
     sha1
     ```
   - remote `name` / `path` maps to Stage relative name.
   - `test_data.files/*`、图片、CSS、HTML、PDF 等 nested assets 不能丢。

2. **Stage scan**
   - list current Stage files under target prefix.
   - get relative name、size、last_modified、md5 if available.
   - **不能假设 Snowflake `LIST.md5` == Box `sha1`.**
   - **不能只靠 `mtime + size`.**

3. **Match**
   - name match uses normalized relative path.
   - `\` / `/` normalized.
   - `..`、absolute path、path traversal rejected.
   - case sensitivity follows Stage policy; test actual deployment.
   - optional filename allowlist / regex.
   - unsupported / temporary files can be excluded explicitly.

4. **Diff**
   ```text
   added:
     remote name not in Stage / synced metadata

   modified:
     remote sha1 != last synced remote sha1
     OR remote size != last synced remote size
     OR remote modified_at changed
     OR Stage file missing
     OR last sync verification incomplete

   unchanged:
     remote sha1 == last successfully synced remote sha1
     AND Stage file exists
     AND required verification succeeded

   stage_only:
     Stage name not in remote
     reported; not deleted
   ```

   **业务要求只处理新增、修改；不删除 Stage-only。**
   Rename 会表现为 `added + stage_only`；不做 rename tracking。
   Remote delete 不触发 Stage delete。
   `modified` detection should prefer Box `sha1`; `mtime` alone can miss content changes; `size` alone can miss same-size edits.

5. **Download**
   - Box `GET /files/{file_id}/content`.
   - follow Box `302` redirects.
   - handle Box `202 Retry-After`.
   - handle Box `429`, transient `5xx`, timeouts; exponential backoff + `Retry-After` + jitter + retry cap.
   - preserve raw bytes; no text re-encoding; no auto-compression.
   - verify `downloaded_bytes sha1 == remote sha1` when remote `sha1` is available.
   - verify `downloaded_size == remote size`.
   - check remote version / `sha1` again before upload if scan and download are not atomic.

6. **Upload**
   ```text
   destination = stage_name + stage_path_prefix + remote_relative_name
   ```
   - upload raw bytes.
   - `auto_compress=false`.
   - `overwrite=true` for `modified`; safe upload for `added`.
   - `content type` / extension preserved.
   - `test_data.files/*` nested path preserved.
   - `overwrite=true` does not by itself prove failed uploads preserve an old version.
   - **atomic replacement pattern**, if required:
     ```text
     upload temp
     → verify temp
     → replace original
     ```
     or keep backup + restore.
   - verify `Stage read-back size == remote size`.
   - verify `Stage read-back sha1 == remote sha1`.
   - only mark `synced` after verification.

7. **State + audit**
   - per-file result; one failed file does not silently discard other results.
   - no `pass`; no swallowed exceptions.
   - sanitized error type + message; no secrets / tokens / raw sensitive content in logs.
   - periodic **reconciliation scan** after webhooks if webhooks are added.

### Procedure 不应做

- rendering；
- CSV / XLSX / PDF / HTML parsing；
- converting raw file content；
- automatic delete；
- writing `stage_only` to trash；
- making Streamlit render sync + display in one responsibility；
- assuming `COPY INTO` can load XLSX / PDF / HTML raw files into tables。

---

## 3. Persistent synced metadata

为了准确、高效判断 added / modified / unchanged，建议增加 Snowflake table。
这不是 rendering table；它是 sync **control plane**。

```sql
CREATE TABLE IF NOT EXISTS synced_files (
    name              STRING        NOT NULL,
    remote_file_id    STRING,
    remote_size       NUMBER,
    remote_modified   TIMESTAMP_TZ,
    remote_sha1       STRING,
    stage_path        STRING,
    synced_at         TIMESTAMP_TZ,
    run_id            STRING
);
```

```sql
CREATE TABLE IF NOT EXISTS sync_runs (
    run_id            STRING        NOT NULL,
    started_at        TIMESTAMP_TZ,
    finished_at       TIMESTAMP_TZ,
    status            STRING,       -- running / succeeded / partial_failed / failed
    added_count       NUMBER,
    modified_count    NUMBER,
    unchanged_count   NUMBER,
    stage_only_count  NUMBER,
    synced_count      NUMBER,
    failed_count      NUMBER
);
```

```sql
CREATE TABLE IF NOT EXISTS sync_run_files (
    run_id            STRING,
    name              STRING,
    remote_sha1       STRING,
    remote_size       NUMBER,
    remote_modified   TIMESTAMP_TZ,
    action            STRING,       -- added / modified / unchanged / stage_only / failed
    synced            BOOLEAN,
    verified          BOOLEAN,
    error_type        STRING,
    error_message     STRING,       -- sanitized
    started_at        TIMESTAMP_TZ,
    finished_at       TIMESTAMP_TZ
);
```

**State update rule**：只有 upload + verification + per-file result 成功后，才更新 `synced_files.remote_sha1`、`remote_size`、`remote_modified`、`synced_at`。
失败不能把 failed 记为 synced。
Unique name constraints can help, but Snowflake primary keys are not sufficient concurrency protection by themselves。

---

## 4. Concurrency / reliability

### Prevent overlapping runs

Snowflake **Task** 可以配置：

```sql
OVERLAP_POLICY = NO_OVERLAP
```

Snowflake 文档说明 `OVERLAP_POLICY=NO_OVERLAP` 让 root task / task graph serial，scheduled next run 只在前面运行完成后开始；
超过 interval 时可能 skip run。
但如果还存在 **manual `EXECUTE TASK`**、另一个 procedure、另一个 Task 同时调用同一 sync，仍需要 procedure 自己的 **run lock**。

业务级 lock 表：

```sql
CREATE TABLE sync_run_lock (
    lock_name   STRING NOT NULL,
    run_id      STRING,
    locked_at   TIMESTAMP_TZ,
    expires_at  TIMESTAMP_TZ
);
```

要求：

- acquire before scan；
- reject if active lock；
- TTL + stale lock recovery；
- release in `finally`；
- per-file concurrency：不要两个 run 同时 `overwrite` 同一个 Stage file；
- temp + atomic replace if old version must remain safe；
- `source file changes during scan/download`：verify checksum；
- `source file changes after verify before replace`：如果业务要求严格“不覆盖更新”，再 re-check remote version before replace。

### Retry / timeout

**Procedure 内部**：

- Box `429`, `503`, timeouts, transient `5xx`, `202`.
- retry only transient errors.
- `Retry-After`.
- exponential backoff + jitter + max attempts + max elapsed.
- retry idempotent overwrite。
- don't blindly retry permission / scope / invalid path / `403` / `404`。
- retry `401` once after refreshing Box token if implemented。
- per-file retry does not mean partial `synced`。

**Task 级**：Snowflake `CREATE TASK` 支持：

```sql
USER_TASK_TIMEOUT_MS
SUSPEND_TASK_AFTER_NUM_FAILURES
TASK_AUTO_RETRY_ATTEMPTS
```

`TASK_AUTO_RETRY_ATTEMPTS` 是 task graph retry；
它不替代 Box per-file retry + checksum + concurrency lock。
Procedure 本身应返回 per-file failed；如果 Task retry 整次 `CALL`，应保证幂等。

**Scheduling**：`SCHEDULE` 支持 minutes/hours/cron；新建 task 默认 suspended；需要 `ALTER TASK ... RESUME`。
如果 schedule interval 比实际同步时间短，`NO_OVERLAP` 会 skip at least one run；应选择合理 interval。

---

## 5. Task 触发草案

前提：`sync_box_to_stage` procedure 已经创建；
`@MY_DB.MY_SCHEMA.MY_STAGE` 是实际 Snowflake Stage；
Box root folder id 等业务参数按真实实现传入或配置表读取。
**这里不涉及 secrets。**

```sql
CREATE OR REPLACE TASK sync_box_to_stage_task
    WAREHOUSE = COMPUTE_WH
    SCHEDULE = '5 MINUTES'
    OVERLAP_POLICY = NO_OVERLAP
    USER_TASK_TIMEOUT_MS = 3600000
    SUSPEND_TASK_AFTER_NUM_FAILURES = 5
    -- TASK_AUTO_RETRY_ATTEMPTS = 1   -- optional; verify procedure idempotency first
AS
    CALL sync_box_to_stage(
        '@MY_DB.MY_SCHEMA.MY_STAGE'
    );

-- Newly created tasks are suspended.
ALTER TASK sync_box_to_stage_task RESUME;
```

**Manual test / one-off run**

```sql
EXECUTE TASK sync_box_to_stage_task;
```

**Suspend**

```sql
ALTER TASK sync_box_to_stage_task SUSPEND;
```

**Monitoring**

```sql
SELECT *
FROM TABLE(
    INFORMATION_SCHEMA.TASK_HISTORY(
        TASK_NAME => 'sync_box_to_stage_task'
    )
);
```

Also check procedure output、`sync_runs`、`sync_run_files`、`synced_files`、Stage `LIST`、Streamlit cache。
Snowflake `TASK_HISTORY` 用于查看 task runs；`TASK_HISTORY` / `EXTERNAL_ACCESS_HISTORY` / query history 可辅助运维。

---

## 6. Snowflake `put_stream` / `PUT` / `LIST`

### Snowpark upload

Snowflake Python Stored Procedure 可用 Snowpark `FileOperation.put_stream`：

```python
session.file.put_stream(
    input_stream,
    stage_location,
    auto_compress=False,
    overwrite=True,
)
```

- `stage_location` = full Stage path **with prefix and file name**。
- `auto_compress=False`：避免对 raw file 再 gzip。
- `overwrite=True`：允许覆盖 modified file。
- `input_stream` 可以包装 `io.BytesIO(downloaded_bytes)`；
- `source_compression` 要与实际输入格式核对；不要把 binary 当文本。
- **不能**假设 Snowflake SQL `PUT` 可以 `PUT https://...`；Snowflake `PUT` 从客户端本地文件上传。
- Snowflake `PUT AUTO_COMPRESS=FALSE OVERWRITE=TRUE` 是 SnowSQL / Snowflake CLI 的 `PUT` 参数形式；**不要和 SQL procedure `session.file.put_stream` 混淆**。

### `LIST`

```sql
LIST @MY_DB.MY_SCHEMA.MY_STAGE;
LIST @MY_DB.MY_SCHEMA.MY_STAGE/test_data.files;
```

`LIST` output includes `name`, `size`, `md5`, `sha1`, `last_modified` depending on stage / cloud provider；
但 `md5` 不是 Box `sha1`；Snowflake docs note some MD5 values are affected by encryption；
你的 checksum verification should read back file content and calculate SHA1 when needed。

### `COPY INTO`

`COPY INTO table FROM @stage` 只处理 Stage 已有文件；**不负责 Box → Stage raw sync。**
如果 raw file 已经在 Stage，CSV / JSON / Parquet 等 supported formats 才适合 `COPY INTO table`。
XLSX / PDF / HTML / 图片等 raw unstructured file 要留给 renderer / document processing，不直接 `COPY INTO` 普通 table。
**Snowpipe** 是“新文件进入 Stage / cloud storage 后自动加载到 table”，不是“Box → Stage raw sync”。

---

## 7. Current `test_data_lab` 映射

当前仓库已有可复用构件：

```text
app.py
    render_sync_management
    render_stage_dashboard
```

```text
test_data_lab/application/sync_use_case.py
    SyncUseCase.scan_changes()
    SyncUseCase.sync_files(names)
    SyncUseCase.sync_changed()
    added / modified / unchanged / stage_only
    remote size / modified_at / checksum
    per-file SyncResult.failed
    no-delete
```

```text
test_data_lab/source/box.py
    BoxApiSource
    recursive Box listing
    remote sha1
    download bytes
    path safety
```

```text
test_data_lab/source/snowflake.py
    SnowflakeStageSource
    list_files
    read_bytes
    upload_bytes
    session.file.put_stream
    auto_compress=False
    overwrite=True
    stage name normalization
```

```text
test_data_lab/presentation/stage_dashboard.py
    Stage raw file → transform → view
    CSV / Excel / PDF / HTML
    no Box reads
    no sync
```

### 当前已实现

- Box remote metadata + Stage diff；
- added / modified / unchanged / stage_only；
- size + mtime + SHA1 checks；
- Box `sha1`；
- current Stage bytes SHA1 verification for applicable `unchanged/modified` scan；
- per-file sync result；
- raw upload to Snowflake Stage；
- nested `test_data.files/*`；
- `auto_compress=false`；
- `overwrite=true`；
- no-delete；
- scan + **user confirmation** sync；
- Streamlit pure display；
- local `data/` + SiS Stage source selection。

### 当前还未实现

- Snowflake **Stored Procedure wrapper**；
- Snowflake **Task schedule**；
- periodic automatic sync；
- persistent `synced_files` + `sync_runs` + `sync_run_files`；
- run lock；
- concurrency protection；
- full Box retry + `429` / `5xx` / `202` handling；
- `401` refresh + retry；
- remote version re-check；
- downloaded checksum verification；
- post-upload read-back verification；
- atomic temp + replace；
- large-file streaming；
- rename / remote deletion policy；
- production audit + alerting。

---

## 8. 比较与选择

### 8.1 Custom Stored Procedure + Task

**适合**：

- exact raw Box → Snowflake Stage；
- periodic scan；
- only added + modified；
- no auto-delete；
- custom `sha1` matching；
- Streamlit pure rendering；
- current `SyncUseCase` reuse；
- region / edition allows Snowflake external network。

**成本**：需要实现 handler + reliability + tests；
每次 scan、checksum read、download、upload、task run 都有成本；
频繁 schedule + full checksum rescan 会增加 Box API calls、Stage reads、warehouse compute。

### 8.2 Snowflake Openflow Connector for Box

Snowflake 另有 **Openflow Connector for Box**。
原生 connector 可减少自己实现 Box listing / fetching / retries / scheduling。

**Raw Stage customization**：

```text
ListBoxFile
  → FetchBoxFile
  → PutSnowflakeInternalStageFile
```

- `ListBoxFile`：list Box folder；recursive；incremental；add/update scan；
- `FetchBoxFile`：download Box file；
- `PutSnowflakeInternalStageFile`：write raw FlowFile to Snowflake **internal Stage**；`Compression Enabled=false`；destination prefix / filename；overwrite semantics must verify；
- `ListBoxFile` incremental matching includes newer timestamp / different size according to Snowflake docs；
  **not identical to Box `sha1` matching**；
- `ListBoxFile` documented limitation：moving folders out of root may not be captured； no-delete must be checked；
- **Openflow Connector for Box predefined flow** often targets document parsing / chunking / Cortex Search，**不一定 raw mirror**；
- choose this if its matching / output fits； customize flow if you need raw rendering；
- region / edition / deployment restrictions must be checked。

**更适合**：document search / Cortex / enrichment；
或已经有 Openflow 运维，且 connector output + customization 满足 raw file requirement。

### 8.3 External scheduler

```text
Box
  → Airflow / Prefect / Dagster / custom worker
  → Snowflake Stage
```

适合 Snowflake external network disabled；
组织边界不允许 Snowflake 连接 Box；
已有 ETL；
要自己处理 retries / atomic replace / large-file streaming / Box webhooks；
或 Snowflake Openflow unavailable。

### 8.4 Other display choices

不影响 sync choice；display side 可选：

- **Streamlit in Snowflake**：当前 raw multi-format rendering；
- **Snowsight Worksheets / Dashboards**：structured query / KPI；
- **Snowflake Notebooks**：analysis / charts；
- **Snowflake Native Apps**：package + distribute；
- **Snowpark Container Services**：custom container；
- **Snowflake App Runtime**：Node / Next.js；
- **Snowflake Cortex**：document AI / search / Q&A；
- **External BI**：Tableau / Power BI / Looker / Sigma / etc；
- **Snowsight Stage preview/download**：basic。

---

## 9. Verification checklist

### Sync correctness

- [ ] test small `.csv`
- [ ] test `.xlsx`
- [ ] test `.pdf`
- [ ] test `.htm`
- [ ] test `test_data.files/sheet001.htm`
- [ ] test `test_data.files/stylesheet.css`
- [ ] test all nested `test_data.files/imageNNN.png`
- [ ] test other raw unstructured type
- [ ] test added
- [ ] test modified same-size
- [ ] test modified different-size
- [ ] test `sha1` match / mismatch
- [ ] test unchanged second run
- [ ] test stage-only not deleted
- [ ] test remote deletion not deleted
- [ ] test rename policy
- [ ] test remote changes during scan / download
- [ ] test partial per-file failure
- [ ] test retry idempotency
- [ ] test concurrent run blocked
- [ ] test `429` + `Retry-After`
- [ ] test `503`
- [ ] test timeout
- [ ] test `202`
- [ ] test `302` + actual Box download host
- [ ] test large file
- [ ] test invalid path / `..`
- [ ] test case / Unicode / space in filenames
- [ ] test nested folder + recursive scan
- [ ] test overwrite modified + old version safety
- [ ] test checksum read-back
- [ ] test `auto_compress=false`

### Snowflake Task

- [ ] procedure can run standalone first
- [ ] `CREATE TASK` accepts `CALL`
- [ ] schedule syntax
- [ ] `OVERLAP_POLICY=NO_OVERLAP`
- [ ] `USER_TASK_TIMEOUT_MS`
- [ ] `SUSPEND_TASK_AFTER_NUM_FAILURES`
- [ ] `TASK_AUTO_RETRY_ATTEMPTS` only if idempotent
- [ ] task created suspended
- [ ] `ALTER TASK ... RESUME`
- [ ] `EXECUTE TASK` manual test
- [ ] `TASK_HISTORY`
- [ ] audit tables
- [ ] run lock + stale lock
- [ ] scheduled + manual concurrency test

### Stage + rendering

- [ ] `LIST @stage`
- [ ] `LIST @stage/test_data.files`
- [ ] `test_data.csv`
- [ ] `test_data.xlsx`
- [ ] `test_data.pdf`
- [ ] `test_data.files/sheet001.htm`
- [ ] `test_data.files/stylesheet.css`
- [ ] `test_data.files/image001.png` through actual image count
- [ ] `test_data.htm` + `test_data.files` relationship if rendering Excel HTML
- [ ] no auto-compression
- [ ] `st.cache_data.clear()`
- [ ] Streamlit display reads **Stage only**
- [ ] no Box connection from rendering path

---

## 10. 官方参考资料（Snowflake + Box）

### Snowflake Stored Procedure / Snowpark

1. **CREATE PROCEDURE** — Python stored procedure、handler、packages、imports、runtime、`CALLED ON NULL INPUT`、`EXECUTE AS` 等。
   https://docs.snowflake.com/en/sql-reference/sql/create-procedure
2. **Writing stored procedures with SQL and Python** — Snowpark Python stored procedure handler、session、SQL、`$$`、staged handler。
   https://docs.snowflake.com/en/developer-guide/stored-procedure/python/procedure-python-overview
3. **Stored Procedures overview**
   https://docs.snowflake.com/en/developer-guide/stored-procedure/stored-procedures-overview
4. **Stored procedure rights / caller vs owner**
   https://docs.snowflake.com/en/developer-guide/stored-procedure/stored-procedures-rights
5. **Snowpark Python `FileOperation.put_stream`** — full stage path + prefix + file name；`auto_compress`；`overwrite`；`source_compression`；return `PutResult`。
   https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.FileOperation.put_stream
6. **Snowpark Python `FileOperation.put`**
   https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.FileOperation.put
7. **Snowpark Python `FileOperation.get_stream`**
   https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.FileOperation.get_stream

### Snowflake Stage

8. **Stages**
   https://docs.snowflake.com/en/user-guide/stages
9. **CREATE STAGE**
   https://docs.snowflake.com/en/sql-reference/sql/create-stage
10. **PUT** — Snowflake `PUT` uploads client-local files; `AUTO_COMPRESS`; `OVERWRITE`; `SOURCE_COMPRESSION`.
    https://docs.snowflake.com/en/sql-reference/sql/put
11. **GET**
    https://docs.snowflake.com/en/sql-reference/sql/get
12. **LIST** — stage listing；`name` / `size` / `md5` / `sha1` / `last_modified` caveats。
    https://docs.snowflake.com/en/sql-reference/sql/list
13. **REMOVE**
    https://docs.snowflake.com/en/sql-reference/sql/remove
14. **SnowflakeFile** — read Stage files in Snowflake Python handler / Streamlit SiS。
    https://docs.snowflake.com/en/developer-guide/snowpark/reference/python/latest/snowpark/api/snowflake.snowpark.files.SnowflakeFile

### Snowflake Task / Scheduling

15. **CREATE TASK** — `SCHEDULE`；`CALL stored procedure`；`OVERLAP_POLICY`；`USER_TASK_TIMEOUT_MS`；`SUSPEND_TASK_AFTER_NUM_FAILURES`；`TASK_AUTO_RETRY_ATTEMPTS`；newly created tasks suspended。
    https://docs.snowflake.com/en/sql-reference/sql/create-task
16. **ALTER TASK** — `RESUME` / `SUSPEND` / schedule / properties。
    https://docs.snowflake.com/en/sql-reference/sql/alter-task
17. **EXECUTE TASK** — manual run。
    https://docs.snowflake.com/en/sql-reference/sql/execute-task
18. **CALL**
    https://docs.snowflake.com/en/sql-reference/sql/call
19. **Tasks overview**
    https://docs.snowflake.com/en/user-guide/tasks-intro
20. **Task scheduling**
    https://docs.snowflake.com/en/user-guide/tasks-scheduling
21. **Task history**
    https://docs.snowflake.com/en/sql-reference/functions/task_history
22. **Task error notifications**
    https://docs.snowflake.com/en/user-guide/tasks-errors
23. **`SYSTEM$USER_TASK_CANCEL_ONGOING_EXECUTIONS`**
    https://docs.snowflake.com/en/sql-reference/functions/system_user_task_cancel_ongoing_executions

### Snowflake COPY / Snowpipe distinction

24. **COPY INTO table**
    https://docs.snowflake.com/en/sql-reference/sql/copy-into-table
25. **COPY INTO location**
    https://docs.snowflake.com/en/sql-reference/sql/copy-into-location
26. **Snowpipe**
    https://docs.snowflake.com/en/user-guide/data-load-snowpipe-intro
27. **Snowflake supported COPY formats / data types**
    https://docs.snowflake.com/en/sql-reference/sql/copy-into-table

### Snowflake External network access

28. **External Network Access overview** — UDF / procedure；network rules；secrets；private connectivity。
    https://docs.snowflake.com/en/developer-guide/external-network-access/external-network-access-overview
29. **Creating and using External Network Access**
    https://docs.snowflake.com/en/developer-guide/external-network-access/creating-using-external-network-access
30. **External Network Access best practices** — transient errors；retries；reuse connections；handler responsibility。
    https://docs.snowflake.com/en/developer-guide/external-network-access/external-network-access-best-practices
31. **External Network Access troubleshooting**
    https://docs.snowflake.com/en/developer-guide/external-network-access/external-network-access-troubleshooting
32. **CREATE EXTERNAL ACCESS INTEGRATION**
    https://docs.snowflake.com/en/sql-reference/sql/create-external-access-integration
33. **CREATE NETWORK RULE**
    https://docs.snowflake.com/en/sql-reference/sql/create-network-rule
34. **CREATE SECRET**
    https://docs.snowflake.com/en/sql-reference/sql/create-secret
35. **`EXTERNAL_ACCESS_HISTORY`**
    https://docs.snowflake.com/en/sql-reference/account-usage/external_access_history

### Snowflake Openflow Connector for Box

36. **About Openflow Connector for Box**
    https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/box/about
37. **Set up Openflow Connector for Box**
    https://docs.snowflake.com/en/user-guide/data-integration/openflow/connectors/box/setup
38. **`ListBoxFile`**
    https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/listboxfile
39. **`FetchBoxFile`**
    https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/fetchboxfile
40. **`FetchBoxFileInfo`**
    https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/fetchboxfileinfo
41. **`PutSnowflakeInternalStageFile`**
    https://docs.snowflake.com/en/user-guide/data-integration/openflow/processors/putsnowflakeinternalstagefile

### Streamlit in Snowflake

42. **Streamlit in Snowflake**
    https://docs.snowflake.com/en/developer-guide/streamlit/about-streamlit
43. **Runtime environments for Streamlit apps**
    https://docs.snowflake.com/en/developer-guide/streamlit/app-development/runtime-environments
44. **Streamlit cache**
    https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data
45. **Streamlit `st.rerun`**
    https://docs.streamlit.io/develop/api-reference/execution-flow/st.rerun

### Box API

46. **Box `GET /folders/{folder_id}/items`** — recursive listing can be implemented on top；pagination；fields `id,name,type,size,modified_at,sha1`.
    https://developer.box.com/reference/get-folders-id-items/
47. **Box `GET /files/{file_id}`**
    https://developer.box.com/reference/get-files-id/
48. **Box `GET /files/{file_id}/content`** — returns raw contents；follow `302`；`Location` can point to `dl.boxcloud.com`；`202 Retry-After`.
    https://developer.box.com/reference/get-files-id-content/
49. **Box `GET /files/{file_id}/versions`**
    https://developer.box.com/reference/get-files-id-versions/
50. **Box webhooks**
    https://developer.box.com/reference/post-webhooks/
51. **Box API errors / rate limits**
    https://developer.box.com/guides/api-calls/permissions-and-errors/rate-limits/
52. **Box API pagination**
    https://developer.box.com/guides/api-calls/pagination/
53. **Box OAuth**
    https://developer.box.com/guides/authentication/oauth2/

---

## 11. Final recommendation

```text
非结构化 Box → Snowflake Stage periodic sync
    =
Snowflake Python Stored Procedure
    + Snowflake Task schedule
    + persistent synced metadata
    + run lock
    + retry + timeout
    + checksum verification
    + atomic replace if old version safety required
    + per-file audit
    + no-delete policy
```

```text
Snowflake Stage
    → Streamlit pure rendering
```

**不把 sync 放回 Streamlit。**
**不要求把 raw unstructured file 先转成 structured table。**
**不要让 Stage display 与 Box sync management 共享同一个 responsibility。**

**Snowflake Openflow Connector for Box** 是优先评估的原生替代；
**External scheduler** 是 Snowflake 不能连接 Box / 不支持 connector / 组织边界不允许时的替代；
但针对你要求的 exact raw Box → Stage + added/modified + no-delete + checksum matching + pure rendering，
**Snowflake Stored Procedure + Task** 是最贴合的自定义方案。
