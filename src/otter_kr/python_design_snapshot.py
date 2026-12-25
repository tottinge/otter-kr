"""Source-identified function snapshots from working-tree or committed bytes."""

from collections.abc import Collection
from dataclasses import asdict, dataclass
from pathlib import Path

from otter_kr.git_files import (
    CommittedFileUnavailable,
    GitCliFileSource,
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


class SnapshotSourceError(RuntimeError):
    """Requested source cannot be admitted as a tracked regular file."""

    def __init__(self, code: str, message: str, *, source: dict[str, str] | None = None) -> None:
        self.code = code
        self.source = source
        super().__init__(message)

    def to_dict(self) -> dict[str, object]:
        error: dict[str, object] = {"code": self.code, "message": str(self)}
        if self.source is not None:
            error["source"] = self.source
        return error


def snapshot_python_function(
    repository: GitRepository, target: FunctionTarget
) -> dict[str, object]:
    source = _working_tree_source(
        repository, target.path, GitCliFileSource().python_files(repository.root)
    )
    return _source_snapshot(repository, source, target.qualified_name, {"kind": "working_tree"})


def _working_tree_source(
    repository: GitRepository, relative_path: str, tracked_paths: Collection[Path]
) -> PythonSource:
    path = repository.root / relative_path
    if path not in tracked_paths:
        raise SnapshotSourceError("untracked_source", "Snapshot source must be tracked by Git.")
    try:
        if path.resolve() != path or not path.is_file():
            raise OSError("Expected a regular tracked file.")
        content = path.read_bytes()
    except OSError as error:
        raise SnapshotSourceError(
            "source_unavailable", "Could not read a regular tracked source file."
        ) from error
    return PythonSource(relative_path, content)


def snapshot_committed_function(
    repository: GitRepository, target: FunctionTarget, *, revision: str
) -> dict[str, object]:
    try:
        committed = GitCliFileSource().committed_file(repository.root, target.path, revision)
    except InvalidGitRevision as error:
        raise SnapshotSourceError("invalid_revision", str(error)) from error
    except CommittedFileUnavailable as error:
        raise SnapshotSourceError(
            "source_unavailable",
            str(error),
            source={
                "kind": "commit",
                "repository_root": str(repository.root),
                "commit_sha": error.commit_sha,
                "path": error.path,
            },
        ) from error
    return _source_snapshot(
        repository,
        PythonSource(committed.path, committed.content),
        target.qualified_name,
        {"kind": "commit", "commit_sha": committed.commit_sha, "blob_oid": committed.blob_oid},
    )


def _source_snapshot(
    repository: GitRepository,
    source: PythonSource,
    qualified_name: str,
    provenance: dict[str, str],
) -> dict[str, object]:
    return {
        "language": "python",
        "measurement_contract_version": FUNCTION_PROFILE_CONTRACT_VERSION,
        "source": _source_metadata(repository, source, provenance),
        "profile": profile_python_source(source, qualified_name),
    }


def _source_metadata(
    repository: GitRepository, source: PythonSource, provenance: dict[str, str]
) -> dict[str, object]:
    return {"repository_root": str(repository.root), **provenance, **source.identity()}


def snapshot_python_functions(
    repository: GitRepository, selection: SnapshotSelection
) -> dict[str, object]:
    targets = selection.targets
    groups: dict[str, list[FunctionTarget]] = {}
    for target in targets:
        groups.setdefault(target.path, []).append(target)
    tracked = set(GitCliFileSource().python_files(repository.root))
    by_target = {}
    for path, group in groups.items():
        try:
            source = _working_tree_source(repository, path, tracked)
        except SnapshotSourceError as error:
            for target in group:
                by_target[target] = {
                    "target": asdict(target),
                    "status": "rejected",
                    "error": error.to_dict(),
                }
        else:
            identity = _source_metadata(repository, source, {"kind": "working_tree"})
            profiles = profile_python_source_functions(source, [t.qualified_name for t in group])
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
