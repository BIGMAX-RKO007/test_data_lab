# -*- coding: utf-8 -*-
import os
import sys
import snowflake.connector

if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr.encoding.lower() != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8')

def run_real_data_import():
    print(">>> 开始连接 Snowflake 并导入真实测试数据 (XBRL CSV)...")
    conn = snowflake.connector.connect(
        account='nqmuyih-zd49383',
        user='hansyou',
        password='SuperCoffee!2026',
        role='SYSADMIN',
        warehouse='TEST_DATA_LAB_WH_WRITE',
        database='TEST_DATA_DB',
        schema='DASHBOARD_DEMO'
    )
    cur = conn.cursor()
    try:
        # 1. 创建文件格式
        cur.execute("""
            CREATE OR REPLACE FILE FORMAT FF_CSV_UTF16 
            TYPE = CSV 
            FIELD_DELIMITER = '\\t' 
            SKIP_HEADER = 1 
            ENCODING = 'UTF-16';
        """)
        
        # 2. 创建原始表
        cur.execute("""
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
        """)
        
        # 3. PUT 文件到内部 stage
        csv_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "XBRL_TO_CSV", "jpcrp030000-asr-001_E05438-000_2026-03-31_01_2026-06-19.csv"))
        csv_path_sql = csv_path.replace('\\', '/')
        print(f"上传文件: {csv_path}")
        cur.execute(f"PUT file://{csv_path_sql} @DEMO_CSV_STAGE AUTO_COMPRESS=TRUE OVERWRITE=TRUE;")
        
        # 4. COPY INTO 导入
        cur.execute("""
            COPY INTO XBRL_METRICS_TABLE
            FROM @DEMO_CSV_STAGE/jpcrp030000-asr-001_E05438-000_2026-03-31_01_2026-06-19.csv.gz
            FILE_FORMAT = (FORMAT_NAME = FF_CSV_UTF16)
            ON_ERROR = 'CONTINUE';
        """)
        
        # 5. 清洗并生成可直接用于 Dashboard 的清洗表
        cur.execute("""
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
        """)
        
        cur.execute("SELECT COUNT(*), COUNT(METRIC_VALUE), AVG(METRIC_VALUE) FROM XBRL_CLEANED_TABLE;")
        res = cur.fetchall()
        print(f"XBRL 真实数据导入并清洗完成！总行数及统计: {res}")
        
    except Exception as e:
        print(f"Error: {e}")
        raise
    finally:
        cur.close()
        conn.close()

if __name__ == "__main__":
    run_real_data_import()
