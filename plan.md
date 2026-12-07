# Test Data Lab — 重构施工蓝图（`plan.md`）

> **状态**：**设计已敲定**：明确采用**现代化四层解耦架构**进行全代码重构。将“外部同步管理（Control Plane）”与“Stage 数据展示观测（Data Plane）”彻底解耦。
>
> **项目**：`C:\Users\FX\Projects\test_data_lab`（本地分支 `feature/sync-management-and-dashboard`）。

---

## 0. 核心架构与重构目标

本项目针对非结构化数据（CSV, Excel, PDF, HTML）的多格式同步、比对与解析展示，将系统从单文件/旧混合结构**彻底重构为职责清晰的现代化四层架构**：

1. **Repository（仓储与同步控制层：`repository/`）**
   * **职责**：处理所有外部系统（Box API）与云端存储（Snowflake Stage）的控制面交互。
   * **核心功能**：拉取 Box 远端元数据、获取 Stage 现状、执行 **Diff（差异比对：新增、修改、无变化）**、执行按需/手动同步覆盖到 Snowflake Stage。
2. **Source（取数层：`source/`）**
   * **职责**：纯粹的底层数据源适配。仅负责从 Snowflake Stage（或本地 `data/` 目录）安全读取原始文件字节流，不写任何外部 API。
3. **Transform（纯函数解析层：`transform/`）**
   * **职责**：100% 纯函数。无 Streamlit 依赖、无 I/O，将原始字节解析为稳定中间模型（Model），专为单元测试设计。
4. **App & View（应用控制与展示层：`app.py` & `view/` & `streamlit_app.py`）**
   * **职责**：UI 与交互编排。
   * **两大核心面板**：
     * **面板 A（运维/同步控制面）**：展示 Box vs Stage 差异，提供手动同步按钮。
     * **面板 B（数据观测台）**：读取 Stage 数据，流经 `source → transform → view`，展示 CSV、Excel、PDF、HTML 的多格式解析与一致性校验。

---

## 1. 目标目录结构

```text
test_data_lab/
├── streamlit_app.py              # 薄入口；main_file 不变；from app import main; main()
├── app.py                        # app wiring: 编排同步管理面板 + 数据观测台
├── settings.py                   # 常量与配置
├── plan.md                       # 架构计划（本文档）
├── README.md                     # 项目说明
│
├── test_data_lab/                # 可导入包；SiS artifacts 包含
│   ├── __init__.py
│   ├── repository/               # 【重构新增】仓储与同步控制面
│   │   ├── __init__.py
│   │   ├── box_repo.py           # Box API 元数据与下载
│   │   └── sync_manager.py       # Box 远端 vs Stage 元数据 Diff 比对与同步逻辑
│   ├── source/                   # 底层取数层（仅读 Stage / 本地）
│   │   ├── base.py
│   │   ├── local.py
│   │   └── snowflake.py
│   ├── transform/                # 纯函数解析层
│   │   ├── decode.py
│   │   ├── tables.py
│   │   ├── csv.py
│   │   ├── excel.py
│   │   ├── pdf.py
│   │   ├── pdf_render.py
│   │   └── html.py
│   ├── view/                     # 纯渲染展示层
│   │   ├── tabs.py
│   │   └── pdf.py
│   ├── model.py                  # 稳定中间模型
│   ├── caching.py                # 缓存收敛
│   └── errors.py                 # 类型化异常
│
├── tests/                        # 单元测试与 AppTest
├── .github/workflows/ci.yml      # CI 流水线
├── .streamlit/                   # config.toml 与 secrets.toml.example
├── snowflake.yml                 # SiS 部署配置（需包含 repository/）
└── pyproject.toml                # 依赖声明
