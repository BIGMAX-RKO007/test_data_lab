# 分类：Snowflake RBAC 关系梳理（2026-12-13）

> 本目录用于归档「本次沟通」的结论与可执行 SQL，方便后期回顾。
> 重点记录**已正确执行并验证**的结论；错误与修正过程保留在 `audit-log.md` 与截图中。

## 1. 环境信息（已验证）

| 项目 | 值 |
| --- | --- |
| 组织 / 账号 | `nqmuyih / zd49383`（区域 ap-southeast-2） |
| 控制台地址 | `https://app.snowflake.com/nqmuyih/zd49383/` |
| 登录用户 | `HANSYOU`（ACCOUNTADMIN） |
| 试用额度 | $400 / $400，30 天有效 |
| 工作表位置 | My Workspace（`USER$HANSYOU.PUBLIC.DEFAULT$`） |

## 2. 正确执行的结论

### 2.1 角色与用户清单（SHOW ROLES / SHOW USERS 实测）

- 角色 7 个：`ACCOUNTADMIN`、`ORGADMIN`、`SECURITYADMIN`、`SYSADMIN`、`USERADMIN`、`SNOWFLAKE_LEARNING_ROLE`、`PUBLIC`。
- 用户 1 个：`HANSYOU`。

### 2.2 RBAC 关系图（SHOW GRANTS + RESULT_SCAN 实测）

```
HANSYOU  （唯一用户；被授予 ACCOUNTADMIN、ORGADMIN）
 ├─ ACCOUNTADMIN   ← 3,337 条授权，账户级权限最完整
 │   ├─ SYSADMIN
 │   ├─ SECURITYADMIN
 │   │   └─ USERADMIN
 │   └─ SNOWFLAKE_LEARNING_ROLE
 └─ ORGADMIN

PUBLIC  （默认角色，所有用户/角色自动继承）
```

角色层级边（4 条，查询结果截图 `20261213-05-role-hierarchy-result.jpg`）：

| 拥有者（GRANTEE_NAME） | 被授予角色（NAME） | PRIVILEGE |
| --- | --- | --- |
| ACCOUNTADMIN | SECURITYADMIN | USAGE |
| ACCOUNTADMIN | SNOWFLAKE_LEARNING_ROLE | USAGE |
| ACCOUNTADMIN | SYSADMIN | USAGE |
| SECURITYADMIN | USERADMIN | USAGE |

用户授权：`HANSYOU` 持有 `ACCOUNTADMIN`、`ORGADMIN` 的 USAGE；另拥有数据库 `USER$HANSYOU`（schema `LOCAL`、`PUBLIC`）及 workspace 的 OWNERSHIP。

### 2.3 关键经验（正确做法）

1. **新账号不要依赖 ACCOUNT_USAGE 做即时审计**：`GRANTS_TO_ROLES` / `GRANTS_TO_USERS` 视图延迟最长 **120 分钟**（官方文档确认），本次查询均为 0 行。改用 `SHOW GRANTS` + `RESULT_SCAN(LAST_QUERY_ID())` 实时读取。
2. **字段名以 `DESC VIEW` 为准**：`GRANTS_TO_ROLES` 的对象名是 `NAME`（不是 `TABLE_NAME`）；`GRANTS_TO_USERS` 的角色列是 `ROLE`（不是 `ROLE_NAME`）。官方文档与实测一致。
3. **`RESULT_SCAN(LAST_QUERY_ID())` 不能单独重跑那条 SELECT**：单独执行会自引用失败；应与前一条 `SHOW` 一起 Run All，或改用显式 query id。
4. **`SHOW GRANTS TO ROLE ACCOUNTADMIN` 很慢**（本次约 46 秒、3,337 行）；用 `RESULT_SCAN('<query_id>')` 复用结果，避免重复执行。
5. `SHOW GRANTS ON ACCOUNT` 返回 166 行账户级权限，ACCOUNTADMIN 权限非常完整。

## 3. 本次产出（均已留痕、未删除）

| 类型 | 位置 |
| --- | --- |
| 工作区 SQL（中文注释） | `sql/01-rbac-relationship-audit.sql`、`sql/02-rbac-hierarchy-live.sql` |
| Snowflake 工作表 | `20261213_rbac_relationship_audit.sql`、`20261213_rbac_hierarchy_live.sql` |
| 截图 | `../../screenshots/20261213-01..05-*.jpg` |
| 完整操作日志 | `../../audit-log.md` |

## 4. 官方文档参考

- 文档入口：<https://docs.snowflake.com/en/>
- AI 索引：<https://docs.snowflake.com/llms.txt>（排查报错时先查 SQL Reference）
- `GRANTS_TO_ROLES` view：<https://docs.snowflake.com/en/sql-reference/account-usage/grants_to_roles.md>
- `GRANTS_TO_USERS` view：<https://docs.snowflake.com/en/sql-reference/account-usage/grants_to_users.md>
- 两页均确认延迟最长 120 分钟，且字段为 `NAME` / `ROLE`。
