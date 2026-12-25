# Snowflake 企业级用户参数设计与创建执行脚本
# -*- coding: utf-8 -*-
import os
import sys
import snowflake.connector

# Force stdout/stderr encoding to UTF-8 to prevent Windows cp950 codec errors
if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr.encoding.lower() != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8')

# 配置连接信息（基于现有 Snowflake 体验账号）
# 账号：nqmuyih-zd49383, 用户：hansyou, 角色：ACCOUNTADMIN (或 SYSADMIN/USERADMIN)
# 注：在此处使用 ACCOUNTADMIN 执行以确保拥有跨 USERADMIN/SECURITYADMIN 的超级权限完成创建与授权
SNOWFLAKE_USER = os.getenv("SNOWFLAKE_USER", "hansyou")
SNOWFLAKE_PASSWORD = os.getenv("SNOWFLAKE_PASSWORD", "SuperCoffee!2026")
SNOWFLAKE_ACCOUNT = os.getenv("SNOWFLAKE_ACCOUNT", "nqmuyih-zd49383")
SNOWFLAKE_WAREHOUSE = os.getenv("SNOWFLAKE_WAREHOUSE", "TEST_DATA_LAB_WH_ADMIN")
SNOWFLAKE_DATABASE = os.getenv("SNOWFLAKE_DATABASE", "TEST_DATA_DB")
SNOWFLAKE_SCHEMA = os.getenv("SNOWFLAKE_SCHEMA", "LAB")

def run_user_creation():
    print(">>> 开始连接 Snowflake 并执行用户创建与授权脚本...")
    
    # 建立连接
    # 注意：如果连接参数需要密码，请通过环境变量设置或在此填写
    conn = snowflake.connector.connect(
        user=SNOWFLAKE_USER,
        password=SNOWFLAKE_PASSWORD,
        account=SNOWFLAKE_ACCOUNT,
        warehouse=SNOWFLAKE_WAREHOUSE,
        database=SNOWFLAKE_DATABASE,
        schema=SNOWFLAKE_SCHEMA,
        role="ACCOUNTADMIN"
    )
    
    cursor = conn.cursor()
    
    statements = [
        # 1. USERADMIN: 创建人类用户
        """
        USE ROLE USERADMIN;
        """,
        """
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
        """,
        # 2. USERADMIN: 创建服务用户
        """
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
        """,
        # 验证用户
        """
        SHOW USERS LIKE '%ANALYST_HUMAN_01%';
        """,
        """
        SHOW USERS LIKE '%ETL_APP_SERVICE_01%';
        """,
        # 3. SECURITYADMIN: 授予角色
        """
        USE ROLE SECURITYADMIN;
        """,
        """
        GRANT ROLE TEST_DATA_LAB_READER TO USER ANALYST_HUMAN_01;
        """,
        """
        GRANT ROLE TEST_DATA_LAB_APP_ROLE TO USER ETL_APP_SERVICE_01;
        """,
        # 验证授权
        """
        SHOW GRANTS TO USER ANALYST_HUMAN_01;
        """,
        """
        SHOW GRANTS TO USER ETL_APP_SERVICE_01;
        """
    ]
    
    log_output = []
    try:
        for stmt in statements:
            sql = stmt.strip()
            if not sql:
                continue
            print(f"执行 SQL:\n{sql}\n")
            cursor.execute(sql)
            try:
                rows = cursor.fetchall()
                log_output.append(f"SQL: {sql}\nResult: {rows}\n")
                print(f"结果: {rows}\n" + "-"*40)
            except Exception as fe:
                log_output.append(f"SQL: {sql}\nNo result set or executed successfully. ({fe})\n")
                print(f"执行成功（无结果集或提示: {fe}）\n" + "-"*40)
        
        # 同时通过 RESULT_SCAN 审计实时查看
        cursor.execute("SELECT * FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()))")
        audit_rows = cursor.fetchall()
        print("审计快照查询成功。")
        
    except Exception as e:
        print(f"执行过程中发生错误: {e}")
        raise e
    finally:
        cursor.close()
        conn.close()
        
    # 写入留痕日志
    log_file_path = os.path.join(os.path.dirname(__file__), "create_users_result.log")
    with open(log_file_path, "w", encoding="utf-8") as f:
        f.write("=== Snowflake 用户创建与授权执行日志 ===\n\n")
        f.writelines(log_output)
    print(f"执行日志已写入: {log_file_path}")

if __name__ == "__main__":
    run_user_creation()
