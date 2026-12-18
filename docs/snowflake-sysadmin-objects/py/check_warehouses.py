import snowflake.connector

conn = snowflake.connector.connect(
    account='nqmuyih-zd49383',
    user='hansyou',
    password='SuperCoffee!2026',
    warehouse='TEST_DATA_LAB_WH',
    database='TEST_DATA_DB',
    schema='LAB'
)
cur = conn.cursor()
cur.execute('SHOW WAREHOUSES')
for row in cur:
    # 只打印英文关键字段：name, state, type, size, auto_suspend, auto_resume, initially_suspended, resource_monitor, owner
    print(f"name={row[0]}, state={row[1]}, type={row[2]}, size={row[3]}, auto_suspend={row[11]}, auto_resume={row[13]}, owner={row[23]}")
cur.close()
conn.close()
print("Done")