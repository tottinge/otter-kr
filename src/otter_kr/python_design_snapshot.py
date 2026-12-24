"""Source-identified function snapshots from working-tree or committed bytes."""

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
)
from otter_kr.python_source import PythonSource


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
    path = repository.root / target.path
    if path not in GitCliFileSource().python_files(repository.root):
        raise SnapshotSourceError("untracked_source", "Snapshot source must be tracked by Git.")
    try:
        if path.resolve() != path or not path.is_file():
            raise OSError("Expected a regular tracked file.")
        content = path.read_bytes()
    except OSError as error:
        raise SnapshotSourceError(
            "source_unavailable", "Could not read a regular tracked source file."
        ) from error
    return _source_snapshot(
        repository,
        PythonSource(target.path, content),
        target.qualified_name,
        {"kind": "working_tree"},
    )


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
        "source": {
            "repository_root": str(repository.root),
            **provenance,
            **source.identity(),
        },
        "profile": profile_python_source(source, qualified_name),
    }
