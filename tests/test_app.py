"""Streamlit AppTest：完整 app 无 exception/error，指标正确。"""

from __future__ import annotations

from settings import APP_DIR
from streamlit.testing.v1 import AppTest


def test_streamlit_app_runs_without_errors():
    # 用 Streamlit 自带 AppTest 跑完整 streamlit_app.py。
    at = AppTest.from_file(str(APP_DIR / "streamlit_app.py"), default_timeout=30).run()

    assert not at.exception, [str(e.value) for e in at.exception]
    assert not at.error, [str(e.value) for e in at.error]

    titles = [t.value for t in at.title]
    assert any("Test Data Lab" in title for title in titles)

    # 顶部 4 指标：CSV 行、Excel 行、PDF 页、HTML 内联图。
    assert len(at.metric) >= 4
    assert at.success or at.info


def test_streamlit_app_metrics_match_test_data():
    # 真实样例指标：CSV/Excel=10，PDF=1，HTML=56。
    at = AppTest.from_file(str(APP_DIR / "streamlit_app.py"), default_timeout=30).run()
    assert not at.exception

    metric_values = [str(m.value) for m in at.metric]
    assert "10" in metric_values
    assert "1" in metric_values
    assert "56" in metric_values
