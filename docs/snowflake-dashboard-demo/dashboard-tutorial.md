# Snowsight Dashboard 展示教程（基于 XBRL_METRICS_SAMPLE 31 行数据）

本教程面向新手，手把手教你如何用 Snowflake 中的 Snowsight（Dashboard）基于 `XBRL_METRICS_SAMPLE` 表（31 行 XBRL 财务指标数据）创建一套可查看的数据仪表盘。

---

## 1. 前置条件

- 已连接 Snowflake 账户（账号 `nqmuyih-zd49383`，用户 `hansyou`）。
- 已拥有 `TEST_DATA_DB.DASHBOARD_DEMO` 架构下的表 `XBRL_METRICS_SAMPLE`（31 行数据）。
- 浏览器中打开 Snowflake 界面，并进入 Snowsight（Dashboards）。

表结构（列）：

| 列名 | 说明 |
|------|------|
| ELEMENT_ID | XBRL 元素标识符（如 `"jpcrp_cor:NetSalesSummaryOfBusinessResults"`） |
| ITEM_NAME | 指标名称（如 `"売上高、経営指標等"`） |
| CONTEXT_ID | 上下文标识 |
| RELATIVE_YEAR | 相对年份标识 |
| CONSOLIDATED_INDIVIDUAL | 合并/个别维度 |
| PERIOD_POINT | 期间点 |
| UNIT_ID | 单位标识 |
| UNIT | 单位 |
| METRIC_VALUE | 指标数值（字符串，可能带引号） |

---

## 2. 打开 Snowsight / Snowflake 界面

1. 在浏览器中打开 Snowflake 登录页：`https://app.snowflake.com/nqmuyih/zd49383`
2. 登录成功后，点击左下角的 **Snowsight**（或顶部导航中的 **Dashboards**）。
3. 在 Snowsight 中，找到 **SQL**（或 **Worksheet**）入口，用于运行查询。

---

## 3. 查看原始数据（31 行）

在 Snowsight 的 SQL 编辑器中，执行以下查询，查看全部 31 行原始数据：

```sql
SELECT * FROM TEST_DATA_DB.DASHBOARD_DEMO.XBRL_METRICS_SAMPLE;
```

或者，先切换数据库/架构：

```sql
USE DATABASE TEST_DATA_DB;
USE SCHEMA DASHBOARD_DEMO;
SELECT * FROM XBRL_METRICS_SAMPLE;
```

执行后，你会看到 31 行数据，每行是一个 XBRL 财务指标记录。

---

## 4. 运行聚合查询（按指标汇总）

为了做图表，我们先汇总数据。执行以下 SQL，得到每个 `ITEM_NAME` 的记录数和总指标值：

```sql
SELECT ITEM_NAME,
       COUNT(*) AS record_count,
       SUM(TRY_CAST(REPLACE(METRIC_VALUE, '"', '') AS FLOAT)) AS total_metric_value
FROM XBRL_METRICS_SAMPLE
WHERE TRY_CAST(REPLACE(METRIC_VALUE, '"', '') AS FLOAT) IS NOT NULL
GROUP BY ITEM_NAME
ORDER BY total_metric_value DESC;
```

查询结果（示例）：

| ITEM_NAME | record_count | total_metric_value |
|---|---|---|
| "総資産額、経営指標等" | 5 | 16915738000000.0 |
| "売上高、経営指標等" | 5 | 3522104000000.0 |
| "純資産額、経営指標等" | 5 | 2368125000000.0 |
| "経常利益又は経常損失（△）、経営指標等" | 5 | 288062000000.0 |
| "包括利益、経営指標等" | 5 | 274009000000.0 |
| "親会社株主に帰属する当期純利益又は親会社株主に帰属する当期純損失（△）、経営指標等" | 5 | 186886000000.0 |
| "提出回数、DEI" | 1 | 1.0 |

> 注意：实际数值可能因数据类型处理略有差异，但结构一致。

---

## 5. 在 Snowsight 中创建 Dashboard

### 5.1 打开 Dashboard 编辑器

1. 在 Snowsight 左侧导航中点击 **Dashboards**。
2. 点击右上角的 **Create Dashboard**（创建仪表盘）。
3. 给仪表盘起一个名字，例如 `XBRL Metrics Demo`。

### 5.2 添加数据

1. 在 Dashboard 编辑界面，找到 **Add data**（添加数据）按钮。
2. 选择数据源：
   - 可以选择 **Table**，选择 `TEST_DATA_DB.DASHBOARD_DEMO.XBRL_METRICS_SAMPLE`。
   - 也可以选择 **Query**，选择上面步骤 4 的聚合查询结果。
3. 将选择的数据添加到仪表盘的画布中。

### 5.3 创建图表

根据聚合查询结果，推荐添加以下图表：

#### 图表 1：柱状图（按 ITEM_NAME 的总指标值）

- 将 `total_metric_value` 拖入 **Value** 区域。
- 将 `ITEM_NAME` 拖入 **Dimension**（维度）区域。
- 选择 **Bar**（柱状图）或 **Column**（柱状图）。

#### 图表 2：条形图（记录数）

- 将 `record_count` 拖入 **Value** 区域。
- 将 `ITEM_NAME` 拖入 **Dimension** 区域。
- 选择 **Bar**（条形图）。

#### 图表 3：数据表（查看全部 31 行）

- 将 `XBRL_METRICS_SAMPLE` 表的完整数据添加到仪表盘，以表格形式展示。

### 5.4 调整样式

- 可以给图表添加标题，例如“各指标的总指标值（总和）”。
- 可以调整颜色、坐标轴等，但新手只需保证数据正确即可。

---

## 6. 保存 Dashboard

1. 点击 **Save**（保存）按钮，输入仪表盘名称（如 `XBRL Metrics Demo`）并确认。
2. 保存后，你会在 Dashboard 列表中看到该仪表盘。

---

## 7. 截图留痕（可选）

按照项目规则，建议对创建 Dashboard 的页面截图，并保存到模块的 `screenshots/` 目录，例如：
`docs/snowflake-dashboard-demo/screenshots/dashboard-tutorial-01-create.png` 等。

---

## 8. 小结

- 数据：31 行原始 XBRL 指标数据。
- 核心操作：用 SQL 查看原始数据和按指标汇总；在 Snowsight 中把查询结果拖拽成图表。
- 产出：一个可交互的 Dashboard，包含柱状图、条形图和数据表。
