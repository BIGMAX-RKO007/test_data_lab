import snowflake.connector

conn = snowflake.connector.connect(
    account='nqmuyih-zd49383',
    user='hansyou',
    password='SuperCoffee!2026',
    region='ap-southeast-2',
    warehouse='TEST_DATA_LAB_WH',
    database='TEST_DATA_DB',
    schema='LAB'
)
cur = conn.cursor()

# 修正 Stage：用 READ, WRITE 代替 USAGE
for role in ['TEST_DATA_LAB_WRITER', 'TEST_DATA_LAB_ADMIN']:
    stmt = f"GRANT READ, WRITE ON STAGE TEST_DATA_DB.LAB.LAB_STAGE TO ROLE {role}"
    try:
        cur.execute(stmt)
        print(f'OK: {stmt}')
    except Exception as e:
        print(f'ERR: {stmt} -> {e}')

# 查看 Stream 对象
try:
    cur.execute('SHOW STREAMS IN SCHEMA TEST_DATA_DB.LAB')
    for row in cur:
        print('STREAM:', row)
except Exception as e:
    print(f'SHOW STREAMS error: {e}')

# 尝试给 Stream 授权（看看支持什么权限）
for priv in ['USAGE', 'SELECT', 'OWNERSHIP']:
    stmt = f"GRANT {priv} ON STREAM TEST_DATA_DB.LAB.SAMPLE_EVENTS_STREAM TO ROLE TEST_DATA_LAB_ADMIN"
    try:
        cur.execute(stmt)
        print(f'OK: {stmt}')
    except Exception as e:
        print(f'ERR: {stmt} -> {e}')

cur.close()
conn.close()