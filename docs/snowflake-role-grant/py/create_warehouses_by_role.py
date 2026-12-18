import snowflake.connector
from datetime import datetime

log_file = r'C:\Users\FX\Projects\test_data_lab\docs\snowflake-role-grant\py\warehouse_by_role_result.log'

results = []
results.append(f"Execution time: {datetime.now()}")
results.append("=" * 80)
results.append("NOTE: All new warehouses are ADAPTIVE type in ap-southeast-2 region.")
results.append("Adaptive warehouses do not support INITIALLY_SUSPENDED or manual SUSPEND.")
results.append("Snowflake auto-manages suspend/resume based on workload.")
results.append("=" * 80)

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

def exec_sql(stmt, desc):
    results.append(f"\nExecute: {desc}")
    results.append(f"  SQL: {stmt[:100].replace(chr(10), ' ')}...")
    try:
        cur.execute(stmt)
        try:
            rows = cur.fetchall()
            if rows:
                results.append(f"  Rows: {len(rows)}")
                for row in rows[:5]:
                    results.append(f"  {row}")
                if len(rows) > 5:
                    results.append(f"  ... total {len(rows)} rows")
            else:
                results.append("  Success (no rows returned)")
        except Exception:
            results.append("  Success (non-query or no result set)")
    except Exception as e:
        results.append(f"  Error: {e}")

# Step 1: Fix existing TEST_DATA_LAB_WH (Adaptive - cannot suspend, note in docs)
exec_sql("ALTER WAREHOUSE TEST_DATA_LAB_WH SET COMMENT = 'Existing warehouse (ADAPTIVE, auto-managed by Snowflake)'", "Fix existing WH: update comment")

# Step 2: Create resource monitor (correct syntax with TRIGGERS)
exec_sql("""
CREATE RESOURCE MONITOR IF NOT EXISTS TEST_DATA_LAB_MONITOR
  WITH CREDIT_QUOTA = 100
       FREQUENCY = MONTHLY
       START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 80 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND
           ON 110 PERCENT DO SUSPEND_IMMEDIATE
""", "Create resource monitor TEST_DATA_LAB_MONITOR (100 credits/month, triggers at 80/100/110%)")

# Step 3: Create WH_ADMIN (with resource monitor)
exec_sql("""
CREATE WAREHOUSE IF NOT EXISTS TEST_DATA_LAB_WH_ADMIN
  WITH WAREHOUSE_SIZE = 'MEDIUM'
       AUTO_SUSPEND = 300
       AUTO_RESUME = TRUE
       RESOURCE_MONITOR = TEST_DATA_LAB_MONITOR
       COMMENT = 'Admin scenario warehouse'
""", "Create WH_ADMIN (MEDIUM, 300s auto-suspend, resource monitor)")

# Step 4: Grant different warehouses to different roles (USAGE)
exec_sql("GRANT USAGE ON WAREHOUSE TEST_DATA_LAB_WH_READ TO ROLE TEST_DATA_LAB_READER", "READER -> WH_READ USAGE")
exec_sql("GRANT USAGE ON WAREHOUSE TEST_DATA_LAB_WH_WRITE TO ROLE TEST_DATA_LAB_WRITER", "WRITER -> WH_WRITE USAGE")
exec_sql("GRANT USAGE ON WAREHOUSE TEST_DATA_LAB_WH_ADMIN TO ROLE TEST_DATA_LAB_ADMIN", "ADMIN -> WH_ADMIN USAGE")
exec_sql("GRANT USAGE ON WAREHOUSE TEST_DATA_LAB_WH_APP TO ROLE TEST_DATA_LAB_APP_ROLE", "APP_ROLE -> WH_APP USAGE")

# ADMIN additionally gets MONITOR privilege on its warehouse
exec_sql("GRANT MONITOR ON WAREHOUSE TEST_DATA_LAB_WH_ADMIN TO ROLE TEST_DATA_LAB_ADMIN", "ADMIN -> WH_ADMIN MONITOR")

# Step 5: Verify all warehouses and permissions
exec_sql("SHOW WAREHOUSES LIKE 'TEST_DATA_LAB_WH%'", "Verify all TEST_DATA_LAB_WH series warehouses")
exec_sql("SHOW GRANTS ON WAREHOUSE TEST_DATA_LAB_WH_READ", "Verify WH_READ grants")
exec_sql("SHOW GRANTS ON WAREHOUSE TEST_DATA_LAB_WH_WRITE", "Verify WH_WRITE grants")
exec_sql("SHOW GRANTS ON WAREHOUSE TEST_DATA_LAB_WH_ADMIN", "Verify WH_ADMIN grants")
exec_sql("SHOW GRANTS ON WAREHOUSE TEST_DATA_LAB_WH_APP", "Verify WH_APP grants")
exec_sql("SHOW RESOURCE MONITORS", "Verify resource monitors")

cur.close()
conn.close()

results.append("\n" + "=" * 80)
results.append("Execution complete.")

with open(log_file, 'w', encoding='utf-8') as f:
    f.write('\n'.join(results))

print("Warehouse execution complete. See warehouse_by_role_result.log")