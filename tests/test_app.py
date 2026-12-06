from __future__ import annotations

from settings import APP_DIR
from streamlit.testing.v1 import AppTest


def test_streamlit_app_runs_without_errors():
    at = AppTest.from_file(str(APP_DIR / "streamlit_app.py"), default_timeout=30).run()

    assert not at.exception, [str(e.value) for e in at.exception]
    assert not at.error, [str(e.value) for e in at.error]

    titles = [t.value for t in at.title]
    assert any("Test Data Lab" in title for title in titles)

    # 4 metrics at top: CSV rows, Excel rows, PDF pages, HTML inline images
    assert len(at.metric) >= 4

    # 5 tabs in current app (AppTest exposes tab labels depending on version; don't overassert)
    assert at.success or at.info  # local mode banner etc.


def test_streamlit_app_metrics_match_test_data():
    at = AppTest.from_file(str(APP_DIR / "streamlit_app.py"), default_timeout=30).run()
    assert not at.exception

    metric_values = [str(m.value) for m in at.metric]
    # CSV data rows=10, Excel data rows=10, PDF pages=1, HTML inline=56
    assert "10" in metric_values
    assert "1" in metric_values
    assert "56" in metric_values
