"""Application layer: Box/远端元数据与 Stage 元数据差异比对 + 按需同步。"""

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
    """One remote-vs-stage metadata comparison result."""

    name: str
    remote: RawFile
    stage: RawFile | None
    status: FileStatus
    reason: str = ""


@dataclass(frozen=True)
class StageOnlyFile:
    """File present in Stage but not in remote. No deletion is performed."""

    name: str
    stage: RawFile


@dataclass(frozen=True)
class SyncDiff:
    """Management view: added / modified / unchanged + stage-only; no remote deletion."""

    added: list[FileChange] = field(default_factory=list)
    modified: list[FileChange] = field(default_factory=list)
    unchanged: list[FileChange] = field(default_factory=list)
    stage_only: list[StageOnlyFile] = field(default_factory=list)

    @property
    def changed(self) -> list[FileChange]:
        return [*self.added, *self.modified]

    @property
    def changed_names(self) -> list[str]:
        return sorted(change.name for change in self.changed)

    @property
    def remote_count(self) -> int:
        return len(self.added) + len(self.modified) + len(self.unchanged)

    @property
    def stage_count(self) -> int:
        return len(self.modified) + len(self.unchanged) + len(self.stage_only)


    @property
    def changed_count(self) -> int:
        return len(self.changed)


@dataclass(frozen=True)
class SyncFailure:
    name: str
    error_type: str
    message: str


@dataclass(frozen=True)
class SyncResult:
    synced: list[str] = field(default_factory=list)
    failed: list[SyncFailure] = field(default_factory=list)


class RemoteRepository(Protocol):
    """Read remote files + metadata (e.g. Box API); no rendering/parsing."""

    def list_files(self) -> list[RawFile]:
        ...

    def read_bytes(self, name: str) -> bytes:
        ...


class StageRepository(Protocol):
    """Snowflake Stage or local test repository; list/read + upload."""

    def list_files(self) -> list[RawFile]:
        ...

    def read_bytes(self, name: str) -> bytes:
        ...

    def upload_bytes(self, name: str, data: bytes) -> None:
        ...


def _name(name: str) -> str:
    """Match relative names without depending on OS separators."""
    normalized = name.replace("\\", "/").strip()
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.lstrip("/")


def _safe_remote_name(name: str) -> str:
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
    """Return checksum match when both sides share a verifiable checksum; None means not verifiable."""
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
    """Compare metadata in priority order; never invent checksum equality."""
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

    - `scan_changes`: list remote + stage metadata; classify added/modified/unchanged; no writes.
    - `sync_files`: upload named remote files to Stage; per-file failures are reported; no deletion.
    """

    def __init__(self, remote_repo: RemoteRepository | Any, stage_repo: StageRepository | Any) -> None:
        self.remote_repo = remote_repo
        self.stage_repo = stage_repo

    # Backwards-compatible constructor names from the initial scaffold.
    @property
    def remote_source(self) -> RemoteRepository | Any:
        return self.remote_repo

    @property
    def local_source(self) -> StageRepository | Any:
        return self.stage_repo

    def scan_changes(self) -> SyncDiff:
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
        """Backwards-compatible alias for scan_changes."""
        return self.scan_changes()

    def sync_files(self, names: list[str] | set[str] | tuple[str, ...] | None = None) -> SyncResult:
        """Upload selected remote files; if names is None, rescan and sync added+modified."""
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
            except Exception as exc:  # Per-file errors are returned, never silently swallowed.
                failed.append(SyncFailure(name=name, error_type=type(exc).__name__, message=str(exc)))
            else:
                synced.append(name)
        return SyncResult(synced=synced, failed=failed)

    def sync_changed(self) -> tuple[SyncDiff, SyncResult]:
        """Scan, sync currently added/modified files, return pre-sync diff + result."""
        scan = self.scan_changes()
        result = self.sync_files(scan.changed_names)
        return scan, result


def _index_by_name(files: list[RawFile], *, source: str) -> dict[str, RawFile]:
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
