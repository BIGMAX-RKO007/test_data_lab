"""source/：数据获取层；只取原始 bytes/资产/文件清单；不解析；不渲染。"""

from __future__ import annotations

from .base import AssetLoader, Source
from .local import LocalDirSource
from .snowflake import SnowflakeStageSource, detect_sis_session, normalize_stage, stage_join

__all__ = [
    "Source",
    "AssetLoader",
    "LocalDirSource",
    "SnowflakeStageSource",
    "detect_sis_session",
    "normalize_stage",
    "stage_join",
]
