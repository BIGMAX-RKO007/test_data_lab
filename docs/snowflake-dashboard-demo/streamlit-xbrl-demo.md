# Streamlit XBRL 可视化方案（基于 XBRL_METRICS_SAMPLE 31 行数据）

本文档描述一个基于同一批 XBRL 财务指标数据的 Streamlit 可视化应用，与之前在 Snowsight 中创建的 Dashboard 形成对比。

---

## 1. 差异点（Streamlit vs Snowsight Dashboard）

| 方面 | Snowsight Dashboard | Streamlit 应用（本方案） |
|------|--------------------|------------------------|
| 运行方式 | 云端 Snowsight 界面 | 本地 Python 应用（Streamlit 本地运行） |
| 数据源 | Snowflake 表 `XBRL_METRICS_SAMPLE` | 本地 CSV 文件（`data/XBRL_TO_CSV/jpcrp030000-asr-001_E05438-000_2026-03-31_01_2026-06-19.csv`） |
| 交互能力 | 拖拽配置图表 | 原生组件：指标卡（`st.metric`）、柱状图（`st.bar_chart`）、数据表格（`st.dataframe`） |
| 数据量 | 31 行（样本） | 31 行（样本） |
| 环境依赖 | 浏览器 + Snowflake 会话 | Python + Streamlit 本地运行 |

---

---

## 2. 代码示例（内联，不单独存文件）

核心逻辑如下（可直接复制到 `streamlit_xbrl_demo.py` 中运行）：

```python
import csv
import sys
from pathlib import Path
import streamlit as st

sys.stdout.reconfigure(encoding='utf-8')

DATA_PATH = Path(__file__).resolve().parent / "data" / "XBRL_TO_CSV" / "jpcrp030000-asr-001_E05438-000_2026-03-31_01_2026-06-19.csv"
SAMPLE_ROW_LIMIT = 31

def load_sample_data(limit: int = SAMPLE_ROW_LIMIT) -> list[dict]:
    rows = []
    with open(DATA_PATH, encoding="utf-16") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for i, row in enumerate(reader):
            if i >= limit:
                break
            rows.append(row)
    return rows

def build_aggregates(rows: list[dict]) -> list[dict]:
    counts: dict[str, int] = {}
    totals: dict[str, float] = {}
    for row in rows:
        item_name = row.get("項目名", "")
        raw_value = row.get("値", "")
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
        chart_data = [{"ITEM_NAME": a["ITEM_NAME"], "total_metric_value": a["total_metric_value"]} for a in aggregates]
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

- CSV 编码为 UTF-16，分隔符为 Tab。
- `METRIC_VALUE`（値）中含有引号时会被清理后转为 float；非数值行被忽略。
- 本方案不连接 Snowflake，因此不需要账号密码等配置。
