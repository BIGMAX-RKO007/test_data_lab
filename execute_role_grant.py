import snowflake.connector
import os
from datetime import datetime

# 读取 SQL 文件
sql_file = r'C:\Users\FX\Projects\test_data_lab\docs\snowflake-role-grant\sql\01-role-grant-lab.sql'
log_file = r'C:\Users\FX\Projects\test_data_lab\execute_role_grant_result.log'

with open(sql_file, 'r', encoding='utf-8') as f:
    sql_content = f.read()

# 连接 Snowflake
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

# 按分号分割 SQL 语句
statements = [s.strip() for s in sql_content.split(';') if s.strip()]

# 过滤掉纯注释块（只包含 -- 注释和空白的语句）
def is_pure_comment(stmt):
    lines = [l.strip() for l in stmt.split('\n') if l.strip()]
    if not lines:
        return True
    return all(l.startswith('--') for l in lines)

results = []
results.append(f"执行时间：{datetime.now()}")
results.append(f"SQL 文件：{sql_file}")
results.append("=" * 80)

for i, stmt in enumerate(statements):
    if is_pure_comment(stmt):
        continue
    
    # 移除前导注释行，只保留可执行部分
    exec_lines = [l for l in stmt.split('\n') if not l.strip().startswith('--')]
    exec_stmt = '\n'.join(exec_lines).strip()
    if not exec_stmt:
        continue
    
    results.append(f"\n[{i+1}] 执行：{exec_stmt[:120]}...")
    
    try:
        cur.execute(exec_stmt)
        # 尝试获取结果（针对 SHOW 等查询）
        try:
            rows = cur.fetchall()
            if rows:
                results.append(f"  结果行数：{len(rows)}")
                for row in rows[:10]:
                    results.append(f"  {row}")
                if len(rows) > 10:
                    results.append(f"  ... 共 {len(rows)} 行，仅显示前 10 行")
            else:
                results.append("  执行成功（无返回行）")
        except Exception:
            results.append("  执行成功（非查询语句或无结果集）")
    except Exception as e:
        results.append(f"  错误：{e}")

cur.close()
conn.close()

results.append("\n" + "=" * 80)
results.append("执行完成。")

with open(log_file, 'w', encoding='utf-8') as f:
    f.write('\n'.join(results))

print("Execution complete. See execute_role_grant_result.log for details.")