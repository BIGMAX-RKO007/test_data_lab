# 分类：Snowflake 角色与对象授权（2026-12-18）

> 归档「创建角色 + 将角色与 DB 对象绑定」的设计与可执行 SQL。遵循 Snowflake 企业级职责分离：USERADMIN 建角色、SECURITYADMIN 做授权、SYSADMIN（对象属主）赋对象权限。

## 1. 环境前提（已验证）

| 项目 | 值 |
| --- | --- |
| 账号 / 区域 | `nqmuyih / zd49383`（ap-southeast-2） |
| 当前登录用户 | `HANSYOU`（ACCOUNTADMIN） |
| 已有对象（属主 SYSADMIN） | DATABASE `TEST_DATA_DB`、SCHEMA `LAB`、WAREHOUSE `TEST_DATA_LAB_WH`、TABLE/VIEW/STAGE/FILE FORMAT/STREAM 等 |
| 现有角色链 | `ACCOUNTADMIN → SECURITYADMIN → USERADMIN` |

## 2. 角色设计（创建与授予）

### 2.1 角色清单

| 角色 | 用途 | 允许的对象操作 |
| --- | --- | --- |
| `TEST_DATA_LAB_READER` | 只读消费者 | SELECT 表、视图 |
| `TEST_DATA_LAB_WRITER` | 读写操作员 | SELECT / INSERT / UPDATE / DELETE 表；USAGE Stage/File Format/Sequence |
| `TEST_DATA_LAB_ADMIN` | 实验室管理员 | 对所有实验对象完整权限，含 SCHEMA 级常用创建权限（参考图中常用权限） |
| `TEST_DATA_LAB_APP_ROLE` | 应用/流程角色 | 预留，后续按最小权限补充 |

### 2.2 授权矩阵（角色 → DB 对象）

| 对象 | 对象类型 | READER | WRITER | ADMIN | APP_ROLE | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| `TEST_DATA_DB` | DATABASE | USAGE | USAGE | USAGE | — | 进入数据库的前置权限 |
| `TEST_DATA_DB.LAB` | SCHEMA | USAGE | USAGE | USAGE + 常用 CREATE\* | — | 进入 Schema 的前置权限；ADMIN 额外拥有图中常用创建权限 |
| `TEST_DATA_LAB_WH_READ` | WAREHOUSE | USAGE | — | — | — | 只读场景仓库（XSMALL，60 秒自动挂起），对象创建归 snowflake-sysadmin-objects，本处仅授 USAGE |
| `TEST_DATA_LAB_WH_WRITE` | WAREHOUSE | — | USAGE | — | — | 读写场景仓库（SMALL，120 秒自动挂起），对象创建归 snowflake-sysadmin-objects，本处仅授 USAGE |
| `TEST_DATA_LAB_WH_ADMIN` | WAREHOUSE | — | — | USAGE + MONITOR | — | 管理场景仓库（MEDIUM，300 秒自动挂起，关联资源监控器），对象创建归 snowflake-sysadmin-objects，本处仅授 USAGE+MONITOR |
| `TEST_DATA_LAB_WH_APP` | WAREHOUSE | — | — | — | USAGE | 应用预留仓库（XSMALL，60 秒自动挂起），对象创建归 snowflake-sysadmin-objects，本处仅授 USAGE |
| `SAMPLE_EVENTS` | TABLE | SELECT | SELECT/INSERT/UPDATE/DELETE | ALL | — | 核心事件表 |
| `V_SAMPLE_EVENTS` | VIEW | SELECT | SELECT | SELECT | — | 只读视图，屏蔽敏感列 |
| `LAB_STAGE` | STAGE | — | READ/WRITE | READ/WRITE | — | 文件暂存区（内部 Stage 不支持 USAGE，使用 READ/WRITE） |
| `CSV_LAB_FORMAT` | FILE FORMAT | — | USAGE | USAGE | — | CSV 解析规则 |
| `SAMPLE_EVENTS_STREAM` | STREAM | — | — | SELECT | — | 变更数据捕获（CDC，Stream 不支持 USAGE，使用 SELECT） |
| `EVENT_SEQ` | SEQUENCE | — | USAGE | USAGE | — | 主键序列 |

### 2.3 角色层级（自定义角色挂在 SYSADMIN 下）

| 子角色（被授予） | 父角色（继承者） | 说明 |
| --- | --- | --- |
| `TEST_DATA_LAB_READER` | `SYSADMIN` | SYSADMIN 继承只读角色权限 |
| `TEST_DATA_LAB_WRITER` | `SYSADMIN` | SYSADMIN 继承读写角色权限 |
| `TEST_DATA_LAB_ADMIN` | `SYSADMIN` | SYSADMIN 继承管理员角色权限 |
| `TEST_DATA_LAB_APP_ROLE` | `SYSADMIN` | SYSADMIN 继承应用角色权限 |

实现方式：`GRANT ROLE <自定义角色> TO ROLE SYSADMIN;`  
效果：`SYSADMIN` 可继承所有业务自定义角色的权限，便于统一管理、审计与日常运维；日常操作也可退出 `ACCOUNTADMIN`，改用 `SYSADMIN`。

### 2.4 用户 → 角色

| 用户 | 被授予角色 |
| --- | --- |
| `HANSYOU` | `TEST_DATA_LAB_READER`、`TEST_DATA_LAB_WRITER`、`TEST_DATA_LAB_ADMIN` |

