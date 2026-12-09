"""Snowflake Stage source：本地 + Streamlit in Snowflake 双模式。"""

from __future__ import annotations

import io
from typing import Any

from ..errors import SourceError
from ..model import RawFile, SourceInfo
from .local import _safe_relative_name

try:
    # SiS：复用当前用户 Snowflake session；本地没装 Snowpark 时降级 None。
    from snowflake.snowpark.context import get_active_session
except ImportError:
    get_active_session = None  # type: ignore[assignment]  # 本地未安装 Snowpark 时降级。


def normalize_stage(value: str) -> str:
    """Stage 名规范化：补 @、去尾 /；空值交由上游校验。"""
    stage = (value or "").strip()
    if not stage.startswith("@"):
        stage = "@" + stage
    return stage.rstrip("/")


def stage_join(stage: str, rel: str) -> str:
    """拼 SnowflakeFile 可读取的 @stage/path。"""
    return f"{normalize_stage(stage)}/{rel.lstrip('/')}"


def _relative_stage_name(raw_name: str, stage: str) -> str:
    """尽力把 Snowflake `LIST` 输出转换为 Stage 相对路径。"""
    name = raw_name.replace("\\", "/").strip()
    normalized_stage = normalize_stage(stage)[1:].strip("/")
    short_stage = normalized_stage.split(".")[-1]
    prefixes = [normalize_stage(stage), normalized_stage, short_stage, f"@{normalized_stage}", f"@{short_stage}"]
    lowered = name.lower()
    for prefix in prefixes:
        prefix = prefix.rstrip("/")
        if lowered.startswith(prefix.lower() + "/"):
            return name[len(prefix) + 1 :]
    return name.lstrip("@").lstrip("/") if name.lower().startswith(("@" + normalized_stage.lower() + "/", normalized_stage.lower() + "/")) else name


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
        """保存规范化 Stage 名、Snowflake session 和 SiS 标记。"""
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
        """用 Snowflake LIST 列出 Stage 文件，并尽量转换为相对路径。"""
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
            checksum_col = cols.get("md5") or cols.get("checksum")
            out: list[RawFile] = []
            for _, row in df.iterrows():
                raw_name = str(row[name_col])
                if raw_name.endswith("/"):
                    continue
                checksum = ""
                if checksum_col is not None:
                    value = row[checksum_col]
                    checksum = str(value) if value == value and value is not None else ""
                out.append(
                    RawFile(
                        name=_relative_stage_name(raw_name, self.stage),
                        size=int(row[size_col]) if size_col is not None and row[size_col] == row[size_col] else 0,
                        last_modified=str(row[mod_col]) if mod_col is not None else "",
                        checksum=checksum,
                        checksum_algorithm="md5" if checksum else "",
                    )
                )
            return sorted(out, key=lambda f: f.name)
        except Exception as exc:
            raise SourceError(f"cannot LIST {self.stage}: {exc}") from exc

    def upload_bytes(self, name: str, data: bytes) -> None:
        """上传 raw bytes 到 Stage 相对路径；不压缩；覆盖同名文件。"""
        if self.session is None:
            raise SourceError("Snowflake upload requires an active Snowflake session")
        safe_name = _safe_relative_name(name)
        target = stage_join(self.stage, safe_name)
        try:
            file_operation = self.session.file
            put_stream = getattr(file_operation, "put_stream", None)
            if put_stream is None:
                raise SourceError("Snowflake session.file.put_stream is not available")
            put_stream(io.BytesIO(data), target, auto_compress=False, overwrite=True)
        except SourceError:
            raise
        except Exception as exc:
            raise SourceError(f"cannot upload stage file {target}: {exc}") from exc

    def describe(self) -> SourceInfo:
        """返回 Snowflake Stage source 描述。"""
        return SourceInfo(kind="snowflake_stage", location=self.stage, sis=self.sis)

    @property
    def cache_key(self) -> str:
        """返回 Stage 缓存 key。"""
        return f"snowflake_stage:{self.stage}"
