# Snowflake 仪表盘与数据导入 Demo 模块文档

## 1. 实验目标
- 独立划分模块：`docs/snowflake-dashboard-demo/`。
- 实现本地 `data/` 目录中的数据通过 Internal Stage 上传并使用 `COPY INTO` 加载建表。
- 在 Snowsight 中创建专属 Dashboard 并完成图表配置与留痕。

---

## 2. 模块目录结构
- `docs/snowflake-dashboard-demo/README.md`：本文档
- `docs/snowflake-dashboard-demo/sql/01-dashboard-demo.sql`：建表、Stage、COPY INTO 及聚合查询脚本
- `docs/snowflake-dashboard-demo/py/`：自动化执行与验证脚本
- `docs/snowflake-dashboard-demo/screenshots/`：UI 操作留痕截图

---

## 3. 执行步骤
1. **创建 Schema 与 Stage**：`TEST_DATA_DB.DASHBOARD_DEMO` 及 `DEMO_CSV_STAGE`。
2. **数据上传与导入**：将本地 CSV 文件通过 `PUT` 命令或 Snowsight UI 上传至 Stage，执行 `COPY INTO` 导入目标表。
3. **Dashboard 创建**：在 Snowsight 中基于聚合查询构建指标卡、柱状图与趋势折线图。
