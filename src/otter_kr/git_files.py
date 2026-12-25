"""Git-backed repository file capabilities."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from os import fsdecode, fsencode
from pathlib import Path
from typing import Protocol


class GitFileSourceError(RuntimeError):
    """A Git file query failed with reproducible command evidence."""

    def __init__(self, command: tuple[str, ...], returncode: int | None, stderr: str) -> None:
        self.command = command
        self.returncode = returncode
        self.stderr = stderr.strip()
        super().__init__(self.stderr or "Git file query failed")


class InvalidGitRepository(ValueError):
    """Git could not discover a working-tree root at the requested path."""


@dataclass(frozen=True, slots=True, init=False)
class GitRepository:
    """The canonical root of a Git working tree discovered from a path."""

    root: Path

    def __init__(self, path: Path) -> None:
        command = ("git", "-C", str(path), "rev-parse", "--show-toplevel")
        try:
            result = subprocess.run(command, check=True, capture_output=True)
        except subprocess.CalledProcessError as error:
            raise InvalidGitRepository(fsdecode(error.stderr).strip()) from error
        except OSError as error:
            raise GitFileSourceError(command, None, str(error)) from error
        object.__setattr__(self, "root", Path(fsdecode(result.stdout).removesuffix("\n")).resolve())


class TrackedFileSource(Protocol):
    def python_files(self, repository: Path) -> list[Path]:
        """Return tracked Python files in deterministic order."""


class InvalidGitRevision(ValueError):
    """A requested revision could not be resolved to an immutable commit."""


class CommittedFileUnavailable(ValueError):
    """An exact path is absent or is not a regular blob at the selected commit."""

    def __init__(self, commit_sha: str, path: str) -> None:
        self.commit_sha = commit_sha
        self.path = path
        super().__init__("No exact regular source file at the selected commit.")


@dataclass(frozen=True, slots=True)
class CommittedFile:
    path: str
    commit_sha: str
    blob_oid: str
    content: bytes


def _git_output(command: tuple[str, ...]) -> bytes:
    try:
        result = subprocess.run(command, check=False, capture_output=True, shell=False)
    except OSError as error:
        raise GitFileSourceError(command, None, str(error)) from error
    if result.returncode != 0:
        raise GitFileSourceError(command, result.returncode, result.stderr.decode(errors="replace"))
    return result.stdout


class GitCliFileSource:
    """Provide tracked files by asking Git directly."""

    def python_files(self, repository: Path) -> list[Path]:
        command = ("git", "-C", str(repository), "ls-files", "--cached", "-z", "--", "*.py")
        return sorted(
            repository / name.decode("utf-8") for name in _git_output(command).split(b"\0") if name
        )

    def committed_file(self, repository: Path, path: str, revision: str) -> CommittedFile:
        """Resolve once, then read one exact regular-file blob without checkout."""
        return self.resolve_commit(repository, revision).file(path)

    def resolve_commit(self, repository: Path, revision: str) -> GitCommitSource:
        """Bind a source reader to the commit resolved from the requested revision."""
        try:
            commit_sha = (
                _git_output(
                    (
                        "git",
                        "-C",
                        str(repository),
                        "rev-parse",
                        "--verify",
                        "--end-of-options",
                        f"{revision}^{{commit}}",
                    )
                )
                .decode("ascii")
                .strip()
            )
        except GitFileSourceError as error:
            if error.returncode is None:
                raise
            raise InvalidGitRevision("Could not resolve revision to a commit.") from error
        return GitCommitSource(repository, commit_sha)


@dataclass(frozen=True, slots=True)
class GitCommitSource:
    repository: Path
    commit_sha: str

    def file(self, path: str) -> CommittedFile:
        """Read one regular blob from this reader's fixed commit."""
        entries = _git_output(
            (
                "git",
                "--literal-pathspecs",
                "-C",
                str(self.repository),
                "ls-tree",
                "-z",
                "--full-tree",
                self.commit_sha,
                "--",
                path,
            )
        ).split(b"\0")
        entries = [entry for entry in entries if entry]
        if len(entries) != 1:
            raise CommittedFileUnavailable(self.commit_sha, path)
        metadata, separator, name = entries[0].partition(b"\t")
        mode, kind, oid = metadata.split()
        if (
            separator != b"\t"
            or name != fsencode(path)
            or mode not in {b"100644", b"100755"}
            or kind != b"blob"
        ):
            raise CommittedFileUnavailable(self.commit_sha, path)
        blob_oid = oid.decode("ascii")
        content = _git_output(("git", "-C", str(self.repository), "cat-file", "blob", blob_oid))
        return CommittedFile(path, self.commit_sha, blob_oid, content)
