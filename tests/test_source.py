from __future__ import annotations

from settings import CSV_NAME, DATA_DIR
from test_data_lab.errors import SourceError
from test_data_lab.source import LocalDirSource, normalize_stage, stage_join


def test_local_source_read_bytes():
    src = LocalDirSource(DATA_DIR)
    raw = src.read_bytes(CSV_NAME)
    assert raw.startswith(b"\xef\xbb\xbf") or raw  # UTF-8 BOM tolerated
    info = src.describe()
    assert info.kind == "local"


def test_local_source_read_asset():
    src = LocalDirSource(DATA_DIR)
    css = src.read_asset("test_data.files/stylesheet.css")
    assert css


def test_local_source_list_files():
    src = LocalDirSource(DATA_DIR)
    names = {f.name for f in src.list_files()}
    assert "test_data.csv" in names
    assert "test_data.files/sheet001.htm" in names


def test_local_source_missing_raises():
    src = LocalDirSource(DATA_DIR)
    try:
        src.read_bytes("nope-does-not-exist.csv")
    except SourceError:
        return
    raise AssertionError("expected SourceError")


def test_stage_normalize_and_join():
    assert normalize_stage("DB.SCHEMA.STAGE") == "@DB.SCHEMA.STAGE"
    assert normalize_stage("@DB.SCHEMA.STAGE/") == "@DB.SCHEMA.STAGE"
    assert stage_join("@DB.SCHEMA.STAGE", "test_data.csv") == "@DB.SCHEMA.STAGE/test_data.csv"
