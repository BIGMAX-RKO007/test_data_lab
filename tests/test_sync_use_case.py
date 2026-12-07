"""Application SyncUseCase tests: metadata diff + confirmed sync; no network."""

from __future__ import annotations

import hashlib

from test_data_lab.application import SyncUseCase
from test_data_lab.model import RawFile


class FakeRemoteRepo:
    def __init__(self, files: list[RawFile], contents: dict[str, bytes]) -> None:
        self.files = files
        self.contents = contents
        self.read_names: list[str] = []

    def list_files(self) -> list[RawFile]:
        return list(self.files)

    def read_bytes(self, name: str) -> bytes:
        self.read_names.append(name)
        return self.contents[name]


class FakeStageRepo:
    def __init__(self, files: list[RawFile], contents: dict[str, bytes] | None = None) -> None:
        self.files = files
        self.contents = contents or {}
        self.uploaded: dict[str, bytes] = {}
        self.attempted: list[str] = []

    def list_files(self) -> list[RawFile]:
        return list(self.files)

    def read_bytes(self, name: str) -> bytes:
        return self.contents[name]

    def upload_bytes(self, name: str, data: bytes) -> None:
        self.attempted.append(name)
        self.uploaded[name] = data


def test_scan_changes_classifies_added_modified_unchanged_and_stage_only():
    remote = FakeRemoteRepo(
        files=[
            RawFile(name="added.csv", size=1),
            RawFile(name="modified.csv", size=99),
            RawFile(name="unchanged.csv", size=3),
        ],
        contents={"added.csv": b"a", "modified.csv": b"x", "unchanged.csv": b"xyz"},
    )
    stage = FakeStageRepo(
        files=[
            RawFile(name="modified.csv", size=3),
            RawFile(name="unchanged.csv", size=3, last_modified=""),
            RawFile(name="stage-only.csv", size=5),
        ],
    )
    # No checksum/mtime on both sides + same size => unchanged unless remote checksum verifies difference.
    diff = SyncUseCase(remote, stage).scan_changes()

    assert [f.name for f in diff.added] == ["added.csv"]
    # `modified.csv` size differs here; verify exactly.
    assert [f.name for f in diff.modified] == ["modified.csv"]
    assert [f.name for f in diff.unchanged] == ["unchanged.csv"]
    assert [f.name for f in diff.stage_only] == ["stage-only.csv"]
    assert diff.changed_names == ["added.csv", "modified.csv"]


def test_sha1_checksum_detects_same_size_modification():
    remote_content = b"same-length-A"
    stage_content = b"same-length-B"
    assert len(remote_content) == len(stage_content)
    name = "test_data.csv"
    remote = FakeRemoteRepo(
        files=[
            RawFile(
                name=name,
                size=len(remote_content),
                checksum=hashlib.sha1(remote_content).hexdigest(),
                checksum_algorithm="sha1",
            )
        ],
        contents={name: remote_content},
    )
    stage = FakeStageRepo(files=[RawFile(name=name, size=len(stage_content))], contents={name: stage_content})
    diff = SyncUseCase(remote, stage).scan_changes()
    assert [f.name for f in diff.modified] == [name]
    assert diff.modified[0].reason == "checksum_changed"


def test_sha1_checksum_confirms_unchanged_content():
    content = b"same-length-A"
    name = "test_data.csv"
    remote = FakeRemoteRepo(
        files=[
            RawFile(
                name=name,
                size=len(content),
                checksum=hashlib.sha1(content).hexdigest(),
                checksum_algorithm="sha1",
            )
        ],
        contents={name: content},
    )
    stage = FakeStageRepo(files=[RawFile(name=name, size=len(content))], contents={name: content})
    diff = SyncUseCase(remote, stage).scan_changes()
    assert [f.name for f in diff.unchanged] == [name]
    assert diff.unchanged[0].reason == "checksum_match"


def test_sync_files_uploads_only_selected_changed_names():
    remote = FakeRemoteRepo(
        files=[
            RawFile(name="a", size=1),
            RawFile(name="b", size=1),
            RawFile(name="c", size=1),
        ],
        contents={"a": b"A", "b": b"B", "c": b"C"},
    )
    stage = FakeStageRepo(files=[])
    result = SyncUseCase(remote, stage).sync_files(["a", "c"])

    assert result.synced == ["a", "c"]
    assert result.failed == []
    assert stage.attempted == ["a", "c"]
    assert stage.uploaded == {"a": b"A", "c": b"C"}
    assert remote.read_names == ["a", "c"]


def test_sync_changed_syncs_added_and_modified_not_unchanged_or_stage_only():
    changed_remote = b"new"
    remote = FakeRemoteRepo(
        files=[
            RawFile(name="added", size=1),
            RawFile(name="modified", size=4),
            RawFile(name="unchanged", size=1),
        ],
        contents={"added": b"A", "modified": changed_remote, "unchanged": b"U"},
    )
    stage = FakeStageRepo(
        files=[
            RawFile(name="modified", size=1),
            RawFile(name="unchanged", size=1),
            RawFile(name="stage-only", size=1),
        ]
    )
    _, result = SyncUseCase(remote, stage).sync_changed()

    assert result.synced == ["added", "modified"]
    assert result.failed == []
    assert stage.attempted == ["added", "modified"]
    assert "unchanged" not in stage.attempted
    assert "stage-only" not in stage.attempted


def test_per_file_failures_are_reported_and_other_files_continue(monkeypatch):
    remote = FakeRemoteRepo(
        files=[RawFile(name="a"), RawFile(name="b")],
        contents={"a": b"A", "b": b"B"},
    )
    stage = FakeStageRepo(files=[])

    def flaky_upload(name: str, data: bytes) -> None:
        stage.attempted.append(name)
        if name == "a":
            raise RuntimeError("boom")
        stage.uploaded[name] = data

    monkeypatch.setattr(stage, "upload_bytes", flaky_upload)
    result = SyncUseCase(remote, stage).sync_files(["a", "b"])

    assert result.synced == ["b"]
    assert len(result.failed) == 1
    assert result.failed[0].name == "a"
    assert result.failed[0].error_type == "RuntimeError"
    assert result.failed[0].message == "boom"
    assert stage.attempted == ["a", "b"]
    assert stage.uploaded == {"b": b"B"}
