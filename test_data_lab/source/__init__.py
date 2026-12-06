"""source/: data acquisition only. No parsing; no rendering."""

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
