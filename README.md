# Test Data Lab · 非结构化数据同步与实验台

`test_data_lab` 是一个基于 **Clean Architecture（整洁架构）** 设计的非结构化数据管理与可视化系统。它通过 **Streamlit** 实现对 **CSV / Excel / PDF / Excel-HTML** 四种格式数据的**同步管理、解析比对和还原展示**。

### 核心理念：双面解耦架构

1.  **控制面 (Control Plane) - 外部同步管理**：
    *   **Repository (仓储层)**：连接 Box API 监控远端文件变动。
    *   **Sync Management (运维管理)**：将远端元数据与 Snowflake Stage 现状进行 **Diff 比对**，支持按需、手动触发增量同步。
2.  **数据面 (Data Plane) - 展示与观测台**：
    *   **Infrastructure & Source (基础设施)**：高效读取 Snowflake Stage（或本地 `data/`）中的原始文件资产。
    *   **Transform (纯函数管道)**：将原始字节流解析、还原为结构化模型。
    *   **Presentation (可视化)**：对比不同格式下的还原差异，作为数据同步的“验钞机”。

---

## 1. 架构设计：**Clean Architecture (整洁架构)**

项目遵循同心圆依赖原则：内层不依赖外层，核心领域逻辑与外部技术栈彻底解耦。

```text
[ Presentation / UI ] ──▶ [ Application / Use Cases ] ──▶ [ Domain / Models ]
         │                          │                          ▲
         │                          ▼                          │
         └──────────────────▶ [ Infrastructure / Gateways ] ───┘
```

### 层级定义

*   **Domain (核心领域层)**：`test_data_lab/domain/`。定义稳定的中间模型与异常，**零依赖**。
*   **Application (应用用例层)**：`test_data_lab/application/`。编排业务流程（如 `SyncUseCase` 进行元数据比对与同步控制）。
*   **Infrastructure (基础设施层)**：`test_data_lab/infrastructure/`。对接 Box API 网关、Snowflake Stage 适配器、缓存机制。
*   **Transform (数据解析管道)**：`test_data_lab/transform/`。**100% 纯函数**，负责将原始 bytes 解析为 Domain 模型。
*   **Presentation (表现层)**：`test_data_lab/presentation/` 与 `app.py`。负责 UI 组件渲染、双面板编排与用户交互。

---

## 2. 目录结构

```text
test_data_lab/
├── streamlit_app.py              # 【Frameworks】最外层薄入口 (main_file)
├── app.py                        # 【Interface Adapters】App Wiring：编排同步管理面板 + 展示观测台
├── settings.py                   # 全局配置与常量
├── plan.md                       # 架构施工蓝图
├── README.md                     # 本文档
│
├── test_data_lab/                # 核心源码包
│   ├── domain/                   # 领域与模型层 (model.py, errors.py)
│   ├── application/              # 业务逻辑层 (sync_use_case.py)
│   ├── infrastructure/           # 基础设施层 (box_gateway.py, stage_gateway.py, caching.py)
│   ├── transform/                # 纯函数数据解析管道 (csv, excel, pdf, html...)
│   ├── presentation/             # 表现与展示层 (tabs.py, pdf_view.py)
│   └── source/                   # 【兼容层】读取适配器 (local.py, snowflake.py)
│
├── tests/                        # 单元测试与 Streamlit AppTest
├── snowflake.yml                 # SiS 部署清单
└── pyproject.toml                # 依赖与打包配置
```
