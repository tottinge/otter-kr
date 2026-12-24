"""Source-identified snapshots for one exact tracked working-tree function."""

from otter_kr.git_files import GitCliFileSource, GitRepository
from otter_kr.python_function_profile import (
    FUNCTION_PROFILE_CONTRACT_VERSION,
    FunctionTarget,
    profile_python_source,
)
from otter_kr.python_source import PythonSource


class SnapshotSourceError(RuntimeError):
    """Requested source cannot be admitted as a tracked regular file."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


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
    source = PythonSource(target.path, content)
    return {
        "language": "python",
        "measurement_contract_version": FUNCTION_PROFILE_CONTRACT_VERSION,
        "source": {
            "kind": "working_tree",
            "repository_root": str(repository.root),
            **source.identity(),
        },
        "profile": profile_python_source(source, target.qualified_name),
    }
