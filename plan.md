# Test Data Lab — 架构与重构计划（`plan.md`）

> **状态**：**核心业务架构演进（v2）**：引入 **Repository（仓储/同步管理层）**，将 Box 外部元数据拉取、Stage 元数据对比、差异预览与按需同步下沉为独立的 `repository/` 模块，与 Snowflake Stage 展示端（Dashboard）彻底解耦。
>
> **项目**：`C:\Users\FX\Projects\test_data_lab`（本地分支 `feature/sync-management-and-dashboard`）。

---

## 0. 核心架构理念与演进

本项目针对非结构化数据（CSV, Excel, PDF, HTML）的多格式同步、比对与解析展示，确立了**两大核心职责模块**：

1. **第一模块：Repository 与同步运维管理（「管理」与「控制」层）**
   * **职责**：封装在 `test_data_lab/repository/` 目录下。负责连接外部 Box API 获取远端元数据，读取 Snowflake Stage 当前的文件元数据，执行 **Diff（差异比对）**（识别新增、修改、无变化），并支持按需/手动将变动文件同步覆盖到 Snowflake Stage 中。
   * **交互**：在 Streamlit 页面提供专属的同步管理/运维面板，预览差异并触发同步。

2. **第二模块：Stage 数据展示与多格式比对（「纯展示」与「验钞机」层）**
   * **职责**：封装在 `test_data_lab/source/`、`transform/`、`view/` 目录下。不关心文件来源与同步过程，只负责高效读取 Snowflake Stage（或本地 `data/`）中的原始文件资产，经纯函数解析后在 Tab 中进行多格式比对展示。
   * **数据流向**：**`source (Stage) → transform (纯函数解析) → view (st.* 渲染)`**。

---

## 1. 目录结构设计（含 Repository 模块）

```text
test_data_lab/
├── streamlit_app.py              # 薄入口；main_file 不变；from app import main; main()
├── app.py                        # app wiring: 控制面板、Repository 同步管理 + source → transform → view
├── settings.py                   # 常量/配置
├── plan.md                       # 架构计划（本文档）
├── README.md                     # 项目说明
│
├── test_data_lab/                # 可导入包；SiS artifacts 包含
│   ├── __init__.py
│   ├── repository/               # 【新增】外部仓储与同步运维管理层
│   │   ├── __init__.py
│   │   ├── box_repo.py           # Box API 远端元数据拉取与内容下载
│   │   └── sync_manager.py       # Box 远端元数据 vs Snowflake Stage 元数据 Diff 比对与同步控制
│   ├── source/                   # 取数层（仅负责读取 Stage / 本地数据源）
│   │   ├── base.py               # 抽象 Source 接口
│   │   ├── local.py              # 本地目录 Source
│   │   └── snowflake.py          # Snowflake Stage Source (SnowflakeFile / snowpark)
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
- **SiS 部署**：通过 `snow streamlit deploy` 将应用部署到 Snowflake 容器运行时；`snowflake.yml` 的 `artifacts` 精准打包核心源码（含新增的 `repository/` 目录），不包含任何 secrets。
- **密钥安全**：所有敏感凭证（Box API Token 等）通过 `.streamlit/secrets.toml`（本地 only，已加入 `.gitignore`）或 Snowflake SiS 内置 Secrets 管理，严禁硬编码或提交至 GitHub 仓库。