## 3. 可执行 SQL（中文注释）

位置：`docs/snowflake-role-grant/sql/01-role-grant-lab.sql`  
Snowflake 工作表建议名：`20261218-role-grant-lab.sql`

执行顺序（必须按此顺序，跨三个角色边界）：

1. `USE ROLE USERADMIN;` → `CREATE ROLE ...`（创建 4 个角色）
2. `USE ROLE SECURITYADMIN;` → `GRANT ROLE ... TO USER HANSYOU;`
3. `USE ROLE SYSADMIN;` → `GRANT USAGE/SELECT/INSERT/UPDATE/DELETE/ALL/CREATE\*/MONITOR ON <对象> TO ROLE ...`；再 `GRANT ROLE <自定义角色> TO ROLE SYSADMIN;`
4. `SHOW GRANTS TO ROLE <name>` 验证

## 4. 关键经验（正确做法）

1. **角色创建归 USERADMIN/SECURITYADMIN/ACCOUNTADMIN**：SYSADMIN 默认不能 `CREATE ROLE`，必须先切回具备权限的角色。
2. **对象权限归对象属主**：只有对象属主（或持有 `MANAGE GRANTS` 的角色）才能 `GRANT <privilege> ON <object> TO <role>`。本次对象属主为 SYSADMIN，故第 3 步切回 SYSADMIN。
3. **必须先授 USAGE**：对 DATABASE、SCHEMA、WAREHOUSE 必须先授 `USAGE`，角色才能“进入”并使用下层对象。
3.1 **Stage/File Format/Stream 权限特殊性**：内部 Stage 不支持 `USAGE`，需用 `READ, WRITE`；Stream 不支持 `USAGE`，需用 `SELECT`。已在脚本中修正。
3.2 **Warehouse 按场景拆分**：不同角色使用不同 warehouse，实现成本与权限隔离。
   - READER → TEST_DATA_LAB_WH_READ（XSMALL，60s 挂起）
   - WRITER → TEST_DATA_LAB_WH_WRITE（SMALL，120s 挂起）
   - ADMIN → TEST_DATA_LAB_WH_ADMIN（MEDIUM，300s 挂起，关联资源监控器）
   - APP_ROLE → TEST_DATA_LAB_WH_APP（XSMALL，60s 挂起）
   - ADMIN 额外拥有 WH_ADMIN 的 MONITOR 权限，可监控仓库使用情况。
3.3 **Adaptive Warehouse 限制**：ap-southeast-2 区域仓库默认为 ADAPTIVE 类型，不支持 `INITIALLY_SUSPENDED` 和手动 `SUSPEND`，Snowflake 根据工作负载自动管理挂起/恢复。现有 TEST_DATA_LAB_WH 为 ADAPTIVE 类型，已更新 comment 标注。
3.4 **Warehouse 对象创建与授权职责分离**：Warehouse 对象的 `CREATE WAREHOUSE`（对象创建）归 `snowflake-sysadmin-objects` 目录（SYSADMIN 建对象）；`GRANT USAGE/MONITOR ON WAREHOUSE`（权限授权）归 `snowflake-sysadmin-objects` 目录下的 SQL 文件。本目录（snowflake-role-grant）仅负责 Warehouse 权限的授予，不负责 Warehouse 对象本身的创建。
4. **所有业务自定义角色挂在 SYSADMIN 下**：`GRANT ROLE <custom> TO ROLE SYSADMIN`，让 SYSADMIN 继承自定义角色权限，便于统一管理与审计。
5. **`SHOW GRANTS TO ROLE <name>` 验证**：执行完后用 `SHOW GRANTS TO ROLE TEST_DATA_LAB_ADMIN;` 等验证权限是否生效。
6. **新账号 ACCOUNT_USAGE 延迟最长 120 分钟**：验证授权以 `SHOW GRANTS` + `RESULT_SCAN` 为准，不要依赖 `GRANTS_TO_ROLES` 视图即时查询。

## 5. 产出与留痕

| 类型 | 位置 |
| --- | --- |
| 设计文档 | `docs/snowflake-role-grant/README.md` |
| 中文注释 SQL | `docs/snowflake-role-grant/sql/01-role-grant-lab.sql` |
| Python 执行脚本 | `docs/snowflake-role-grant/py/execute_role_grant.py` |
| Python 权限修正脚本 | `docs/snowflake-role-grant/py/fix_stage_stream.py` |
| 执行结果留痕 | `docs/snowflake-role-grant/py/execute_role_grant_result.log` |
| Snowflake 工作表 | `20261218-role-grant-lab.sql`（执行后保留未删除） |
| 验证截图 | `../../screenshots/`（执行后补充） |
| 操作日志 | `../../audit-log.md` |

## 6. 官方文档参考

- 文档入口：<https://docs.snowflake.com/en/>
- CREATE ROLE：<https://docs.snowflake.com/en/sql-reference/sql/create-role>
- GRANT <privileges>：<https://docs.snowflake.com/en/sql-reference/sql/grant-privileges>
- GRANT <role>：<https://docs.snowflake.com/en/sql-reference/sql/grant-role>
- SHOW GRANTS：<https://docs.snowflake.com/en/sql-reference/sql/show-grants>