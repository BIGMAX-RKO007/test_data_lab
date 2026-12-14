-- ==============================================================================
-- Test Data Lab：Snowflake RBAC 关系梳理（只读审计，不改动任何权限）
-- 执行方式：Snowsight 工作表 Run All；执行记录保留在 Snowflake 工作表中
-- 字段约定：ACCOUNT_USAGE 有延迟；SHOW 命令为实时状态
-- 已按当前账号 GRANTS_TO_ROLES / GRANTS_TO_USERS 的实际字段校验
-- ==============================================================================

-- 0. 当前会话上下文
SELECT CURRENT_ACCOUNT()   AS account_name,
       CURRENT_REGION()    AS region,
       CURRENT_ORGANIZATION_NAME() AS organization,
       CURRENT_USER()      AS login_user,
       CURRENT_ROLE()      AS active_role,
       CURRENT_WAREHOUSE() AS active_warehouse;

-- 1. 实时对象概览
SHOW ROLES;
SHOW USERS;
SHOW WAREHOUSES;
SHOW DATABASES;

-- 2. 视图结构确认（用于字段校验，避免版本差异）
DESC VIEW SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_ROLES;
DESC VIEW SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_USERS;

-- 3. 角色 -> 对象 的授权明细（当前有效；NAME 为对象名）
SELECT GRANTEE_NAME AS grantee_role,
       GRANTED_TO,
       GRANTED_ON,
       NAME AS object_name,
       TABLE_CATALOG,
       TABLE_SCHEMA,
       PRIVILEGE,
       GRANT_OPTION,
       GRANTED_BY,
       CREATED_ON
FROM SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_ROLES
WHERE DELETED_ON IS NULL
ORDER BY grantee_role, GRANTED_ON, object_name;

-- 4. 角色 -> 角色 的层级关系（GRANTED_ON = 'ROLE'）
SELECT GRANTEE_NAME AS parent_role,
       NAME AS child_role,
       PRIVILEGE,
       GRANTED_BY,
       CREATED_ON
FROM SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_ROLES
WHERE DELETED_ON IS NULL
  AND GRANTED_ON = 'ROLE'
ORDER BY parent_role, child_role;

-- 5. 用户 -> 角色 的授予明细（当前有效；列名为 ROLE）
SELECT GRANTEE_NAME AS user_name,
       ROLE,
       GRANTED_TO,
       GRANTED_BY,
       CREATED_ON,
       EXPIRES_ON
FROM SNOWFLAKE.ACCOUNT_USAGE.GRANTS_TO_USERS
WHERE DELETED_ON IS NULL
ORDER BY user_name, ROLE;

-- 6. 实时授权补充（ACCOUNT_USAGE 有延迟时作为兜底）
SHOW GRANTS TO ROLE ACCOUNTADMIN;
SHOW GRANTS TO ROLE SYSADMIN;
SHOW GRANTS TO ROLE USERADMIN;
SHOW GRANTS TO ROLE SECURITYADMIN;
SHOW GRANTS TO USER hansyou;
SHOW GRANTS ON ACCOUNT;
