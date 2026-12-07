"""Thin Streamlit wiring.

Two products:
1. Control Plane / Management — external Box metadata vs Stage diff + explicit sync.
2. Data Plane / Pure Display — read Stage / local data → transform → view.
"""

from __future__ import annotations

import streamlit as st

from settings import DATA_DIR, DEFAULT_STAGE, INITIAL_SIDEBAR_STATE, LAYOUT, PAGE_ICON, PAGE_TITLE
from test_data_lab.caching import cached_sis_session
from test_data_lab.presentation import render_stage_dashboard, render_sync_management


def _data_source_sidebar(sis_session) -> tuple[str, bool]:
    """Shared source selection. Stage selection belongs to app wiring, not pure display."""
    with st.sidebar:
        st.header("数据源")

        if sis_session is not None:
            st.success("SiS 运行环境")
            stage = st.text_input("Stage 名称", value=DEFAULT_STAGE)
            is_sis = True
        else:
            st.info("本地模式")
            stage = DEFAULT_STAGE
            is_sis = False
            st.caption(f"读取目录：`{DATA_DIR}`")

        if st.button("清空缓存并重新读取"):
            st.cache_data.clear()
            st.rerun()

        st.divider()
        st.caption("同步管理负责 Box → Stage；数据展示只读取 Stage / `data/`，不会隐式同步或直连 Box。")

    return stage, is_sis


def main() -> None:
    """Application wiring for management + pure display modules."""
    st.set_page_config(
        page_title=PAGE_TITLE,
        page_icon=PAGE_ICON,
        layout=LAYOUT,
        initial_sidebar_state=INITIAL_SIDEBAR_STATE,
    )

    sis_session = cached_sis_session()
    stage, is_sis = _data_source_sidebar(sis_session)

    st.title("Test Data Lab · 非结构化数据同步与实验台")
    st.caption("模块一：外部元数据 vs Stage 差异 + 手动同步 · 模块二：Stage 数据纯展示")

    sync_tab, data_tab = st.tabs(["外部元数据同步管理", "Stage 数据展示"])

    with sync_tab:
        render_sync_management(stage=stage, is_sis=is_sis, sis_session=sis_session)

    with data_tab:
        render_stage_dashboard(stage=stage, is_sis=is_sis)
