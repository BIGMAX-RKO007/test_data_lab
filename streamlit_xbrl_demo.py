"""Streamlit 演示：基于 XBRL_METRICS_SAMPLE 31 行数据的可视化。

与 Snowsight Dashboard 的主要区别：
- Streamlit 是本地 Python 应用，可直接运行 `streamlit run streamlit_xbrl_demo.py`。
- 使用原生 Streamlit 组件（st.metric, st.bar_chart, st.dataframe）快速搭建。
- 数据来自本地 CSV（UTF-16, Tab 分隔），无需连接 Snowflake。
- 页面可交互：数据表可排序/筛选，图表可切换。
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

import streamlit as st

# 保证中文输出正常
if sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# 数据文件路径（项目 data/ 目录下的 XBRL CSV）
DATA_PATH = Path(__file__).resolve().parent / "data" / "XBRL_TO_CSV" / "jpcrp030000-asr-001_E05438-000_2026-03-31_01_2026-06-19.csv"

# 只取前 31 行数据（与 XBRL_METRICS_SAMPLE 一致）
SAMPLE_ROW_LIMIT = 31


def load_sample_data(limit: int = SAMPLE_ROW_LIMIT) -> list[dict]:
    """读取 CSV，跳过表头，返回前 limit 行数据。

    源：本地 CSV（UTF-16, Tab 分隔）。
    """
    rows = []
    with open(DATA_PATH, encoding="utf-16") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for i, row in enumerate(reader):
            if i >= limit:
                break
            rows.append(row)
    return rows


def build_aggregates(rows: list[dict]) -> list[dict]:
    """按 ITEM_NAME 汇总：记录数和总指标值。

    转换：METRIC_VALUE（値）尝试转为 float；非数值行忽略。
    """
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
        {
            "ITEM_NAME": item_name,
            "record_count": counts[item_name],
            "total_metric_value": totals[item_name],
        }
        for item_name in counts
    ]


def main() -> None:
    st.set_page_config(
        page_title="XBRL Sample Streamlit Demo",
        layout="wide",
    )

    st.title("XBRL 指标数据 Streamlit 可视化")
    st.caption("基于 XBRL_METRICS_SAMPLE 的 31 行样本数据（与 Snowsight Dashboard 相同数据源）")

    # source → transform
    rows = load_sample_data()
    aggregates = build_aggregates(rows)

    # view：顶部指标卡
    col1, col2, col3 = st.columns(3)
    col1.metric("样本行数", len(rows))
    col2.metric("指标分组数", len(aggregates))
    total_count = sum(a["record_count"] for a in aggregates)
    col3.metric("可求和行数", total_count)

    # view：柱状图（总指标值）
    if aggregates:
        chart_data = [
            {"ITEM_NAME": a["ITEM_NAME"], "total_metric_value": a["total_metric_value"]}
            for a in aggregates
        ]
        st.subheader("各指标的总指标值（总和）")
        st.bar_chart(chart_data, x="ITEM_NAME", y="total_metric_value")

    # view：数据表（31 行）
    st.subheader("样本数据（31 行）")
    st.dataframe(rows, use_container_width=True)


if __name__ == "__main__":
    main()
