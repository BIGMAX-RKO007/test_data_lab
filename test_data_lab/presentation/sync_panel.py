"""Presentation: Control Plane — external remote metadata vs Stage diff + confirm sync."""

from __future__ import annotations

import streamlit as st

from settings import DATA_DIR
from test_data_lab.application import FileChange, StageOnlyFile, SyncDiff, SyncResult, SyncUseCase
from test_data_lab.source import BoxApiSource, LocalDirSource, SnowflakeStageSource

_SYNC_DIFF_KEY = "sync_management_diff"
_SYNC_RESULT_KEY = "sync_management_result"


def _change_row(change: FileChange) -> dict[str, object]:
    remote = change.remote
    stage = change.stage
    return {
        "文件": change.name,
        "状态": change.status,
        "原因": change.reason,
        "远端大小": remote.size,
        "Stage大小": stage.size if stage else None,
        "远端修改时间": remote.last_modified or "-",
        "Stage修改时间": stage.last_modified if stage else "-",
        "远端校验和": remote.checksum or "-",
        "校验算法": remote.checksum_algorithm or "-",
    }


def _stage_only_row(item: StageOnlyFile) -> dict[str, object]:
    return {
        "文件": item.name,
        "Stage大小": item.stage.size,
        "Stage修改时间": item.stage.last_modified or "-",
    }


def _render_diff(diff: SyncDiff) -> None:
    changed = diff.changed
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("新增", len(diff.added))
    col2.metric("修改", len(diff.modified))
    col3.metric("无变化", len(diff.unchanged))
    col4.metric("Stage独有", len(diff.stage_only))

    if changed:
        st.subheader("待同步：新增 / 修改")
        st.dataframe([_change_row(change) for change in changed], width="stretch")
    else:
        st.success("未发现新增或修改的远端文件。")

    if diff.unchanged:
        with st.expander("查看无变化文件"):
            st.dataframe([_change_row(change) for change in diff.unchanged], width="stretch")

    if diff.stage_only:
        with st.expander("Stage 独有文件（不会自动删除）"):
            st.dataframe([_stage_only_row(item) for item in diff.stage_only], width="stretch")


def _render_result(result: SyncResult) -> None:
    if result.synced:
        st.success(f"已同步 {len(result.synced)} 个文件：{', '.join(result.synced[:10])}")
    if result.failed:
        st.error(f"{len(result.failed)} 个文件同步失败；未隐藏任何错误。")
        st.dataframe(
            [
                {"文件": failure.name, "错误类型": failure.error_type, "错误": failure.message}
                for failure in result.failed
            ],
            width="stretch",
        )


def _render_sync_problem(title: str, exc: Exception, *, is_sis: bool) -> None:
    """Render caught sync errors; local mode keeps Stage/display usable; never print secrets intentionally."""
    detail = f"{type(exc).__name__}: {exc}"
    if is_sis:
        st.error(f"{title}：{detail}")
    else:
        st.warning(
            f"{title}。本地模式已安全捕获，**Stage 数据展示仍可读取 `data/`**；"
            "没有 Box 数据源时无需运行外部同步。"
        )
        with st.expander("查看已捕获的 Box 同步错误"):
            st.code(detail)


def render_sync_management(*, stage: str, is_sis: bool, sis_session) -> None:
    """Management panel. Step 1 scan diff; step 2 explicitly confirm sync. Pure display lives elsewhere."""
    st.markdown("### 外部元数据对比与同步管理")
    destination = f"Snowflake Stage `{stage}`" if is_sis else "本地 `data/`"
    st.caption(f"源：Box API · 目标：{destination}。比对新增、修改、无变化；Stage 独有文件不会被删除。")

    # Construct infrastructure only; no remote API request happens until scan/sync buttons are clicked.
    try:
        remote_repo = BoxApiSource.from_streamlit(st.secrets)
        stage_repo = (
            SnowflakeStageSource(stage=stage, session=sis_session, sis=True)
            if is_sis
            else LocalDirSource(DATA_DIR)
        )
        use_case = SyncUseCase(remote_repo=remote_repo, stage_repo=stage_repo)
    except Exception as exc:
        _render_sync_problem("同步数据源初始化失败", exc, is_sis=is_sis)
        return

    scan_clicked = st.button("1. 扫描 Box 与 Stage 元数据差异", key="scan_sync_changes")
    if scan_clicked:
        st.session_state[_SYNC_RESULT_KEY] = None
        try:
            with st.spinner("正在读取远端/Stage 元数据并比对..."):
                st.session_state[_SYNC_DIFF_KEY] = use_case.scan_changes()
        except Exception as exc:
            st.session_state[_SYNC_DIFF_KEY] = None
            _render_sync_problem("元数据比对失败", exc, is_sis=is_sis)

    diff = st.session_state.get(_SYNC_DIFF_KEY)
    if isinstance(diff, SyncDiff):
        _render_diff(diff)

    changed_names = diff.changed_names if isinstance(diff, SyncDiff) else []
    sync_clicked = st.button(
        "2. 确认同步新增/修改到目标 Stage",
        key="confirm_sync_changes",
        disabled=not changed_names,
        help="只上传扫描结果中的新增/修改文件；不会删除 Stage 独有文件。",
    )
    if sync_clicked:
        try:
            with st.spinner("正在把新增/修改文件同步到目标 Stage..."):
                result = use_case.sync_files(changed_names)
        except Exception as exc:
            st.session_state[_SYNC_RESULT_KEY] = None
            _render_sync_problem("同步失败", exc, is_sis=is_sis)
        else:
            st.session_state[_SYNC_RESULT_KEY] = result
            st.session_state[_SYNC_DIFF_KEY] = None
            if result.synced:
                st.cache_data.clear()
            st.rerun()

    result = st.session_state.get(_SYNC_RESULT_KEY)
    if isinstance(result, SyncResult):
        _render_result(result)
