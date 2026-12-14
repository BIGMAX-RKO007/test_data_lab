-- ==============================================================================
-- 02 · RBAC 实时关系梳理（SHOW GRANTS + RESULT_SCAN）
-- 日期：2026-12-13
-- 执行位置：Snowflake 工作表 20261213_rbac_hierarchy_live.sql（Run All）
-- 用途：ACCOUNT_USAGE 视图对新账号延迟（查询为 0 行）时，从实时 SHOW 结果筛出角色层级
-- 所有语句保留在工作表中，未删除
-- ==============================================================================

-- 0. 复用已执行的 ACCOUNTADMIN 授权结果（query id 来自前次 Run selected）
--    只筛出角色 -> 角色关系，避免重跑 46 秒的慢查询
SELECT "granted_on"  AS 对象类型,
       "name"        AS 对象名,
       "granted_to"  AS 授予目标类型,
       "grantee_name" AS 被授权者,
       "privilege"   AS 权限,
       "granted_by"  AS 授权者
FROM TABLE(RESULT_SCAN('01c90963-0305-9428-0000-000610725221'))
WHERE "granted_on" = 'ROLE'
ORDER BY 对象名;

-- 1. SYSADMIN 的角色层级（SHOW 后紧跟 RESULT_SCAN，必须一起执行）
SHOW GRANTS TO ROLE SYSADMIN;
SELECT "granted_on"  AS 对象类型,
       "name"        AS 对象名,
       "granted_to"  AS 授予目标类型,
       "grantee_name" AS 被授权者,
       "privilege"   AS 权限,
       "granted_by"  AS 授权者
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
WHERE "granted_on" = 'ROLE'
ORDER BY 对象名;

-- 2. SECURITYADMIN 的角色层级
SHOW GRANTS TO ROLE SECURITYADMIN;
SELECT "granted_on"  AS 对象类型,
       "name"        AS 对象名,
       "granted_to"  AS 授予目标类型,
       "grantee_name" AS 被授权者,
       "privilege"   AS 权限,
       "granted_by"  AS 授权者
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
WHERE "granted_on" = 'ROLE'
ORDER BY 对象名;

-- 3. USERADMIN 的角色层级
SHOW GRANTS TO ROLE USERADMIN;
SELECT "granted_on"  AS 对象类型,
       "name"        AS 对象名,
       "granted_to"  AS 授予目标类型,
       "grantee_name" AS 被授权者,
       "privilege"   AS 权限,
       "granted_by"  AS 授权者
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
WHERE "granted_on" = 'ROLE'
ORDER BY 对象名;

-- 4. 用户 HANSYOU 被直接授予的角色与对象权限
SHOW GRANTS TO USER hansyou;
SELECT * FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()));

-- 5. 定位本次执行的 query id，供后续 RESULT_SCAN 审计复用
SELECT query_id                   AS 查询ID,
       LEFT(query_text, 80)       AS 查询文本,
       rows_produced              AS 结果行数,
       start_time                 AS 开始时间
FROM TABLE(SNOWFLAKE.INFORMATION_SCHEMA.QUERY_HISTORY())
WHERE query_text LIKE 'SHOW GRANTS%'
   OR query_text LIKE '%RESULT_SCAN%'
ORDER BY start_time DESC
LIMIT 30;

-- 6. 汇总角色层级：用已执行语句的 query id，避免重跑慢查询
--    实测结果共 4 条边（见 README.md 关系图）
SELECT 'ACCOUNTADMIN'  AS 来源, "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN('01c90966-0305-956a-0000-0006107262b1'))
UNION ALL
SELECT 'SYSADMIN',      "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN('01c90966-0305-9428-0000-000610725261'))
UNION ALL
SELECT 'SECURITYADMIN', "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN('01c90966-0305-9428-0000-000610725269'))
UNION ALL
SELECT 'USERADMIN',     "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN('01c90966-0305-9428-0000-000610725271'));
