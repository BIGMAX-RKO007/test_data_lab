# Streamlit XBRL 可视化方案（基于 XBRL_METRICS_SAMPLE 31 行数据）

本文档描述一个基于同一批 XBRL 财务指标数据的 Streamlit 可视化应用，与之前在 Snowsight 中创建的 Dashboard 形成对比。

---

## 1. 差异点（Streamlit vs Snowsight Dashboard）

| 方面 | Snowsight Dashboard | Streamlit 应用（本方案） |
|------|--------------------|------------------------|
| 运行方式 | 云端 Snowsight 界面 | 本地 Python 应用（`streamlit run streamlit_xbrl_demo.py`） |
| 数据源 | Snowflake 表 `XBRL_METRICS_SAMPLE` | 本地 CSV 文件（`data/XBRL_TO_CSV/jpcrp030000-asr-001_E05438-000_2026-03-31_01_2026-06-19.csv`） |
| 交互能力 | 拖拽配置图表 | 原生组件：指标卡（`st.metric`）、柱状图（`st.bar_chart`）、数据表格（`st.dataframe`） |
| 数据量 | 31 行（样本） | 31 行（样本） |
| 环境依赖 | 浏览器 + Snowflake 会话 | Python + Streamlit 本地运行 |

---

## 2. 文件

- `streamlit_xbrl_demo.py`：Streamlit 应用入口。
  - `load_sample_data()`：读取 CSV（UTF-16, Tab 分隔），跳过表头，取前 31 行。
  - `build_aggregates()`：按 `項目名` 汇总记录数和总指标值（`値` 转为 float）。
  - `main()`：渲染指标卡、柱状图和数据表格。

---

## 3. 运行

```bash
streamlit run streamlit_xbrl_demo.py
```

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
