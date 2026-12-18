-- ==============================================================================
-- Snowflake 成本治理与资源监控实验（中文注释，待执行）
-- 日期：2026-12-18
-- Snowflake 工作表建议名：20261218-cost-governance-lab.sql（执行后保留未删除）
-- 职责分离：
--   1. ACCOUNTADMIN：创建账户级对象——资源监控器（Resource Monitor）
--   2. SYSADMIN / ACCOUNTADMIN：将资源监控器关联到各个虚拟仓库（Warehouse）
-- ==============================================================================

-- ==============================================================================
-- 第一步：创建资源监控器（归 ACCOUNTADMIN，账户级对象）
-- ==============================================================================
USE ROLE ACCOUNTADMIN;

-- 创建账户级资源监控器：每月 100 信用点限额，80%通知，100%暂停，110%立即暂停
CREATE RESOURCE MONITOR IF NOT EXISTS TEST_DATA_LAB_MONITOR
  WITH CREDIT_QUOTA = 100
       FREQUENCY = MONTHLY
       START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 80 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND
           ON 110 PERCENT DO SUSPEND_IMMEDIATE;

-- 验证资源监控器及其所有者（Owner = ACCOUNTADMIN）
SHOW RESOURCE MONITORS LIKE 'TEST_DATA_LAB_MONITOR';


-- ==============================================================================
-- 第二步：将资源监控器关联到各个虚拟仓库（可由 ACCOUNTADMIN 或仓库属主 SYSADMIN 执行）
-- ==============================================================================
-- 注：所有实验仓库（TEST_DATA_LAB_WH 及 4 个场景仓库）均可关联该监控器，
--     或者为主管理仓库（TEST_DATA_LAB_WH_ADMIN）及核心计算仓库挂载监控。

-- 关联到主实验仓库
ALTER WAREHOUSE TEST_DATA_LAB_WH SET RESOURCE_MONITOR = TEST_DATA_LAB_MONITOR;

-- 关联到只读场景仓库
ALTER WAREHOUSE TEST_DATA_LAB_WH_READ SET RESOURCE_MONITOR = TEST_DATA_LAB_MONITOR;

-- 关联到读写场景仓库
ALTER WAREHOUSE TEST_DATA_LAB_WH_WRITE SET RESOURCE_MONITOR = TEST_DATA_LAB_MONITOR;

-- 关联到管理场景仓库
ALTER WAREHOUSE TEST_DATA_LAB_WH_ADMIN SET RESOURCE_MONITOR = TEST_DATA_LAB_MONITOR;

-- 关联到应用预留仓库
ALTER WAREHOUSE TEST_DATA_LAB_WH_APP SET RESOURCE_MONITOR = TEST_DATA_LAB_MONITOR;


-- ==============================================================================
-- 第三步：验证仓库与资源监控器的关联关系
-- ==============================================================================
SHOW WAREHOUSES LIKE 'TEST_DATA_LAB_WH%';
