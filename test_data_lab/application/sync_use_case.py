"""应用层：远端 / Box 元数据与 Snowflake Stage 元数据差异比对 + 按需同步。"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal, Protocol

from ..errors import SourceError
from ..model import RawFile

FileStatus = Literal["added", "modified", "unchanged"]


@dataclass(frozen=True)
class FileChange:
    """单个远端文件与 Stage 文件的元数据比较结果。"""

    name: str
    remote: RawFile
    stage: RawFile | None
    status: FileStatus
    reason: str = ""


@dataclass(frozen=True)
class StageOnlyFile:
    """远端不存在、但 Stage 中存在的文件；不会执行删除。"""

    name: str
    stage: RawFile


@dataclass(frozen=True)
class SyncDiff:
    """管理视图：added / modified / unchanged + stage-only；不删除远端或 Stage 文件。"""

    added: list[FileChange] = field(default_factory=list)
    modified: list[FileChange] = field(default_factory=list)
    unchanged: list[FileChange] = field(default_factory=list)
    stage_only: list[StageOnlyFile] = field(default_factory=list)

    @property
    def changed(self) -> list[FileChange]:
        """返回需要同步的新增和修改文件。"""
        return [*self.added, *self.modified]

    @property
    def changed_names(self) -> list[str]:
        """返回需要同步的文件名，按字典序排列。"""
        return sorted(change.name for change in self.changed)

    @property
    def remote_count(self) -> int:
        """统计远端文件数量。"""
        return len(self.added) + len(self.modified) + len(self.unchanged)

    @property
    def stage_count(self) -> int:
        """统计 Stage 现有文件数量。"""
        return len(self.modified) + len(self.unchanged) + len(self.stage_only)


    @property
    def changed_count(self) -> int:
        """统计新增和修改的数量。"""
        return len(self.changed)


@dataclass(frozen=True)
class SyncFailure:
    """单个文件同步失败信息；错误信息应在展示前脱敏。"""

    name: str
    error_type: str
    message: str


@dataclass(frozen=True)
class SyncResult:
    """同步结果：已成功文件和逐文件失败信息。"""

    synced: list[str] = field(default_factory=list)
    failed: list[SyncFailure] = field(default_factory=list)


class RemoteRepository(Protocol):
    """远端文件读取协议（例如 Box API）；不负责解析或渲染。"""

    def list_files(self) -> list[RawFile]:
        """列出远端文件清单和元数据。"""
        ...

    def read_bytes(self, name: str) -> bytes:
        """读取指定远端文件的原始字节。"""
        ...


class StageRepository(Protocol):
    """Snowflake Stage 或本地测试仓储协议：列出、读取、上传。"""

    def list_files(self) -> list[RawFile]:
        """列出目标 Stage / 本地目录中的现有文件。"""
        ...

    def read_bytes(self, name: str) -> bytes:
        """读取目标中的指定文件。"""
        ...

    def upload_bytes(self, name: str, data: bytes) -> None:
        """把原始字节上传到目标相对路径。"""
        ...


def _name(name: str) -> str:
    """匹配相对名称；不依赖操作系统路径分隔符。"""
    normalized = name.replace("\\", "/").strip()
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.lstrip("/")


def _safe_remote_name(name: str) -> str:
    """校验并规范化远端相对路径；拒绝绝对路径、盘符和 `..` 穿越。"""
    normalized = _name(name)
    if (
        not normalized
        or name.startswith(("/", "\\"))
        or (len(name) > 1 and name[1] == ":")
        or any(part == ".." for part in normalized.split("/"))
    ):
        raise SourceError(f"invalid remote relative file name {name!r}")
    return normalized


def _parse_datetime(value: str) -> datetime | None:
    """尽量把 Box / Snowflake / epoch 时间字符串解析为 UTC；失败返回 None。"""
    if not value:
        return None
    candidate = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        try:
            return datetime.fromtimestamp(float(candidate), tz=timezone.utc)
        except (ValueError, OSError, OverflowError):
            for fmt in ("%Y-%m-%d %H:%M:%S.%f %z", "%Y-%m-%d %H:%M:%S %z", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
                try:
                    parsed = datetime.strptime(candidate, fmt)
                    break
                except ValueError:
                    continue
            else:
                return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _checksum_compare(remote: RawFile, stage: RawFile, remote_name: str, stage_repo: StageRepository) -> bool | None:
    """返回 checksum 是否匹配；None 表示无法验证，绝不臆造校验和相等。"""
    remote_checksum = (remote.checksum or "").strip().lower()
    remote_algorithm = (remote.checksum_algorithm or "").strip().lower().replace("-", "")
    if not remote_checksum or not remote_algorithm:
        return None

    if remote_algorithm in {"sha1", "sha"}:
        content = stage_repo.read_bytes(remote_name)
        stage_checksum = hashlib.sha1(content).hexdigest().lower()
        return stage_checksum == remote_checksum

    stage_checksum = (stage.checksum or "").strip().lower()
    stage_algorithm = (stage.checksum_algorithm or "").strip().lower().replace("-", "")
    if stage_checksum and stage_algorithm == remote_algorithm:
        return stage_checksum == remote_checksum
    return None


def _compare(remote: RawFile, stage: RawFile, remote_name: str, stage_repo: StageRepository) -> tuple[FileStatus, str]:
    """按 size → checksum → mtime 顺序比较；无法验证时安全回退。"""
    if remote.size != stage.size:
        return "modified", "size_changed"

    checksum_match = _checksum_compare(remote, stage, remote_name, stage_repo)
    if checksum_match is True:
        return "unchanged", "checksum_match"
    if checksum_match is False:
        return "modified", "checksum_changed"

    remote_mtime = _parse_datetime(remote.last_modified)
    stage_mtime = _parse_datetime(stage.last_modified)
    if remote_mtime is not None and stage_mtime is not None:
        if remote_mtime > stage_mtime:
            return "modified", "mtime_changed"
        return "unchanged", "mtime_not_newer"
    if remote_mtime is not None or stage_mtime is not None:
        return "unchanged", "mtime_not_comparable"
    if remote.last_modified and stage.last_modified and remote.last_modified != stage.last_modified:
        return "modified", "mtime_changed"
    return "unchanged", "no_difference_detected"


class SyncUseCase:
    """协调远端（Box）与 Snowflake Stage 的元数据比对与同步控制。

    - `scan_changes`：列出远端 + Stage 元数据；分类 added / modified / unchanged；不写入。
    - `sync_files`：上传指定远端文件到 Stage；逐文件报告失败；不删除。
    """

    def __init__(self, remote_repo: RemoteRepository | Any, stage_repo: StageRepository | Any) -> None:
        self.remote_repo = remote_repo
        self.stage_repo = stage_repo

    # 保留旧脚手架命名，兼容既有调用方。
    @property
    def remote_source(self) -> RemoteRepository | Any:
        """返回远端仓储。"""
        return self.remote_repo

    @property
    def local_source(self) -> StageRepository | Any:
        """返回目标 Stage / 本地仓储。"""
        return self.stage_repo

    def scan_changes(self) -> SyncDiff:
        """扫描远端 + Stage 元数据；只读，不写入。"""
        remote_files = self.remote_repo.list_files()
        stage_files = self.stage_repo.list_files()

        remote_by_name = _index_by_name(remote_files, source="remote")
        stage_by_name = _index_by_name(stage_files, source="stage")

        added: list[FileChange] = []
        modified: list[FileChange] = []
        unchanged: list[FileChange] = []
        stage_only: list[StageOnlyFile] = []

        for name in sorted(remote_by_name):
            remote = remote_by_name[name]
            stage = stage_by_name.get(name)
            if stage is None:
                added.append(FileChange(name=name, remote=remote, stage=None, status="added", reason="not_in_stage"))
                continue
            status, reason = _compare(remote, stage, name, self.stage_repo)
            change = FileChange(name=name, remote=remote, stage=stage, status=status, reason=reason)
            if status == "modified":
                modified.append(change)
            else:
                unchanged.append(change)

        for name in sorted(stage_by_name):
            if name not in remote_by_name:
                stage_only.append(StageOnlyFile(name=name, stage=stage_by_name[name]))

        return SyncDiff(added=added, modified=modified, unchanged=unchanged, stage_only=stage_only)

    def diff(self) -> SyncDiff:
        """兼容旧名称：等同于 `scan_changes`。"""
        return self.scan_changes()

    def sync_files(self, names: list[str] | set[str] | tuple[str, ...] | None = None) -> SyncResult:
        """上传选中的远端文件；`names=None` 时重新扫描并同步 added + modified。"""
        if names is None:
            selected_names = self.scan_changes().changed_names
        else:
            selected_names = sorted({_safe_remote_name(str(name)) for name in names})

        synced: list[str] = []
        failed: list[SyncFailure] = []
        for name in selected_names:
            try:
                data = self.remote_repo.read_bytes(name)
                self.stage_repo.upload_bytes(name, data)
            except Exception as exc:  # 逐文件错误返回，绝不静默吞掉。
                failed.append(SyncFailure(name=name, error_type=type(exc).__name__, message=str(exc)))
            else:
                synced.append(name)
        return SyncResult(synced=synced, failed=failed)

    def sync_changed(self) -> tuple[SyncDiff, SyncResult]:
        """扫描并同步当前新增/修改；返回同步前 diff + 同步结果。"""
        scan = self.scan_changes()
        result = self.sync_files(scan.changed_names)
        return scan, result


def _index_by_name(files: list[RawFile], *, source: str) -> dict[str, RawFile]:
    """按规范化相对路径建立索引；重复或空名称视为错误。"""
    indexed: dict[str, RawFile] = {}
    for file in files:
        name = _name(file.name)
        if not name:
            raise SourceError(f"empty file name in {source} metadata")
        if name in indexed:
            raise SourceError(f"duplicate {source} file name {name!r}")
        indexed[name] = RawFile(
            name=name,
            size=int(file.size or 0),
            last_modified=file.last_modified or "",
            checksum=file.checksum or "",
            checksum_algorithm=file.checksum_algorithm or "",
        )
    return indexed
