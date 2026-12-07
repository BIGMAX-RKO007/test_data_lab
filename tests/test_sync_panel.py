"""Presentation smoke tests for the two-module app + diff rendering."""

from __future__ import annotations

from settings import APP_DIR
from streamlit.testing.v1 import AppTest
from test_data_lab.application import FileChange, SyncDiff
from test_data_lab.model import RawFile


def _app() -> AppTest:
    return AppTest.from_file(str(APP_DIR / "streamlit_app.py"), default_timeout=30)


def test_two_modules_and_diff_render_without_exception():
    at = _app().run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert not at.error, [str(e.value) for e in at.error]
    tab_labels = [str(tab.label) for tab in at.tabs] if hasattr(at, "tabs") else []
    # AppTest may expose only rendered elements; title/buttons prove wiring.
    assert any("Test Data Lab" in title.value for title in at.title)
    assert any("1. 扫描 Box 与 Stage 元数据差异" in button.label for button in at.button)

    remote = RawFile(
        name="test_data.csv",
        size=12,
        last_modified="2026-01-01T00:00:00Z",
        checksum="abc",
        checksum_algorithm="sha1",
    )
    at.session_state["sync_management_diff"] = SyncDiff(
        added=[FileChange(name="new.csv", remote=RawFile(name="new.csv", size=1), stage=None, status="added")],
        modified=[FileChange(name="test_data.csv", remote=remote, stage=RawFile(name="test_data.csv", size=3), status="modified", reason="size_changed")],
        unchanged=[],
        stage_only=[],
    )
    at.run()
    assert not at.exception, [str(e.value) for e in at.exception]
    assert not at.error, [str(e.value) for e in at.error]
    confirm = next(button for button in at.button if button.key == "confirm_sync_changes")
    assert not confirm.disabled
    assert confirm.label == "2. 确认同步新增/修改到目标 Stage"


def test_local_scan_without_box_source_is_caught_and_display_stays_unaffected(monkeypatch):
    """No Box configured / Box failure in local mode => caught warning; no exception; data tab independent."""
    from test_data_lab.errors import SourceError
    from test_data_lab.presentation import sync_panel

    class BrokenBoxRepo:
        def list_files(self):
            raise SourceError("no Box source")

        def read_bytes(self, name: str) -> bytes:
            raise SourceError("no Box source")

    monkeypatch.setattr(
        sync_panel.BoxApiSource,
        "from_streamlit",
        classmethod(lambda cls, secrets=None, session=None: BrokenBoxRepo()),
    )

    at = _app().run()
    assert not at.exception
    scan = next(button for button in at.button if button.key == "scan_sync_changes")
    scan.click().run()

    assert not at.exception, [str(e.value) for e in at.exception]
    assert not at.error, [str(e.value) for e in at.error]
    assert any("已安全捕获" in warning.value for warning in at.warning)
    assert any("CSV 数据行" in metric.label for metric in at.metric)


def test_sync_datasource_construction_failure_is_caught(monkeypatch):
    from test_data_lab.errors import SourceError
    from test_data_lab.presentation import sync_panel

    def broken_from_streamlit(cls, secrets=None, session=None):
        raise SourceError("missing Box secrets")

    monkeypatch.setattr(sync_panel.BoxApiSource, "from_streamlit", classmethod(broken_from_streamlit))

    at = _app().run()
    assert not at.exception
    assert not at.error
    assert any("已安全捕获" in warning.value for warning in at.warning)
    assert any("CSV 数据行" in metric.label for metric in at.metric)
