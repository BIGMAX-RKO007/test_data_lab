"""Source protocol."""

from __future__ import annotations

from typing import Callable, Protocol

from ..model import RawFile, SourceInfo

AssetLoader = Callable[[str], bytes]


class Source(Protocol):
    """Read raw bytes from a source. Does not parse."""

    def read_bytes(self, name: str) -> bytes: ...

    def read_asset(self, name: str) -> bytes: ...

    def list_files(self) -> list[RawFile]: ...

    def describe(self) -> SourceInfo: ...

    @property
    def cache_key(self) -> str: ...
