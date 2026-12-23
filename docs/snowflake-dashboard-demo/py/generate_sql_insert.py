# -*- coding: utf-8 -*-
import snowflake.connector
import sys

sys.stdout.reconfigure(encoding='utf-8')

def generate_insert_script():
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
    cur.execute('SELECT ELEMENT_ID, ITEM_NAME, CONTEXT_ID, RELATIVE_YEAR, CONSOLIDATED_INDIVIDUAL, PERIOD_POINT, UNIT_ID, UNIT, METRIC_VALUE FROM XBRL_METRICS_SAMPLE;')
    rows = cur.fetchall()
    
    sql_script = []
    sql_script.append('-- ==============================================================================')
    sql_script.append('-- 模块：XBRL_METRICS_SAMPLE 完整建表与 INSERT 语句脚本')
    sql_script.append('-- 说明：包含完整的 CREATE TABLE 及 31 行 INSERT INTO 语句，适用于任何 SQL 环境')
    sql_script.append('-- ==============================================================================')
    sql_script.append('')
    sql_script.append('USE ROLE SYSADMIN;')
    sql_script.append('USE DATABASE TEST_DATA_DB;')
    sql_script.append('USE SCHEMA DASHBOARD_DEMO;')
    sql_script.append('USE WAREHOUSE TEST_DATA_LAB_WH_WRITE;')
    sql_script.append('')
    sql_script.append('CREATE OR REPLACE TABLE XBRL_METRICS_SAMPLE (')
    sql_script.append('    ELEMENT_ID STRING,')
    sql_script.append('    ITEM_NAME STRING,')
    sql_script.append('    CONTEXT_ID STRING,')
    sql_script.append('    RELATIVE_YEAR STRING,')
    sql_script.append('    CONSOLIDATED_INDIVIDUAL STRING,')
    sql_script.append('    PERIOD_POINT STRING,')
    sql_script.append('    UNIT_ID STRING,')
    sql_script.append('    UNIT STRING,')
    sql_script.append('    METRIC_VALUE STRING')
    sql_script.append(');\n')
    
    sql_script.append('INSERT INTO XBRL_METRICS_SAMPLE (ELEMENT_ID, ITEM_NAME, CONTEXT_ID, RELATIVE_YEAR, CONSOLIDATED_INDIVIDUAL, PERIOD_POINT, UNIT_ID, UNIT, METRIC_VALUE) VALUES')
    
    val_strs = []
    for r in rows:
        escaped_vals = []
        for x in r:
            if x is None:
                escaped_vals.append('NULL')
            else:
                escaped_vals.append("'" + str(x).replace("'", "''") + "'")
        val_strs.append('  (' + ', '.join(escaped_vals) + ')')
        
    sql_script.append(',\n'.join(val_strs) + ';')
    
    output_path = 'docs/snowflake-dashboard-demo/sql/02-metrics-sample-insert.sql'
    import os
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(sql_script))
        
    print(f'Successfully generated {output_path} with {len(rows)} rows.')
    cur.close()
    conn.close()

if __name__ == '__main__':
    generate_insert_script()
