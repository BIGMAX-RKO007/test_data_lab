# Snowflake 成本治理与资源监控实验文档

## 1. 实验目标
- 遵循企业级权限分权原则，明确**账户级对象（资源监控器）归 ACCOUNTADMIN**，**数据对象（虚拟仓库）归 SYSADMIN**。
- 创建月度信用点资源监控器（`TEST_DATA_LAB_MONITOR`，100 信用点/月），并将其关联到项目中的所有虚拟仓库（默认仓库及 4 个场景仓库），实现精细化成本治理与防超支。

---

## 2. 职责分权设计

| 操作 | 执行角色 | 原因 / 权限范围 |
|------|---------|----------------|
| `CREATE RESOURCE MONITOR` | `ACCOUNTADMIN` | 资源监控器属于账户级管理对象，非 SYSADMIN 权限范围。SHOW 确认其 Owner 为 `ACCOUNTADMIN`。 |
| `ALTER WAREHOUSE ... SET RESOURCE_MONITOR` | `ACCOUNTADMIN` 或 `SYSADMIN`（仓库属主） | 仓库属主（SYSADMIN）或超级管理员（ACCOUNTADMIN）均可将监控器绑定到仓库。 |

---

## 3. 关联执行脚本与留痕

- **Python 执行脚本**：`docs/snowflake-cost-governance/py/assign_resource_monitor.py`
- **执行结果留痕日志**：`docs/snowflake-cost-governance/py/assign_resource_monitor_result.log`
- **Snowflake 工作表**：`20261218-cost-governance-lab.sql`（执行后保留未删除）

---

## 4. 产出与留痕清单

| 类型 | 位置 |
|------|------|
| 设计与说明文档 | `docs/snowflake-cost-governance/README.md` |
| 中文注释 SQL 脚本 | `docs/snowflake-cost-governance/sql/01-cost-governance-lab.sql` |
| Python 执行脚本 | `docs/snowflake-cost-governance/py/assign_resource_monitor.py` |
| 执行结果留痕 | `docs/snowflake-cost-governance/py/assign_resource_monitor_result.log` |
| 操作日志 | `../../audit-log.md` |
