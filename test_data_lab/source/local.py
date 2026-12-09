"""本地目录 source。"""

from __future__ import annotations

from pathlib import Path

from ..errors import SourceError
from ..model import RawFile, SourceInfo


def _safe_relative_name(name: str) -> str:
    """返回规范化相对路径；拒绝绝对路径和 `..` 穿越。"""
    normalized = name.replace("\\", "/")
    if not normalized or normalized.startswith("/") or (len(normalized) > 1 and normalized[1] == ":"):
        raise SourceError(f"invalid relative file name {name!r}")
    parts = [part for part in normalized.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise SourceError(f"invalid relative file name {name!r}")
    return "/".join(parts)


class LocalDirSource:
    """读取本地 data/；本地模式；不需要 Snowflake。"""

    def __init__(self, root: str | Path) -> None:
        """保存根目录；读取和写入都限制在该根目录内。"""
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

    def upload_bytes(self, name: str, data: bytes) -> None:
        """把 bytes 写入 root/name；拒绝路径穿越。"""
        target_name = _safe_relative_name(name)
        target = (self.root / target_name).resolve()
        try:
            target.relative_to(self.root)
        except ValueError as exc:
            raise SourceError(f"invalid local file name {name!r}") from exc
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        except OSError as exc:
            raise SourceError(f"cannot write local file {target}: {exc}") from exc

    def describe(self) -> SourceInfo:
        """返回本地 source 描述。"""
        return SourceInfo(kind="local", location=str(self.root), sis=False)

    @property
    def cache_key(self) -> str:
        """返回本地目录缓存 key。"""
        return f"local:{self.root}"
