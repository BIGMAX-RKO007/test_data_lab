"""Snowflake Stage source：本地 + Streamlit in Snowflake 双模式。"""

from __future__ import annotations

from typing import Any

from ..errors import SourceError
from ..model import RawFile, SourceInfo

try:
    # SiS：复用当前用户 Snowflake session；本地没装 Snowpark 时降级 None。
    from snowflake.snowpark.context import get_active_session
except ImportError:
    get_active_session = None  # type: ignore[assignment]


def normalize_stage(value: str) -> str:
    """Stage 名规范化：补 @、去尾 /；空值交由上游校验。"""
    stage = (value or "").strip()
    if not stage.startswith("@"):
        stage = "@" + stage
    return stage.rstrip("/")


def stage_join(stage: str, rel: str) -> str:
    """拼 SnowflakeFile 可读取的 @stage/path。"""
    return f"{normalize_stage(stage)}/{rel.lstrip('/')}"


def detect_sis_session() -> Any | None:
    """SiS 返回 active session；本地返回 None。"""
    if get_active_session is None:
        return None
    try:
        return get_active_session()
    except Exception:
        return None


class SnowflakeStageSource:
    """从 Snowflake Stage 读取原始字节，不落本地磁盘，不解析。"""

    def __init__(self, stage: str, session: Any | None = None, sis: bool = True) -> None:
        self.stage = normalize_stage(stage)
        self.session = session
        self.sis = sis

    def read_bytes(self, name: str) -> bytes:
        """读取 @stage/name；先 SnowflakeFile，失败可 session.file.get_stream 兜底。"""
        path = stage_join(self.stage, name)
        try:
            from snowflake.snowpark.files import SnowflakeFile

            with SnowflakeFile.open(path, "rb") as handle:
                return handle.read()
        except Exception as snowflake_file_error:
            if self.session is not None:
                try:
                    stream = self.session.file.get_stream(path)
                    try:
                        return stream.read()
                    finally:
                        stream.close()
                except Exception as stream_error:
                    raise SourceError(
                        f"cannot read stage file {path}: "
                        f"SnowflakeFile={snowflake_file_error}; get_stream={stream_error}"
                    ) from stream_error
            raise SourceError(f"cannot read stage file {path}: {snowflake_file_error}") from snowflake_file_error

    def read_asset(self, name: str) -> bytes:
        """读取 Stage 上额外资产；test_data.files/* 需保留子目录。"""
        return self.read_bytes(name)

    def list_files(self) -> list[RawFile]:
        """用 Snowflake LIST 列出 Stage 文件。"""
        if self.session is None:
            return []
        try:
            df = self.session.sql(f"LIST {self.stage}").to_pandas()
            cols = {str(c).lower(): c for c in df.columns}
            name_col = cols.get("name")
            if name_col is None:
                return []
            size_col = cols.get("size")
            mod_col = cols.get("last_modified")
            out: list[RawFile] = []
            for _, row in df.iterrows():
                name = str(row[name_col])
                if name.endswith("/"):
                    continue
                out.append(
                    RawFile(
                        name=name,
                        size=int(row[size_col]) if size_col is not None and row[size_col] == row[size_col] else 0,
                        last_modified=str(row[mod_col]) if mod_col is not None else "",
                    )
                )
            return sorted(out, key=lambda f: f.name)
        except Exception as exc:
            raise SourceError(f"cannot LIST {self.stage}: {exc}") from exc

    def describe(self) -> SourceInfo:
        return SourceInfo(kind="snowflake_stage", location=self.stage, sis=self.sis)

    @property
    def cache_key(self) -> str:
        return f"snowflake_stage:{self.stage}"
