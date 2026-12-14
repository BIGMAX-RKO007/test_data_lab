-- ==============================================================================
-- Snowflake RBAC 实时关系梳理（SHOW GRANTS + RESULT_SCAN）
-- 用途：ACCOUNT_USAGE 有延迟时，从实时 SHOW 结果中筛出角色层级与用户角色
-- 所有语句保留在 Snowflake 工作表中执行，不删除
-- ==============================================================================

-- 0. 复用已执行的 ACCOUNTADMIN 授权结果，仅筛出角色->角色关系
--    query id 来自前一次 Run selected（避免重跑 46 秒）
SELECT "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN('01c90963-0305-9428-0000-000610725221'))
WHERE "granted_on" = 'ROLE'
ORDER BY "name";

-- 1. SYSADMIN 的角色层级
SHOW GRANTS TO ROLE SYSADMIN;
SELECT "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
WHERE "granted_on" = 'ROLE'
ORDER BY "name";

-- 2. SECURITYADMIN 的角色层级
SHOW GRANTS TO ROLE SECURITYADMIN;
SELECT "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
WHERE "granted_on" = 'ROLE'
ORDER BY "name";

-- 3. USERADMIN 的角色层级
SHOW GRANTS TO ROLE USERADMIN;
SELECT "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))
WHERE "granted_on" = 'ROLE'
ORDER BY "name";

-- 4. 用户 HANSYOU 被授予的角色
SHOW GRANTS TO USER hansyou;
SELECT * FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()));

-- 5. 定位本次执行的 query id（供 RESULT_SCAN 审计使用）
SELECT query_id, LEFT(query_text, 80) AS q, rows_produced, start_time
FROM TABLE(SNOWFLAKE.INFORMATION_SCHEMA.QUERY_HISTORY())
WHERE query_text LIKE 'SHOW GRANTS%' OR query_text LIKE '%RESULT_SCAN%'
ORDER BY start_time DESC LIMIT 30;

-- 6. 汇总角色层级（用已执行语句的 query id，避免重跑慢查询）
SELECT 'ACCOUNTADMIN' AS src, "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN('01c90966-0305-956a-0000-0006107262b1'))
UNION ALL
SELECT 'SYSADMIN', "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN('01c90966-0305-9428-0000-000610725261'))
UNION ALL
SELECT 'SECURITYADMIN', "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN('01c90966-0305-9428-0000-000610725269'))
UNION ALL
SELECT 'USERADMIN', "granted_on", "name", "granted_to", "grantee_name", "privilege", "granted_by"
FROM TABLE(RESULT_SCAN('01c90966-0305-9428-0000-000610725271'));
