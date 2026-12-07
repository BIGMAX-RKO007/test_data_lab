"""Snowflake Stage metadata + upload adapter tests with fakes; no Snowflake network."""

from __future__ import annotations

import io

from test_data_lab.source import SnowflakeStageSource
from test_data_lab.source.snowflake import _relative_stage_name


class FakeDataFrame:
    def __init__(self, rows: list[dict], columns: list[str]) -> None:
        self.rows = rows
        self.columns = columns

    def iterrows(self):
        for index, row in enumerate(self.rows):
            yield index, row

    def __getattr__(self, name):
        raise AttributeError(name)


# pandas exposes `.columns`; our fake uses it directly. `iterrows` values are dicts.


class FakeSQL:
    def __init__(self, df: FakeDataFrame) -> None:
        self.df = df
        self.queries: list[str] = []

    def __call__(self, query: str):  # not used
        return self

    def to_pandas(self) -> FakeDataFrame:
        return self.df


class FakeSession:
    def __init__(self, df: FakeDataFrame) -> None:
        self.df = df
        self.queries: list[str] = []
        self.file = FakeFileOperation()

    def sql(self, query: str):
        self.queries.append(query)
        outer = self

        class Result:
            def to_pandas(self_inner):
                return outer.df

        return Result()


class FakeFileOperation:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def put_stream(self, stream: io.BytesIO, target: str, *, auto_compress: bool, overwrite: bool) -> None:
        self.calls.append(
            {
                "data": stream.read(),
                "target": target,
                "auto_compress": auto_compress,
                "overwrite": overwrite,
            }
        )


def test_relative_stage_name_strips_stage_prefix():
    assert _relative_stage_name("DB.SCHEMA.STAGE/test_data.csv", "@DB.SCHEMA.STAGE") == "test_data.csv"
    assert _relative_stage_name("@DB.SCHEMA.STAGE/test_data.files/a.png", "DB.SCHEMA.STAGE") == "test_data.files/a.png"
    assert _relative_stage_name("test_data.csv", "@DB.SCHEMA.STAGE") == "test_data.csv"


def test_list_files_normalizes_relative_names_and_reads_metadata():
    df = FakeDataFrame(
        rows=[
            {
                "name": "DB.SCHEMA.STAGE/test_data.csv",
                "size": 123,
                "last_modified": "2026-01-01 00:00:00",
                "md5": "abc",
            }
        ],
        columns=["name", "size", "last_modified", "md5"],
    )
    df.columns = df.columns  # keep FakeDataFrame attr
    session = FakeSession(df)
    source = SnowflakeStageSource(stage="DB.SCHEMA.STAGE", session=session, sis=True)
    files = source.list_files()

    assert files[0].name == "test_data.csv"
    assert files[0].size == 123
    assert files[0].last_modified == "2026-01-01 00:00:00"
    assert files[0].checksum == "abc"
    assert files[0].checksum_algorithm == "md5"
    assert session.queries == ["LIST @DB.SCHEMA.STAGE"]


def test_upload_bytes_uses_put_stream_no_compression_overwrite_and_safe_path():
    session = FakeSession(FakeDataFrame(rows=[], columns=[]))
    source = SnowflakeStageSource(stage="@DB.SCHEMA.STAGE", session=session, sis=True)
    source.upload_bytes("test_data.files/image001.png", b"PNG")

    call = session.file.calls[0]
    assert call["data"] == b"PNG"
    assert call["target"] == "@DB.SCHEMA.STAGE/test_data.files/image001.png"
    assert call["auto_compress"] is False
    assert call["overwrite"] is True


def test_upload_bytes_rejects_path_traversal():
    session = FakeSession(FakeDataFrame(rows=[], columns=[]))
    source = SnowflakeStageSource(stage="@DB.SCHEMA.STAGE", session=session, sis=True)
    try:
        source.upload_bytes("../secrets.txt", b"x")
    except Exception as exc:
        assert type(exc).__name__ == "SourceError"
    else:
        raise AssertionError("expected SourceError")
