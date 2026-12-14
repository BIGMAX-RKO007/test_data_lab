-- ==============================================================================
-- 01 · Snowflake RBAC 关系梳理（只读审计，不修改任何权限）
-- 日期：2026-12-13
-- 执行位置：Snowflake 工作表 20261213_rbac_relationship_audit.sql（Run All）
-- 说明：ACCOUNT_USAGE 有最长 120 分钟延迟；SHOW 命令为实时状态
-- ==============================================================================

-- 0. 当前会话上下文：确认账号、区域、登录用户与当前角色
SELECT CURRENT_ACCOUNT()            AS 账号名,
       CURRENT_REGION()             AS 区域,
       CURRENT_ORGANIZATION_NAME()  AS 组织名,
       CURRENT_USER()               AS 登录用户,
       CURRENT_ROLE()               AS 当前角色,
       CURRENT_WAREHOUSE()          AS 当前仓库;

-- 1. 实时对象概览：角色、用户、仓库、数据库
SHOW ROLES;
SHOW USERS;
SHOW WAREHOUSES;
SHOW DATABASES;

-- 2. 字段结构确认：避免不同版本字段名差异导致报错
--    实测：对象名列是 NAME，用户授予列是 ROLE
DESC VIEW SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_ROLES;
DESC VIEW SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_USERS;

-- 3. 角色 -> 对象 的授权明细（仅当前有效；NAME 即被授权对象名）
SELECT GRANTEE_NAME  AS 被授权角色,
       GRANTED_TO    AS 授予目标类型,
       GRANTED_ON    AS 对象类型,
       NAME          AS 对象名,
       TABLE_CATALOG AS 数据库名,
       TABLE_SCHEMA  AS Schema名,
       PRIVILEGE     AS 权限,
       GRANT_OPTION  AS 可否转授,
       GRANTED_BY    AS 授权者,
       CREATED_ON    AS 创建时间
FROM SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_ROLES
WHERE DELETED_ON IS NULL
ORDER BY 被授权角色, 对象类型, 对象名;

-- 4. 角色 -> 角色 的层级关系（GRANTED_ON = 'ROLE' 即为角色授予）
SELECT GRANTEE_NAME AS 上级角色,
       NAME         AS 被授予角色,
       PRIVILEGE    AS 权限,
       GRANTED_BY   AS 授权者,
       CREATED_ON   AS 创建时间
FROM SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_ROLES
WHERE DELETED_ON IS NULL
  AND GRANTED_ON = 'ROLE'
ORDER BY 上级角色, 被授予角色;

-- 5. 用户 -> 角色 的授予明细（列名为 ROLE，不是 ROLE_NAME）
SELECT GRANTEE_NAME AS 用户名,
       ROLE         AS 角色名,
       GRANTED_TO   AS 授予目标类型,
       GRANTED_BY   AS 授权者,
       CREATED_ON   AS 创建时间,
       EXPIRES_ON   AS 到期时间
FROM SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_USERS
WHERE DELETED_ON IS NULL
ORDER BY 用户名, 角色名;

-- 6. 实时授权补充：ACCOUNT_USAGE 有延迟时以此为准
SHOW GRANTS TO ROLE ACCOUNTADMIN;
SHOW GRANTS TO ROLE SYSADMIN;
SHOW GRANTS TO ROLE USERADMIN;
SHOW GRANTS TO ROLE SECURITYADMIN;
SHOW GRANTS TO USER hansyou;
SHOW GRANTS ON ACCOUNT;
