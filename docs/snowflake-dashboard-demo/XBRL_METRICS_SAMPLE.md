# XBRL 财务指标样本表 (XBRL_METRICS_SAMPLE) 说明与脚本

## 1. 概述
本文档记录了从原始表 `XBRL_METRICS_TABLE` 复制前 31 行并进行指标值规范化处理（`METRIC_VALUE` 更新为 `384373`）的样本表 `XBRL_METRICS_SAMPLE` 的完整 SQL 脚本。

## 2. 完整 SQL 脚本（独立可执行）
完整的建表语句和 31 行 INSERT 语句已归档到：
- `docs/snowflake-dashboard-demo/sql/02-metrics-sample-insert.sql`
该文件可直接在 Snowflake Worksheet 中执行（包含 `USE ROLE SYSADMIN; ...` 及完整 `CREATE TABLE` / `INSERT INTO ... VALUES` 语句）。

若需要从原始表复制并更新值，可用以下核心 SQL：
```sql
-- 切换到对应的库和架构
USE ROLE SYSADMIN;
USE DATABASE TEST_DATA_DB;
USE SCHEMA DASHBOARD_DEMO;
USE WAREHOUSE TEST_DATA_LAB_WH_WRITE;

-- 1. 基于 XBRL_METRICS_TABLE 复制前 31 行创建样本表
CREATE OR REPLACE TABLE XBRL_METRICS_SAMPLE AS
SELECT * FROM (
    SELECT TOP 31 * FROM XBRL_METRICS_TABLE
);

-- 2. 将样本表中的指标值统一更新为 384373
UPDATE XBRL_METRICS_SAMPLE 
SET METRIC_VALUE = '384373'
WHERE METRIC_VALUE IS NOT NULL;
```

## 3. 验证结果
- **行数**：31 行
- **`METRIC_VALUE` 取值**：统一为 `'384373'`
