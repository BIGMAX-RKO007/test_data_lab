# Streamlit XBRL 可视化方案（基于 XBRL_METRICS_SAMPLE 31 行数据）

本文档描述一个基于同一批 XBRL 财务指标数据的 Streamlit 可视化应用，与之前在 Snowsight 中创建的 Dashboard 形成对比。数据源与 Dashboard 一致：均为 Snowflake 表 `TEST_DATA_DB.DASHBOARD_DEMO.XBRL_METRICS_SAMPLE`。

---

## 1. 差异点（Streamlit vs Snowsight Dashboard）

| 方面 | Snowsight Dashboard | Streamlit 应用（本方案） |
|------|--------------------|------------------------|
| 运行方式 | 云端 Snowsight 界面 | 本地 Python 应用（Streamlit 本地运行） |
| 数据源 | Snowflake 表 `XBRL_METRICS_SAMPLE` | Snowflake 表 `XBRL_METRICS_SAMPLE`（相同） |
| 交互能力 | 拖拽配置图表 | 原生组件：指标卡（`st.metric`）、柱状图（`st.bar_chart`）、数据表格（`st.dataframe`） |
| 数据量 | 31 行（样本） | 31 行（样本） |
| 环境依赖 | 浏览器 + Snowflake 会话 | Python + Streamlit 本地运行 + Snowflake 连接参数（环境变量） |

---

## 2. 代码示例（内联，不单独存文件）

核心逻辑如下（可直接复制到任意 Python 文件中运行）：

```python
import os
import sys

import streamlit as st

sys.stdout.reconfigure(encoding='utf-8')

# 只取前 31 行数据（与 XBRL_METRICS_SAMPLE 一致）
SAMPLE_ROW_LIMIT = 31

def detect_sis_session():
    """SiS 环境下复用当前用户 Snowflake session；本地返回 None。"""
    try:
        from snowflake.snowpark.context import get_active_session
        return get_active_session()
    except Exception:
        return None

def load_sample_data(limit: int = SAMPLE_ROW_LIMIT) -> list[dict]:
    """从 Snowflake 表 XBRL_METRICS_SAMPLE 读取前 limit 行数据。"""
    sis_session = detect_sis_session()
    if sis_session is not None:
        # SiS 模式：直接使用 active session
        cur = sis_session.sql(f"SELECT * FROM TEST_DATA_DB.DASHBOARD_DEMO.XBRL_METRICS_SAMPLE LIMIT {limit}")
        rows = [dict(zip([d[0] for d in cur.description], row)) for row in cur.fetchallall()]
        return rows

    # 本地模式：通过 snowflake-connector 连接
    import snowflake.connector

    ACCOUNT = os.environ.get('SF_ACCOUNT', 'nqmuyih-zd49383')
    USER = os.environ.get('SF_USER', 'hansyou')
    PASSWORD = os.environ.get('SF_PASSWORD', '')
    WAREHOUSE = os.environ.get('SF_WAREHOUSE', 'TEST_DATA_LAB_WH_WRITE')
    DATABASE = os.environ.get('SF_DATABASE', 'TEST_DATA_DB')
    SCHEMA = os.environ.get('SF_SCHEMA', 'DASHBOARD_DEMO')

    conn = snowflake.connector.connect(
        account=ACCOUNT,
        user=USER,
        password=PASSWORD,
        warehouse=WAREHOUSE,
        database=DATABASE,
        schema=SCHEMA
    )
    cur = conn.cursor()
    cur.execute(f"SELECT * FROM {SCHEMA}.XBRL_METRICS_SAMPLE LIMIT {limit}")
    cols = [desc[0] for desc in cur.description]
    rows = [dict(zip(cols, row)) for row in cur.fetchallall()]
    cur.close()
    conn.close()
    return rows

def build_aggregates(rows: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    totals: dict[str, float] = {}
    for row in rows:
        item_name = row.get("ITEM_NAME", "")
        raw_value = row.get("METRIC_VALUE", "")
        try:
            value = float(raw_value.strip('"'))
        except (ValueError, TypeError):
            continue
        counts[item_name] = counts.get(item_name, 0) + 1
        totals[item_name] = totals.get(item_name, 0.0) + value
    return [
        {"ITEM_NAME": item_name, "record_count": counts[item_name], "total_metric_value": totals[item_name]}
        for item_name in counts
    ]

def main() -> None:
    st.set_page_config(page_title="XBRL Sample Streamlit Demo", layout="wide")
    st.title("XBRL 指标数据 Streamlit 可视化")
    st.caption("基于 XBRL_METRICS_SAMPLE 的 31 行样本数据（与 Snowsight Dashboard 相同数据源）")
    rows = load_sample_data()
    aggregates = build_aggregates(rows)
    col1, col2, col3 = st.columns(3)
    col1.metric("样本行数", len(rows))
    col2.metric("指标分组数", len(aggregates))
    total_count = sum(a["record_count"] for a in aggregates)
    col3.metric("可求和行数", total_count)
    if aggregates:
        chart_data = [
            {"ITEM_NAME": a["ITEM_NAME"], "total_metric_value": a["total_metric_value"]}
            for a in aggregates
        ]
        st.subheader("各指标的总指标值（总和）")
        st.bar_chart(chart_data, x="ITEM_NAME", y="total_metric_value")
    st.subheader("样本数据（31 行）")
    st.dataframe(rows, use_container_width=True)
```

运行方式（若保存为 Python 文件）：`streamlit run streamlit_xbrl_demo.py`

页面将显示：
- 样本行数（31）
- 指标分组数（7）
- 可求和行数（31）
- 柱状图：各指标的总指标值（总和）
- 数据表格：31 行原始数据

---

## 4. 注意

- 数据源为 Snowflake 表 `XBRL_METRICS_SAMPLE`（`TEST_DATA_DB.DASHBOARD_DEMO` 架构）。
- `METRIC_VALUE` 中含有引号时会被清理后转为 float；非数值行被忽略。
- 在 SiS（Streamlit in Snowflake）模式下，无需配置连接参数，直接复用当前 active session；本地模式需通过环境变量提供连接参数（`SF_ACCOUNT`、`SF_USER`、`SF_PASSWORD`、`SF_WAREHOUSE`、`SF_DATABASE`、`SF_SCHEMA`）。