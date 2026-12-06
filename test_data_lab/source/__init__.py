"""source/：数据获取层；只取原始 bytes/资产/文件清单；不解析；不渲染。"""

from __future__ import annotations

from .base import AssetLoader, Source
from .local import LocalDirSource
from .snowflake import SnowflakeStageSource, detect_sis_session, normalize_stage, stage_join
from .box import (
    BOX_API_BASE_URL,
    BOX_OAUTH_AUTHORIZE_URL,
    BOX_OAUTH_TOKEN_URL,
    BOX_ROOT_FOLDER_ID,
    BoxApiSource,
    BoxSourceConfig,
)

__all__ = [
    "Source",
    "AssetLoader",
    "LocalDirSource",
    "SnowflakeStageSource",
    "BoxApiSource",
    "BoxSourceConfig",
    "detect_sis_session",
    "normalize_stage",
    "stage_join",
    "BOX_API_BASE_URL",
    "BOX_OAUTH_AUTHORIZE_URL",
    "BOX_OAUTH_TOKEN_URL",
    "BOX_ROOT_FOLDER_ID",
]
