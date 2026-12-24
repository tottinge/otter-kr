import subprocess
from pathlib import Path

import pytest

from otter_kr.git_files import CommittedFileUnavailable, GitCliFileSource
from tests.support import git_commit, git_repository, write_python


def test_commit_is_resolved_once_before_a_branch_moves(tmp_path: Path, monkeypatch) -> None:
    write_python(tmp_path, "pricing.py", "baseline = True\n")
    git_repository(tmp_path, "pricing.py")
    baseline = git_commit(tmp_path, "baseline")
    write_python(tmp_path, "pricing.py", "baseline = False\n")
    original_run = subprocess.run
    moved = []

    def move_after_resolution(command, **kwargs):
        result = original_run(command, **kwargs)
        if "rev-parse" in command and "--verify" in command:
            moved.append(git_commit(tmp_path, "next", "pricing.py"))
        return result

    monkeypatch.setattr(subprocess, "run", move_after_resolution)

    source = GitCliFileSource().committed_file(tmp_path, "pricing.py", "HEAD")

    assert moved and moved[0] != baseline
    assert source.commit_sha == baseline
    assert source.content == b"baseline = True\n"
    assert source.path == "pricing.py"
    assert source.blob_oid


def test_committed_paths_are_literal_and_support_nested_names(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/price [v1].py", "baseline = True\n")
    git_repository(tmp_path, "pkg")
    git_commit(tmp_path, "baseline")

    source = GitCliFileSource().committed_file(tmp_path, "pkg/price [v1].py", "HEAD")

    assert source.path == "pkg/price [v1].py"
    assert source.content == b"baseline = True\n"
    with pytest.raises(CommittedFileUnavailable):
        GitCliFileSource().committed_file(tmp_path, "pkg/*.py", "HEAD")


def test_executable_regular_blobs_are_admitted(tmp_path: Path) -> None:
    write_python(tmp_path, "script.py", "baseline = True\n")
    (tmp_path / "script.py").chmod(0o755)
    git_repository(tmp_path, "script.py")
    git_commit(tmp_path, "baseline")

    source = GitCliFileSource().committed_file(tmp_path, "script.py", "HEAD")

    assert source.content == b"baseline = True\n"
