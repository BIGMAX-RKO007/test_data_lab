"""Source 协议。"""

from __future__ import annotations

from typing import Callable, Protocol

from ..model import RawFile, SourceInfo

# transform.build_html 注入的资产读取器；不要求 transform 自己做 I/O。
AssetLoader = Callable[[str], bytes]


class Source(Protocol):
    """读取原始字节的数据源协议；不解析、不渲染。"""

    def read_bytes(self, name: str) -> bytes:
        """读取文件/资产字节。"""
        ...

    def read_asset(self, name: str) -> bytes:
        """读取额外资产，如 test_data.files/stylesheet.css、imageNNN.png。"""
        ...

    def list_files(self) -> list[RawFile]:
        """列出文件清单。"""
        ...

    def describe(self) -> SourceInfo:
        """返回数据源描述。"""
        ...

    @property
    def cache_key(self) -> str:
        """稳定缓存 key 前缀。"""
        ...
