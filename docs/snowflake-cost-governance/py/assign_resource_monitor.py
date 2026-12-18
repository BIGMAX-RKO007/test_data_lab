import snowflake.connector
import sys
import io

# Fix stdout encoding for Windows cp950
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Connect to Snowflake using ACCOUNTADMIN role for account-level resource monitor
conn = snowflake.connector.connect(
    account='nqmuyih-zd49383',
    user='hansyou',
    password='SuperCoffee!2026',
    role='ACCOUNTADMIN',
    warehouse='TEST_DATA_LAB_WH'
)

cur = conn.cursor()

try:
    print("=== 1. Check or create resource monitor (ACCOUNTADMIN) ===")
    cur.execute("""
        CREATE RESOURCE MONITOR IF NOT EXISTS TEST_DATA_LAB_MONITOR
          WITH CREDIT_QUOTA = 100
               FREQUENCY = MONTHLY
               START_TIMESTAMP = IMMEDIATELY
          TRIGGERS ON 80 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND
           ON 110 PERCENT DO SUSPEND_IMMEDIATE
    """)
    print("Resource monitor checked/created successfully.")

    print("\n=== 2. Assign resource monitor to all experimental warehouses ===")
    warehouses = [
        "TEST_DATA_LAB_WH",
        "TEST_DATA_LAB_WH_READ",
        "TEST_DATA_LAB_WH_WRITE",
        "TEST_DATA_LAB_WH_ADMIN",
        "TEST_DATA_LAB_WH_APP"
    ]

    for wh in warehouses:
        sql = f"ALTER WAREHOUSE {wh} SET RESOURCE_MONITOR = TEST_DATA_LAB_MONITOR"
        print(f"Executing: {sql}")
        cur.execute(sql)
        print(f"Warehouse {wh} assigned resource monitor successfully.")

    print("\n=== 3. Verify warehouse resource monitor assignment ===")
    cur.execute("SHOW WAREHOUSES LIKE 'TEST_DATA_LAB_WH%'")
    columns = [col[0] for col in cur.description]
    for row in cur:
        row_dict = dict(zip(columns, row))
        print(f"Warehouse: {row_dict.get('name')}, State: {row_dict.get('state')}, Resource Monitor: {row_dict.get('resource_monitor')}")

    print("\nCost governance and resource monitor assignment completed successfully!")

except Exception as e:
    print(f"Error executing: {e}", file=sys.stderr)
    raise
finally:
    cur.close()
    conn.close()
