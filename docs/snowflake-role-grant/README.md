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
| `TEST_DATA_LAB_WRITER` | 读写操作员 | SELECT / INSERT / UPDATE / DELETE 表；USAGE Stage/File Format |
| `TEST_DATA_LAB_ADMIN` | 实验室管理员 | 对所有实验对象完整权限（含 STREAM、序列） |
| `TEST_DATA_LAB_APP_ROLE` | 应用/流程角色 | 预留，后续按最小权限补充 |

### 2.2 授权矩阵（角色 → DB 对象）

| 对象 | 对象类型 | READER | WRITER | ADMIN | APP_ROLE | 说明 |
| --- | --- | --- | --- | --- | --- | --- |
| `TEST_DATA_DB` | DATABASE | USAGE | USAGE | USAGE | — | 进入数据库的前置权限 |
| `TEST_DATA_DB.LAB` | SCHEMA | USAGE | USAGE | USAGE | — | 进入 Schema 的前置权限 |
| `TEST_DATA_LAB_WH` | WAREHOUSE | USAGE | USAGE | USAGE | — | 执行查询所需计算 |
| `SAMPLE_EVENTS` | TABLE | SELECT | SELECT/INSERT/UPDATE/DELETE | 全部 | — | 核心事件表 |
| `V_SAMPLE_EVENTS` | VIEW | SELECT | SELECT | SELECT | — | 只读视图，屏蔽敏感列 |
| `LAB_STAGE` | STAGE | — | USAGE | USAGE | — | 文件暂存区 |
| `CSV_LAB_FORMAT` | FILE FORMAT | — | USAGE | USAGE | — | CSV 解析规则 |
| `SAMPLE_EVENTS_STREAM` | STREAM | — | — | USAGE | — | 变更数据捕获（CDC） |
| `EVENT_SEQ` | SEQUENCE | — | USAGE | USAGE | — | 主键序列 |

### 2.3 用户 → 角色

| 用户 | 被授予角色 |
| --- | --- |
| `HANSYOU` | `TEST_DATA_LAB_READER`、`TEST_DATA_LAB_WRITER`、`TEST_DATA_LAB_ADMIN` |

## 3. 可执行 SQL（中文注释）

位置：`docs/snowflake-role-grant/sql/01-role-grant-lab.sql`  
Snowflake 工作表建议名：`20261218-role-grant-lab.sql`

执行顺序（必须按此顺序，跨三个角色边界）：

1. `USE ROLE USERADMIN;` → `CREATE ROLE ...`（创建 4 个角色）
2. `USE ROLE SECURITYADMIN;` → `GRANT ROLE ... TO USER HANSYOU;`
3. `USE ROLE SYSADMIN;` → `GRANT USAGE ON DATABASE/SCHEMA/WAREHOUSE ...; GRANT SELECT/INSERT/... ON TABLE/VIEW/STAGE/... TO ROLE ...`

## 4. 关键经验（正确做法）

1. **角色创建归 USERADMIN/SECURITYADMIN/ACCOUNTADMIN**：SYSADMIN 默认不能 `CREATE ROLE`，必须先切回具备权限的角色。
2. **对象权限归对象属主**：只有对象属主（或持有 `MANAGE GRANTS` 的角色）才能 `GRANT <privilege> ON <object> TO <role>`。本次对象属主为 SYSADMIN，故第 3 步切回 SYSADMIN。
3. **必须先授 USAGE**：对 DATABASE、SCHEMA、WAREHOUSE 必须先授 `USAGE`，角色才能“进入”并使用下层对象。
4. **`SHOW GRANTS TO ROLE <name>` 验证**：执行完后用 `SHOW GRANTS TO ROLE TEST_DATA_LAB_ADMIN;` 等验证权限是否生效。
5. **新账号 ACCOUNT_USAGE 延迟最长 120 分钟**：验证授权以 `SHOW GRANTS` + `RESULT_SCAN` 为准，不要依赖 `GRANTS_TO_ROLES` 视图即时查询。

## 5. 产出与留痕

| 类型 | 位置 |
| --- | --- |
| 设计文档 | `docs/snowflake-role-grant/README.md` |
| 中文注释 SQL | `docs/snowflake-role-grant/sql/01-role-grant-lab.sql` |
| Snowflake 工作表 | `20261218-role-grant-lab.sql`（执行后保留未删除） |
| 验证截图 | `../../screenshots/`（执行后补充） |
| 操作日志 | `../../audit-log.md` |

## 6. 官方文档参考

- 文档入口：<https://docs.snowflake.com/en/>
- CREATE ROLE：<https://docs.snowflake.com/en/sql-reference/sql/create-role>
- GRANT <privileges>：<https://docs.snowflake.com/en/sql-reference/sql/grant-privileges>
- GRANT <role>：<https://docs.snowflake.com/en/sql-reference/sql/grant-role>
- SHOW GRANTS：<https://docs.snowflake.com/en/sql-reference/sql/show-grants>