# Test Data Lab — 整洁架构（Clean Architecture）重构施工蓝图（`plan.md`）

> **状态**：**设计已升级**：正式采用**整洁架构（Clean Architecture） / 领域分层原则**进行全代码重构。彻底实现依赖倒置与职责分离。
>
> **项目**：`C:\Users\FX\Projects\test_data_lab`（本地分支 `feature/sync-management-and-dashboard`）。

---

## 0. 核心架构设计与层级职责

本项目针对非结构化数据（CSV, Excel, PDF, HTML）的多格式同步、比对与解析展示，划分为以下 5 个同心圆/分层模块：

1. **`domain/`（核心领域与模型层）**
   * **职责**：最核心层。定义稳定的中间数据模型（`Table`, `CsvDoc`, `Sheet`, `ExcelDoc`, `PdfDoc`, `HtmlDoc` 等）与领域异常。**零外部依赖**（不碰 Streamlit、不碰 I/O、不碰 API）。
2. **`application/`（应用用例与业务逻辑层）**
   * **职责**：编排核心业务流程。例如 `SyncUseCase`：协调 Box 网盘远端元数据与 Snowflake Stage 现状的 **Diff 差异比对**，并执行按需同步覆盖。
3. **`infrastructure/`（基础设施与网关层）**
   * **职责**：对接外部世界与存储介质。
   * **组件**：`box_gateway.py`（Box REST API 适配）、`stage_gateway.py`（Snowflake Stage / 本地目录读取适配）、`caching.py`（缓存收敛）。
4. **`transform/`（纯函数解析管道）**
   * **职责**：纯数据处理服务。负责将基础设施层读到的原始字节（bytes）清洗、解码、解析为 `domain/` 定义的模型。**100% 纯函数，无 I/O，极易单测**。
5. **`presentation/` & `app.py`（表现层与应用装配）**
   * **职责**：UI 与交互编排。
   * **面板 A（同步运维管理面）**：展示 Box vs Stage 差异并触发同步。
   * **面板 B（数据观测台）**：流经 `infrastructure → transform → presentation`，多格式展示与一致性校验。

---

## 1. 目标目录结构（整洁架构规范）

```text
test_data_lab/
├── streamlit_app.py              # 【Frameworks】薄入口 (main_file 不变)
├── app.py                        # 【Interface Adapters】App Wiring 与双面板编排
├── settings.py                   # 全局常量与配置
├── plan.md                       # 架构计划（本文档）
├── README.md                     # 项目说明
│
├── test_data_lab/                # 可导入包；SiS artifacts 包含
│   ├── __init__.py
│   │
│   ├── domain/                   # 【Core / Entities】核心领域与模型层 (零依赖)
│   │   ├── __init__.py
│   │   ├── model.py              # 稳定中间数据模型
│   │   └── errors.py             # 领域异常定义
│   │
│   ├── application/              # 【Use Cases】应用用例/业务逻辑层
│   │   ├── __init__.py
│   │   └── sync_use_case.py      # 同步用例：Box 元数据 vs Stage 元数据 Diff 与同步控制
│   │
│   ├── infrastructure/           # 【Interface Adapters / Gateways】基础设施层
│   │   ├── __init__.py
│   │   ├── box_gateway.py        # Box REST API 网关
│   │   ├── stage_gateway.py      # Snowflake Stage / 本地存储网关
│   │   └── caching.py            # st.cache_data / st.cache_resource 缓存
│   │
│   ├── presentation/             # 【UI Components】表现与展示层
│   │   ├── __init__.py
│   │   ├── tabs.py               # 业务 Tab 展示
│   │   └── pdf_view.py           # PDF 预览组件
│   │
│   └── transform/                # 【Domain Services】纯函数数据解析管道
│       ├── __init__.py
│       ├── decode.py             # 乱码探测与解码
│       ├── tables.py             # 表格分节与对齐
│       ├── csv.py                # CSV 解析
│       ├── excel.py              # Excel 解析
│       ├── pdf.py                # PDF 文本解析
│       ├── pdf_render.py         # pypdfium2 页面渲染
│       └── html.py               # Excel-HTML 解析
│
├── tests/                        # 单元测试与 AppTest
├── .github/workflows/ci.yml      # CI 流水线
├── .streamlit/                   # config.toml 与 secrets.toml.example
├── snowflake.yml                 # SiS 部署配置（需包含 domain/, application/, infrastructure/, presentation/, transform/）
└── pyproject.toml                # 依赖声明
```
