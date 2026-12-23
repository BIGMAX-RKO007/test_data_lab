-- ==============================================================================
-- 模块：Snowflake 真实测试数据 (XBRL CSV) 导入与 Dashboard 聚合查询脚本
-- 日期：2026-12-19
-- 流程：
--   1. 使用 SYSADMIN 创建专属 Schema: TEST_DATA_DB.DASHBOARD_DEMO
--   2. 创建内部 Stage: DEMO_CSV_STAGE
--   3. 创建 CSV 文件格式 (UTF-16, Tab 分隔)
--   4. 通过 PUT 命令上传本地 data/XBRL_TO_CSV/ 真实 CSV 文件到 Stage
--   5. 使用 COPY INTO 将数据导入原始表 XBRL_METRICS_TABLE
--   6. 清洗并生成 XBRL_CLEANED_TABLE (去除双引号，转换数值类型)
--   7. 编写 Dashboard 聚合查询
-- ==============================================================================

USE ROLE SYSADMIN;
USE DATABASE TEST_DATA_DB;
CREATE SCHEMA IF NOT EXISTS TEST_DATA_DB.DASHBOARD_DEMO;
USE SCHEMA DASHBOARD_DEMO;
USE WAREHOUSE TEST_DATA_LAB_WH_WRITE;

-- 1. 创建内部 Stage
CREATE OR REPLACE STAGE DEMO_CSV_STAGE
  COMMENT = 'Internal stage for real XBRL CSV test data';

-- 2. 创建文件格式（适配 UTF-16 与 Tab 分隔）
CREATE OR REPLACE FILE FORMAT FF_CSV_UTF16 
  TYPE = CSV 
  FIELD_DELIMITER = '\t' 
  SKIP_HEADER = 1 
  ENCODING = 'UTF-16';

-- 3. 创建原始表
CREATE OR REPLACE TABLE XBRL_METRICS_TABLE (
    ELEMENT_ID STRING,
    ITEM_NAME STRING,
    CONTEXT_ID STRING,
    RELATIVE_YEAR STRING,
    CONSOLIDATED_INDIVIDUAL STRING,
    PERIOD_POINT STRING,
    UNIT_ID STRING,
    UNIT STRING,
    METRIC_VALUE STRING
);

-- 4. 执行上传 (命令行中执行: PUT file://data/XBRL_TO_CSV/jpcrp030000-asr-001_E05438-000_2026-03-31_01_2026-06-19.csv @DEMO_CSV_STAGE AUTO_COMPRESS=TRUE;)

-- 5. 执行 COPY INTO
COPY INTO XBRL_METRICS_TABLE
FROM @DEMO_CSV_STAGE/jpcrp030000-asr-001_E05438-000_2026-03-31_01_2026-06-19.csv.gz
FILE_FORMAT = (FORMAT_NAME = FF_CSV_UTF16)
ON_ERROR = 'CONTINUE';

-- 6. 清洗表生成
CREATE OR REPLACE TABLE XBRL_CLEANED_TABLE AS
SELECT 
    REPLACE(ELEMENT_ID, '"', '') AS ELEMENT_ID,
    REPLACE(ITEM_NAME, '"', '') AS ITEM_NAME,
    REPLACE(CONTEXT_ID, '"', '') AS CONTEXT_ID,
    REPLACE(RELATIVE_YEAR, '"', '') AS RELATIVE_YEAR,
    REPLACE(CONSOLIDATED_INDIVIDUAL, '"', '') AS CONSOLIDATED_INDIVIDUAL,
    REPLACE(PERIOD_POINT, '"', '') AS PERIOD_POINT,
    REPLACE(UNIT_ID, '"', '') AS UNIT_ID,
    REPLACE(UNIT, '"', '') AS UNIT,
    TRY_CAST(REPLACE(METRIC_VALUE, '"', '') AS FLOAT) AS METRIC_VALUE
FROM XBRL_METRICS_TABLE;

-- ==============================================================================
-- 7. 用于 Dashboard 的核心聚合查询
-- ==============================================================================

-- 7.1 核心财务指标排名 (Top 10 项目平均值/总和)
SELECT 
    ITEM_NAME,
    COUNT(*) AS record_count,
    SUM(METRIC_VALUE) AS total_metric_value,
    AVG(METRIC_VALUE) AS avg_metric_value
FROM XBRL_CLEANED_TABLE
WHERE METRIC_VALUE IS NOT NULL
GROUP BY ITEM_NAME
ORDER BY total_metric_value DESC
LIMIT 10;

-- 7.2 按合并/个别维度 (CONSOLIDATED_INDIVIDUAL) 统计指标分布
SELECT 
    CONSOLIDATED_INDIVIDUAL,
    COUNT(*) AS count,
    AVG(METRIC_VALUE) AS avg_value
FROM XBRL_CLEANED_TABLE
WHERE METRIC_VALUE IS NOT NULL
GROUP BY CONSOLIDATED_INDIVIDUAL;
