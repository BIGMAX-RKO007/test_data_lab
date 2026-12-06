"""source 层测试：本地 source + Snowflake Stage 名规范化。"""

from __future__ import annotations

from settings import CSV_NAME, DATA_DIR
from test_data_lab.errors import SourceError
from test_data_lab.source import LocalDirSource, normalize_stage, stage_join


def test_local_source_read_bytes():
    # 本地读取 CSV；UTF-8 BOM 容忍。
    src = LocalDirSource(DATA_DIR)
    raw = src.read_bytes(CSV_NAME)
    assert raw.startswith(b"\xef\xbb\xbf") or raw
    info = src.describe()
    assert info.kind == "local"


def test_local_source_read_asset():
    # HTML 资产 stylesheet.css。
    src = LocalDirSource(DATA_DIR)
    css = src.read_asset("test_data.files/stylesheet.css")
    assert css


def test_local_source_list_files():
    # 递归列出；含 sheet001.htm。
    src = LocalDirSource(DATA_DIR)
    names = {f.name for f in src.list_files()}
    assert "test_data.csv" in names
    assert "test_data.files/sheet001.htm" in names


def test_local_source_missing_raises():
    # 缺失文件抛 SourceError。
    src = LocalDirSource(DATA_DIR)
    try:
        src.read_bytes("nope-does-not-exist.csv")
    except SourceError:
        return
    raise AssertionError("expected SourceError")


def test_stage_normalize_and_join():
    # @stage 规范化；@stage/path 拼接。
    assert normalize_stage("DB.SCHEMA.STAGE") == "@DB.SCHEMA.STAGE"
    assert normalize_stage("@DB.SCHEMA.STAGE/") == "@DB.SCHEMA.STAGE"
    assert stage_join("@DB.SCHEMA.STAGE", "test_data.csv") == "@DB.SCHEMA.STAGE/test_data.csv"
