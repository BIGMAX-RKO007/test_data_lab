# Snowflake 企业级用户参数设计与创建实验文档

## 1. 实验目标
- 遵循企业级权限分权与 IAM 规范，区分**人类用户（Human User）**与**服务/机器用户（Service/App User）**的差异化参数设计。
- 使用 `USERADMIN` 创建用户并精细化配置默认上下文（`DEFAULT_ROLE`、`DEFAULT_WAREHOUSE`、`DEFAULT_NAMESPACE`）及安全策略（`MUST_CHANGE_PASSWORD`）。
- 使用 `SECURITYADMIN` 将对应业务角色授予相应用户。

---

## 2. 用户参数设计与分类对比

| 用户名 | 用户类型 | 职责与场景 | 默认角色 (`DEFAULT_ROLE`) | 默认仓库 (`DEFAULT_WAREHOUSE`) | 核心安全参数设计 |
|---|---|---|---|---|---|
| `ANALYST_HUMAN_01` | **人类用户** (Human) | 分析师通过 Snowsight / Web UI 交互式登录查询 | `TEST_DATA_LAB_READER` | `TEST_DATA_LAB_WH_READ` | `MUST_CHANGE_PASSWORD = TRUE`（强制首次登录修改密码），配备个人邮箱。 |
| `ETL_APP_SERVICE_01` | **服务用户** (Service) | 自动化脚本、n8n 工作流、ETL 管道无交互式访问 | `TEST_DATA_LAB_APP_ROLE` | `TEST_DATA_LAB_WH_APP` | `MUST_CHANGE_PASSWORD = FALSE`（服务账号通常由运维统一管理凭据，不强制交互修改）。 |

---

## 3. 权限分权原则

1. **创建用户（CREATE USER）**：归 **`USERADMIN`** 角色。
2. **授予角色（GRANT ROLE TO USER）**：归 **`SECURITYADMIN`** 角色。

---

## 4. 产出与留痕清单

| 类型 | 位置 |
|------|------|
| 设计文档 | `docs/snowflake-user-design/README.md` |
| 中文注释 SQL 脚本 | `docs/snowflake-user-design/sql/01-user-design-lab.sql` |
| Python 执行脚本 | `docs/snowflake-user-design/py/create_users.py` |
| 执行结果留痕 | `docs/snowflake-user-design/py/create_users_result.log` |
| 操作日志 | `../../audit-log.md` |
