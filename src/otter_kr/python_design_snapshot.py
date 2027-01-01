"""Source-identified function snapshots from working-tree or committed bytes."""

from collections.abc import Callable, Collection
from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path

from otter_kr.git_files import (
    CommittedFileUnavailable,
    GitCliFileSource,
    GitCommitSource,
    GitRepository,
    InvalidGitRevision,
)
from otter_kr.python_function_profile import (
    FUNCTION_PROFILE_CONTRACT_VERSION,
    FunctionTarget,
    profile_python_source,
    profile_python_source_functions,
)
from otter_kr.python_source import PythonSource
from otter_kr.python_sources import tracked_python_files

MAX_SNAPSHOT_TARGETS = 16


@dataclass(frozen=True, slots=True)
class SnapshotSelection:
    targets: tuple[FunctionTarget, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "targets", tuple(self.targets))
        if not 1 <= len(self.targets) <= MAX_SNAPSHOT_TARGETS:
            raise ValueError(f"Select 1–{MAX_SNAPSHOT_TARGETS} exact function targets.")
        if len(set(self.targets)) != len(self.targets):
            raise ValueError("Snapshot targets must be distinct.")


@dataclass(frozen=True, slots=True)
class SnapshotSource:
    source: PythonSource
    repository_root: Path
    provenance: dict[str, str]

    def metadata(self) -> dict[str, object]:
        return {
            "repository_root": str(self.repository_root),
            **self.provenance,
            **self.source.identity().to_dict(),
        }

    def snapshot(self, qualified_name: str) -> dict[str, object]:
        return {
            "language": "python",
            "measurement_contract_version": FUNCTION_PROFILE_CONTRACT_VERSION,
            "source": self.metadata(),
            "profile": profile_python_source(self.source, qualified_name),
        }


class SnapshotSourceError(RuntimeError):
    """Requested snapshot source cannot be resolved or captured."""

    def __init__(self, code: str, message: str, *, source: dict[str, str] | None = None) -> None:
        self.code = code
        self.source = source
        super().__init__(message)

    def to_dict(self) -> dict[str, object]:
        error: dict[str, object] = {"code": self.code, "message": str(self)}
        if self.source is not None:
            error["source"] = self.source
        return error


@dataclass(frozen=True, slots=True)
class SnapshotState:
    """A requested source state that binds one reader for either capture shape."""

    revision: str | None = None

    def __post_init__(self) -> None:
        if self.revision is not None and not self.revision.strip():
            raise ValueError("revision must be non-empty when supplied.")

    def snapshot_function(
        self, repository: GitRepository, target: FunctionTarget
    ) -> dict[str, object]:
        capture = self.bind(repository)
        return capture(target.path).snapshot(target.qualified_name)

    def snapshot_functions(
        self, repository: GitRepository, selection: SnapshotSelection
    ) -> dict[str, object]:
        return _snapshot_selection(selection, self.bind(repository))

    def bind(self, repository: GitRepository) -> Callable[[str], SnapshotSource]:
        if self.revision is None:
            tracked = set(tracked_python_files(repository.root))
            return partial(_working_tree_snapshot, repository, tracked=tracked)
        commit = _resolve_snapshot_commit(repository, self.revision)
        return partial(_committed_snapshot, commit)


def _working_tree_snapshot(
    repository: GitRepository, path: str, *, tracked: Collection[Path]
) -> SnapshotSource:
    return SnapshotSource(
        _working_tree_source(repository, path, tracked), repository.root, {"kind": "working_tree"}
    )


def _working_tree_source(
    repository: GitRepository, relative_path: str, tracked_paths: Collection[Path]
) -> PythonSource:
    path = repository.root / relative_path
    if path not in tracked_paths:
        raise SnapshotSourceError("untracked_source", "Snapshot source must be tracked by Git.")
    try:
        if path.resolve() != path or not path.is_file():
            raise OSError("Expected a regular tracked file.")
        source = PythonSource.read(path, relative_path=relative_path)
    except OSError as error:
        raise SnapshotSourceError(
            "source_unavailable", "Could not read a regular tracked source file."
        ) from error
    return source


def _resolve_snapshot_commit(repository: GitRepository, revision: str) -> GitCommitSource:
    try:
        return GitCliFileSource().resolve_commit(repository.root, revision)
    except InvalidGitRevision as error:
        raise SnapshotSourceError("invalid_revision", str(error)) from error


def _committed_snapshot(commit: GitCommitSource, path: str) -> SnapshotSource:
    try:
        committed = commit.file(path)
    except CommittedFileUnavailable as error:
        raise SnapshotSourceError(
            "source_unavailable",
            str(error),
            source={
                "kind": "commit",
                "repository_root": str(commit.repository),
                "commit_sha": error.commit_sha,
                "path": error.path,
            },
        ) from error
    return SnapshotSource(
        PythonSource(committed.path, committed.content),
        commit.repository,
        {"kind": "commit", "commit_sha": committed.commit_sha, "blob_oid": committed.blob_oid},
    )


def _snapshot_selection(
    selection: SnapshotSelection, capture: Callable[[str], SnapshotSource]
) -> dict[str, object]:
    targets = selection.targets
    groups: dict[str, list[FunctionTarget]] = {}
    for target in targets:
        groups.setdefault(target.path, []).append(target)
    by_target = {}
    for path, group in groups.items():
        try:
            captured = capture(path)
        except SnapshotSourceError as error:
            for target in group:
                by_target[target] = {
                    "target": asdict(target),
                    "status": "rejected",
                    "error": error.to_dict(),
                }
        else:
            identity = captured.metadata()
            profiles = profile_python_source_functions(
                captured.source, [t.qualified_name for t in group]
            )
            for target, profile in zip(group, profiles, strict=True):
                by_target[target] = {
                    "target": asdict(target),
                    "status": "ok",
                    "source": identity,
                    "profile": profile,
                }
    rows = [by_target[target] for target in targets]
    return {
        "language": "python",
        "measurement_contract_version": FUNCTION_PROFILE_CONTRACT_VERSION,
        "coverage": {
            "requested_targets": len(targets),
            "captured_targets": sum(row["status"] == "ok" for row in rows),
            "profiled_targets": sum(
                row["status"] == "ok" and row["profile"]["match_status"] == "found" for row in rows
            ),
        },
        "snapshots": rows,
    }
