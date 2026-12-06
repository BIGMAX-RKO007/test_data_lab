"""本地目录 source。"""

from __future__ import annotations

from pathlib import Path

from ..errors import SourceError
from ..model import RawFile, SourceInfo


class LocalDirSource:
    """读取本地 data/；本地模式；不需要 Snowflake。"""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def read_bytes(self, name: str) -> bytes:
        """读取 root/name；失败抛 SourceError。"""
        path = (self.root / name).resolve()
        try:
            return path.read_bytes()
        except OSError as exc:
            raise SourceError(f"cannot read local file {path}: {exc}") from exc

    def read_asset(self, name: str) -> bytes:
        """本地资产；name 可带 test_data.files/ 子目录。"""
        return self.read_bytes(name)

    def list_files(self) -> list[RawFile]:
        """递归列出本地文件。"""
        if not self.root.exists():
            return []
        out: list[RawFile] = []
        for path in sorted(p for p in self.root.rglob("*") if p.is_file()):
            stat = path.stat()
            out.append(
                RawFile(
                    name=path.relative_to(self.root).as_posix(),
                    size=stat.st_size,
                    last_modified=str(stat.st_mtime),
                )
            )
        return out

    def describe(self) -> SourceInfo:
        return SourceInfo(kind="local", location=str(self.root), sis=False)

    @property
    def cache_key(self) -> str:
        return f"local:{self.root}"
