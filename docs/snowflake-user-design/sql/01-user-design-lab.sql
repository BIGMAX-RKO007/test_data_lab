-- ==============================================================================
-- Snowflake 企业级用户参数设计与创建实验（中文注释，待执行）
-- 日期：2026-12-18
-- Snowflake 工作表建议名：20261218-user-creation-lab.sql（执行后保留未删除）
-- 职责分离：
--   1. USERADMIN：创建用户（CREATE USER）并配置各项企业级安全与上下文参数
--   2. SECURITYADMIN：将对应角色授予用户（GRANT ROLE TO USER）
-- 用户分类：
--   - 人类用户（Human User）：交互式登录，侧重密码策略、首次登录修改、MFA 引导等
--   - 服务用户（Service/App User）：自动化脚本/ETL访问，侧重专属应用仓库、无交互安全配置
-- ==============================================================================

-- ==============================================================================
-- 第一步：创建用户（归 USERADMIN，企业级参数设计）
-- ==============================================================================
USE ROLE USERADMIN;

-- 1.1 创建人类用户：ANALYST_HUMAN_01
-- 场景：分析师交互式登录 Snowsight，用于只读查询与探索性分析
CREATE USER IF NOT EXISTS ANALYST_HUMAN_01
  PASSWORD = 'SecureHumanPassword2026!'
  LOGIN_NAME = 'ANALYST_HUMAN_01'
  DISPLAY_NAME = 'Analyst Human User 01'
  EMAIL = 'fx369246926@gmail.com'
  DEFAULT_ROLE = TEST_DATA_LAB_READER
  DEFAULT_WAREHOUSE = TEST_DATA_LAB_WH_READ
  DEFAULT_NAMESPACE = TEST_DATA_DB.LAB
  MUST_CHANGE_PASSWORD = TRUE
  COMMENT = '人类用户：用于分析师交互式登录，默认只读角色与只读仓库';

-- 1.2 创建服务/机器用户：ETL_APP_SERVICE_01
-- 场景：自动化 ETL 脚本、后端服务通过 JDBC/Python Connector 无交互访问
CREATE USER IF NOT EXISTS ETL_APP_SERVICE_01
  PASSWORD = 'SecureServicePassword2026!'
  LOGIN_NAME = 'ETL_APP_SERVICE_01'
  DISPLAY_NAME = 'ETL App Service User 01'
  EMAIL = 'fx369246926+etl@gmail.com'
  DEFAULT_ROLE = TEST_DATA_LAB_APP_ROLE
  DEFAULT_WAREHOUSE = TEST_DATA_LAB_WH_APP
  DEFAULT_NAMESPACE = TEST_DATA_DB.LAB
  MUST_CHANGE_PASSWORD = FALSE
  COMMENT = '服务用户：用于自动化 ETL/API 访问，绑定应用预留仓库与服务角色';

-- 验证用户已创建
SHOW USERS LIKE '%ANALYST_HUMAN_01%';
SHOW USERS LIKE '%ETL_APP_SERVICE_01%';


-- ==============================================================================
-- 第二步：将角色授予用户（归 SECURITYADMIN）
-- ==============================================================================
USE ROLE SECURITYADMIN;

-- 2.1 将只读角色授予人类用户
GRANT ROLE TEST_DATA_LAB_READER TO USER ANALYST_HUMAN_01;

-- 2.2 将应用角色授予服务用户
GRANT ROLE TEST_DATA_LAB_APP_ROLE TO USER ETL_APP_SERVICE_01;

-- 验证用户角色授权结果
SHOW GRANTS TO USER ANALYST_HUMAN_01;
SHOW GRANTS TO USER ETL_APP_SERVICE_01;

-- 显式切回 ACCOUNTADMIN（恢复日常超级管理员上下文，如需）
-- USE ROLE ACCOUNTADMIN;
