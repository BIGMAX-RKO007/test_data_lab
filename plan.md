# Test Data Lab — 架构与重构计划（`plan.md`）

> **状态**：**核心业务架构演进（v2）**：将 Box 调整为外部同步与元数据运维管理仓储（Repository / Sync Manager），与 Snowflake Stage 展示端（Dashboard）解耦。
>
> **项目**：`C:\Users\FX\Projects\test_data_lab`（本地分支 `feature/sync-management-and-dashboard`）。

---

## 0. 核心架构理念与演进

本项目针对非结构化数据（CSV, Excel, PDF, HTML）的多格式同步、比对与解析展示，确立了**两大核心职责模块**：

1. **第一模块：外部元数据对比与 Stage 同步管理（「管理」与「运维」层）**
   * **职责**：连接 Box API 异步获取远端元数据（`id`, `modified_at`, `size`, `sha1`），与 Snowflake Stage 中的现状进行 **Diff（差异比对）**。
   * **交互**：在 Streamlit 页面上以可视化列表清晰展示文件变动状态（新增、修改、无变化），并提供**按需/手动触发同步覆盖到 Snowflake Stage** 的操作入口。
   * **实现**：封装在 `test_data_lab/source/box.py` 与同步管理逻辑中。

2. **第二模块：Snowflake Stage 数据展示与多格式比对（「纯展示」与「验钞机」层）**
   * **职责**：不关心文件来源与同步过程，只负责高效读取 Snowflake Stage（或本地 `data/`）中的原始文件资产。
   * **数据流向**：**`source (Stage) → transform (纯函数解析) → view (st.* 渲染)`**。
   * **展现**：总览一致性检查、CSV 单元格/分节解析、Excel 与 BarChart、PDF 预览（`pypdfium2` 渲染）、HTML 大表及内联资源还原。

---

## 1. 目录结构设计

```text
test_data_lab/
├── streamlit_app.py              # 薄入口；main_file 不变；from app import main; main()
├── app.py                        # app wiring: 控制面板、同步管理 + source → transform → view
├── settings.py                   # 常量/配置
├── plan.md                       # 架构计划（本文档）
├── README.md                     # 项目说明
│
├── test_data_lab/                # 可导入包；SiS artifacts 包含
│   ├── __init__.py
│   ├── source/                   # 取数与同步管理
│   │   ├── base.py               # 抽象 Source 接口
│   │   ├── local.py              # 本地目录 Source
│   │   ├── snowflake.py          # Snowflake Stage Source (SnowflakeFile / snowpark)
│   │   └── box.py                # Box API 远端仓储、元数据 Diff 与同步管理
│   ├── transform/                # 纯函数解析（无 st.*、无 I/O）
│   │   ├── decode.py
│   │   ├── tables.py
│   │   ├── csv.py
│   │   ├── excel.py
│   │   ├── pdf.py
│   │   ├── pdf_render.py
│   │   └── html.py
│   ├── view/                     # 纯渲染展示层
│   │   ├── tabs.py               # 业务 Tab 展示
│   │   └── pdf.py                # PDF 预览与降级渲染
│   ├── model.py                  # 稳定中间数据模型
│   ├── caching.py                # st.cache_data / st.cache_resource 缓存收敛
│   └── errors.py                 # 类型化异常定义
│
├── tests/                        # pytest + Streamlit AppTest
├── .github/workflows/ci.yml      # CI 自动化流水线
├── .streamlit/                   # config.toml 与 secrets.toml.example
├── snowflake.yml                 # Snowflake in Snowflake (SiS) 部署配置
└── pyproject.toml                # 依赖包声明
```

---

## 2. 部署与安全规范

- **本地开发**：通过 `python -m streamlit run streamlit_app.py` 启动；支持本地 `data/` 目录离线调试。
- **SiS 部署**：通过 `snow streamlit deploy` 将应用部署到 Snowflake 容器运行时；`snowflake.yml` 的 `artifacts` 精准打包核心源码，不包含任何 secrets。
- **密钥安全**：所有敏感凭证（Box API Token 等）通过 `.streamlit/secrets.toml`（本地 only，已加入 `.gitignore`）或 Snowflake SiS 内置 Secrets 管理，严禁硬编码或提交至 GitHub 仓库。
