"""Test Data Lab 应用入口：把两个独立模块组装到一个 Streamlit 页面。

本文件不直接实现 Box 请求、文件解析或数据库读取；这些工作在 `test_data_lab/` 内完成。

两个顶层模块
------------
1. 外部元数据同步管理（`render_sync_management`）
   - Box 远端文件元数据 vs Snowflake Stage / 本地 `data/` 现状
   - 找出新增、修改、无变化、Stage 独有文件
   - 用户先“扫描差异”，再明确点击“确认同步”
   - 只同步新增/修改；不自动删除 Stage 独有文件

2. Stage 数据纯展示（`render_stage_dashboard`）
   - 本地运行：读取项目 `data/`
   - Snowflake SiS：读取所选 Snowflake Stage
   - source 取原始文件 → transform 纯函数解析 → view 渲染
   - 不连接 Box；不执行同步；不隐式修改数据

整体流程
--------
`main()`
  → 读取 Snowflake session / 本地环境
  → `_data_source_sidebar(...)` 选择 Stage + 是否 SiS
  → `render_sync_management(...)`
  → `render_stage_dashboard(...)`
"""

# Python 3.11+ 兼容的类型标注；不影响运行逻辑。
from __future__ import annotations

# `st` 是 Streamlit 的简写：网页标题、按钮、Tabs、侧边栏等都从这里调用。
import streamlit as st

# 从 settings.py 读取固定配置，不把 secret 放在源码里。
from settings import DATA_DIR, DEFAULT_STAGE, INITIAL_SIDEBAR_STATE, LAYOUT, PAGE_ICON, PAGE_TITLE

# 返回 Snowflake session；本地运行时返回 None。Streamlit cache_resource 在 caching.py 内。
from test_data_lab.caching import cached_sis_session

# 两个已经拆分好的表现层模块；app.py 只负责调用，不重复实现业务逻辑。
from test_data_lab.presentation import render_stage_dashboard, render_sync_management


def _data_source_sidebar(sis_session) -> tuple[str, bool]:
    """侧边栏数据源。

    输入：
        sis_session: Snowflake SiS 当前 session；本地运行时为 None。

    返回：
        `(stage, is_sis)`
        - `stage: str`：Snowflake Stage 名称，例如 @DB.SCHEMA.STAGE；
        - `is_sis: bool`：True=Snowflake Stage；False=本地 `data/`。

    注意：
        本地 `stage` 值会返回，但纯展示和同步逻辑在本地模式不用它读取 Stage。
    """
    # `with st.sidebar:` 表示下面区块里的组件放在左侧边栏。
    with st.sidebar:
        st.header("数据源")

        # `is not None` 表示“不是空值”；SiS session 存在即认为在 Snowflake 中运行。
        if sis_session is not None:
            # ---------- Snowflake SiS 模式 ----------
            st.success("SiS 运行环境")

            # 网页输入框；返回值保存到 stage；默认 DEFAULT_STAGE。
            stage = st.text_input("Stage 名称", value=DEFAULT_STAGE)

            is_sis = True
        else:
            # ---------- 本地模式 ----------
            st.info("本地模式")

            # 保留返回值形状；实际本地读取目录是 DATA_DIR=项目根目录/data。
            stage = DEFAULT_STAGE
            is_sis = False
            st.caption(f"读取目录：`{DATA_DIR}`")

        # 按钮：点击一次返回 True；执行后 Streamlit 会从头重新运行脚本。
        if st.button("清空缓存并重新读取"):
            st.cache_data.clear()  # 清空 Streamlit 数据缓存，避免旧文件结果。
            st.rerun()  # 立即重新运行整个应用。

        st.divider()  # 横向分隔线。
        st.caption("同步管理负责 Box → Stage；数据展示只读取 Stage / `data/`，不会隐式同步或直连 Box。")

    return stage, is_sis


def main() -> None:
    """应用总装配入口；不返回业务数据，只向 Streamlit 页面输出内容。"""

    # 页面配置必须在其他 st.* 页面命令之前调用；只调用一次。
    st.set_page_config(
        page_title=PAGE_TITLE,
        page_icon=PAGE_ICON,
        layout=LAYOUT,
        initial_sidebar_state=INITIAL_SIDEBAR_STATE,
    )

    # 1. 获取运行环境
    # Snowflake SiS：复用当前 Snowflake session。
    # 本地：cached_sis_session() 返回 None，进入 data/ 模式。
    sis_session = cached_sis_session()

    # 2. 获取数据源选择
    # `stage, is_sis = ...` 表示把函数返回的两个值分别赋给两个变量。
    stage, is_sis = _data_source_sidebar(sis_session)

    # 3. 页面标题与说明
    st.title("Test Data Lab · 非结构化数据同步与实验台")
    st.caption("模块一：外部元数据 vs Stage 差异 + 手动同步 · 模块二：Stage 数据纯展示")

    # 4. 两个顶层 Tab；返回的两个 Tab 对象分别用于放置对应内容。
    sync_tab, data_tab = st.tabs(["外部元数据同步管理", "Stage 数据展示"])

    # ---------- 模块一：管理 / 运维 ----------
    # `with sync_tab:` 表示下面 render_sync_management 输出放进第一个 Tab。
    with sync_tab:
        render_sync_management(
            stage=stage,  # Snowflake Stage 名称；本地仅保留，不读取 Stage
            is_sis=is_sis,  # True=Snowflake Stage；False=本地 data/
            sis_session=sis_session,  # Snowflake session；本地 None
        )

    # ---------- 模块二：纯展示 ----------
    # `with data_tab:` 表示下面 render_stage_dashboard 输出放进第二个 Tab。
    with data_tab:
        render_stage_dashboard(
            stage=stage,  # Snowflake Stage 名称；本地不使用
            is_sis=is_sis,  # True=读取 Stage；False=读取 DATA_DIR
        )
