"""Local directory source."""

from __future__ import annotations

from pathlib import Path

from ..errors import SourceError
from ..model import RawFile, SourceInfo


class LocalDirSource:
    """Read test_data files from a local directory (usually project data/)."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def read_bytes(self, name: str) -> bytes:
        path = (self.root / name).resolve()
        try:
            return path.read_bytes()
        except OSError as exc:
            raise SourceError(f"cannot read local file {path}: {exc}") from exc

    def read_asset(self, name: str) -> bytes:
        return self.read_bytes(name)

    def list_files(self) -> list[RawFile]:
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
