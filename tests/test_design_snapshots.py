import asyncio
import subprocess
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.git_files import GitCommitSource
from otter_kr.python_design_snapshot import SnapshotSelection
from otter_kr.python_function_profile import FunctionTarget
from otter_kr.python_source import PythonSource
from otter_kr.server import create_server
from tests.support import git_commit, git_repository, write_python


def snapshots(query: dict) -> dict:
    async def invoke() -> dict:
        async with Client(create_server()) as client:
            return (await client.call_tool("python_design_snapshots", query)).data

    return asyncio.run(invoke())


def test_snapshot_batch_keeps_scope_order_and_unavailable_targets(tmp_path: Path) -> None:
    write_python(tmp_path, "pricing.py", "def price(amount: int):\n    return amount\n")
    git_repository(tmp_path, "pricing.py")
    targets = [
        {"path": "pricing.py", "qualified_name": "missing"},
        {"path": "absent.py", "qualified_name": "caller"},
        {"path": "pricing.py", "qualified_name": "price"},
    ]
    query = {"repository_root": str(tmp_path), "targets": targets}

    report = snapshots(query)

    assert report["status"] == "ok", report
    assert report["operation"] == "python.design_snapshots"
    assert report["query"] == query
    data = report["data"]
    assert data["language"] == "python"
    assert data["measurement_contract_version"] == "1"
    assert data["coverage"] == {
        "requested_targets": 3,
        "captured_targets": 2,
        "profiled_targets": 1,
    }
    rows = data["snapshots"]
    assert [row["target"] for row in rows] == targets
    assert rows[0]["status"] == "ok"
    assert rows[0]["profile"]["match_status"] == "not_found"
    assert rows[1]["status"] == "rejected"
    assert rows[1]["error"]["code"] == "untracked_source"
    assert "profile" not in rows[1]
    assert rows[2]["status"] == "ok"
    assert rows[2]["profile"]["match_status"] == "found"
    assert rows[2]["profile"]["structural_complexity"]["paths"] == {"count": 1}
    assert rows[0]["source"] == rows[2]["source"]


def test_functions_from_one_file_share_one_capture(tmp_path: Path, monkeypatch) -> None:
    write_python(
        tmp_path,
        "pricing.py",
        "def price():\n    return 1\n\ndef caller():\n    return price()\n",
    )
    git_repository(tmp_path, "pricing.py")
    target = tmp_path / "pricing.py"
    original_read = Path.read_bytes
    reads = []

    def read_then_edit(path):
        content = original_read(path)
        if path == target:
            reads.append(path)
            path.write_text("def unrelated(): pass\n")
        return content

    monkeypatch.setattr(Path, "read_bytes", read_then_edit)

    report = snapshots(
        {
            "repository_root": str(tmp_path),
            "targets": [
                {"path": "pricing.py", "qualified_name": "price"},
                {"path": "pricing.py", "qualified_name": "caller"},
            ],
        }
    )

    rows = report["data"]["snapshots"]
    assert all(row["profile"]["match_status"] == "found" for row in rows)
    assert rows[0]["source"] == rows[1]["source"]
    assert reads == [target]


def test_duplicate_targets_are_rejected_before_capture(tmp_path: Path, monkeypatch) -> None:
    write_python(tmp_path, "pricing.py", "def price(): pass\n")
    git_repository(tmp_path, "pricing.py")
    target = tmp_path / "pricing.py"
    original_read = Path.read_bytes

    def deny_capture(path):
        if path == target:
            raise AssertionError("Duplicate selection must reject before source capture")
        return original_read(path)

    monkeypatch.setattr(Path, "read_bytes", deny_capture)
    query = {
        "repository_root": str(tmp_path),
        "targets": [
            {"path": "pricing.py", "qualified_name": "price"},
            {"path": "pricing.py", "qualified_name": "price"},
        ],
    }

    report = snapshots(query)

    assert report["status"] == "rejected"
    assert report["query"] == query
    assert report["error"]["code"] == "invalid_query"
    assert "data" not in report


@pytest.mark.parametrize("count", [1, 16])
def test_snapshot_batch_admits_the_declared_bounds(tmp_path: Path, count: int) -> None:
    write_python(
        tmp_path,
        "scoped.py",
        "\n".join(f"def selected_{index}(): return {index}" for index in range(count)),
    )
    git_repository(tmp_path, "scoped.py")
    targets = [
        {"path": "scoped.py", "qualified_name": f"selected_{index}"} for index in range(count)
    ]

    report = snapshots({"repository_root": str(tmp_path), "targets": targets})

    assert report["status"] == "ok", report
    assert [row["target"] for row in report["data"]["snapshots"]] == targets
    assert report["data"]["coverage"] == {
        "requested_targets": count,
        "captured_targets": count,
        "profiled_targets": count,
    }


@pytest.mark.parametrize("count", [0, 17])
def test_snapshot_selection_rejects_out_of_bounds_scope(count: int) -> None:
    targets = tuple(FunctionTarget("scoped.py", f"selected_{index}") for index in range(count))

    with pytest.raises(ValueError, match="Select"):
        SnapshotSelection(targets)


def test_batch_contract_declares_bounds_and_optional_revision() -> None:
    async def inspect() -> object:
        async with Client(create_server()) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            return tools["python_design_snapshots"]

    tool = asyncio.run(inspect())

    assert tool.inputSchema["required"] == ["repository_root", "targets"]
    assert set(tool.inputSchema["properties"]) == {"repository_root", "targets", "revision"}
    assert tool.inputSchema["properties"]["revision"]["default"] is None
    assert tool.inputSchema["properties"]["targets"]["minItems"] == 1
    assert tool.inputSchema["properties"]["targets"]["maxItems"] == 16
    assert tool.annotations.readOnlyHint is True
    assert tool.annotations.idempotentHint is True


def test_all_unavailable_targets_remain_visible(tmp_path: Path) -> None:
    write_python(tmp_path, "tracked.py", "def existing(): pass\n")
    git_repository(tmp_path, "tracked.py")
    targets = [
        {"path": "absent.py", "qualified_name": "owner"},
        {"path": "missing.py", "qualified_name": "caller"},
    ]

    report = snapshots({"repository_root": str(tmp_path), "targets": targets})

    assert report["status"] == "ok", report
    rows = report["data"]["snapshots"]
    assert [row["target"] for row in rows] == targets
    assert all(row["status"] == "rejected" for row in rows)
    assert report["data"]["coverage"] == {
        "requested_targets": 2,
        "captured_targets": 0,
        "profiled_targets": 0,
    }


def test_batch_parses_only_selected_files_once(tmp_path: Path, monkeypatch) -> None:
    write_python(tmp_path, "owner.py", "def owner(): pass\ndef sibling(): pass\n")
    write_python(tmp_path, "caller.py", "def caller(): pass\n")
    write_python(tmp_path, "unselected.py", "def irrelevant(): pass\n")
    git_repository(tmp_path, "owner.py", "caller.py", "unselected.py")
    original_parse = PythonSource.parse
    parsed = []

    def parse_once(source, warnings):
        parsed.append(source.path)
        return original_parse(source, warnings)

    monkeypatch.setattr(PythonSource, "parse", parse_once)

    report = snapshots(
        {
            "repository_root": str(tmp_path),
            "targets": [
                {"path": "owner.py", "qualified_name": "owner"},
                {"path": "caller.py", "qualified_name": "caller"},
                {"path": "owner.py", "qualified_name": "sibling"},
            ],
        }
    )

    assert report["data"]["coverage"]["profiled_targets"] == 3
    assert sorted(parsed) == ["caller.py", "owner.py"]


def test_parse_failure_is_captured_but_not_counted_as_profiled(tmp_path: Path) -> None:
    write_python(tmp_path, "broken.py", "def incomplete(:\n")
    write_python(tmp_path, "owner.py", "def owner(): pass\n")
    git_repository(tmp_path, "broken.py", "owner.py")

    report = snapshots(
        {
            "repository_root": str(tmp_path),
            "targets": [
                {"path": "broken.py", "qualified_name": "incomplete"},
                {"path": "owner.py", "qualified_name": "owner"},
            ],
        }
    )

    data = report["data"]
    assert data["coverage"] == {
        "requested_targets": 2,
        "captured_targets": 2,
        "profiled_targets": 1,
    }
    assert data["snapshots"][0]["profile"]["match_status"] == "unavailable"
    assert data["snapshots"][0]["profile"]["warnings"][0]["code"] == "invalid_python"
    assert "structural_complexity" not in data["snapshots"][0]["profile"]


def test_historical_batch_uses_one_baseline_for_the_explicit_scope(tmp_path: Path) -> None:
    write_python(tmp_path, "owner.py", "def owner(): return 1\ndef sibling(): return 2\n")
    write_python(tmp_path, "caller.py", "def caller(): return 3\n")
    git_repository(tmp_path, "owner.py", "caller.py")
    baseline = git_commit(tmp_path, "baseline")
    (tmp_path / "owner.py").unlink()
    write_python(tmp_path, "caller.py", "def replacement(): pass\n")
    targets = [
        {"path": "owner.py", "qualified_name": "owner"},
        {"path": "absent.py", "qualified_name": "missing"},
        {"path": "caller.py", "qualified_name": "caller"},
        {"path": "owner.py", "qualified_name": "sibling"},
    ]
    query = {"repository_root": str(tmp_path), "targets": targets, "revision": "HEAD"}

    report = snapshots(query)

    assert report["status"] == "ok", report
    assert report["query"] == query
    data = report["data"]
    assert data["coverage"] == {
        "requested_targets": 4,
        "captured_targets": 3,
        "profiled_targets": 3,
    }
    rows = data["snapshots"]
    assert [row["target"] for row in rows] == targets
    assert all(row["source"]["commit_sha"] == baseline for row in rows if row["status"] == "ok")
    assert rows[1]["status"] == "rejected"
    assert rows[1]["error"]["code"] == "source_unavailable"
    assert rows[1]["error"]["source"]["commit_sha"] == baseline
    assert rows[0]["source"] == rows[3]["source"]
    assert not (tmp_path / "owner.py").exists()


def test_historical_batch_resolves_once_even_if_head_moves(tmp_path: Path, monkeypatch) -> None:
    write_python(tmp_path, "owner.py", "def owner(): return 1\n")
    write_python(tmp_path, "caller.py", "def caller(): return 2\n")
    git_repository(tmp_path, "owner.py", "caller.py")
    baseline = git_commit(tmp_path, "baseline")
    write_python(tmp_path, "owner.py", "def new_owner(): pass\n")
    write_python(tmp_path, "caller.py", "def new_caller(): pass\n")
    original_run = subprocess.run
    moved = []

    def resolve_then_move(command, **kwargs):
        result = original_run(command, **kwargs)
        if "rev-parse" in command and "--verify" in command:
            moved.append(git_commit(tmp_path, "moved", "owner.py", "caller.py"))
        return result

    monkeypatch.setattr(subprocess, "run", resolve_then_move)

    report = snapshots(
        {
            "repository_root": str(tmp_path),
            "revision": "HEAD",
            "targets": [
                {"path": "owner.py", "qualified_name": "owner"},
                {"path": "caller.py", "qualified_name": "caller"},
            ],
        }
    )

    assert report["status"] == "ok", report
    assert len(moved) == 1
    assert moved[0] != baseline
    rows = report["data"]["snapshots"]
    assert all(row["source"]["commit_sha"] == baseline for row in rows)
    assert all(row["profile"]["match_status"] == "found" for row in rows)


@pytest.mark.parametrize("revision", ["missing", "HEAD:owner.py", "--help"])
def test_invalid_batch_revision_rejects_the_whole_request(tmp_path: Path, revision: str) -> None:
    write_python(tmp_path, "owner.py", "def owner(): pass\n")
    git_repository(tmp_path, "owner.py")
    git_commit(tmp_path, "baseline")
    query = {
        "repository_root": str(tmp_path),
        "revision": revision,
        "targets": [{"path": "owner.py", "qualified_name": "owner"}],
    }

    report = snapshots(query)

    assert report["status"] == "rejected"
    assert report["query"] == query
    assert report["error"]["code"] == "invalid_revision"
    assert "data" not in report


@pytest.mark.parametrize("revision", ["", "   "])
def test_empty_batch_revision_is_invalid_query(tmp_path: Path, revision: str) -> None:
    report = snapshots(
        {
            "repository_root": str(tmp_path),
            "revision": revision,
            "targets": [{"path": "owner.py", "qualified_name": "owner"}],
        }
    )

    assert report["status"] == "rejected"
    assert report["error"]["code"] == "invalid_query"


def test_unavailable_historical_batch_retains_resolved_commit(tmp_path: Path) -> None:
    write_python(tmp_path, "owner.py", "def owner(): pass\n")
    git_repository(tmp_path, "owner.py")
    baseline = git_commit(tmp_path, "baseline")
    targets = [
        {"path": "absent.py", "qualified_name": "absent"},
        {"path": "missing.py", "qualified_name": "missing"},
    ]

    report = snapshots({"repository_root": str(tmp_path), "targets": targets, "revision": "HEAD"})

    assert report["status"] == "ok", report
    data = report["data"]
    assert data["coverage"] == {
        "requested_targets": 2,
        "captured_targets": 0,
        "profiled_targets": 0,
    }
    assert [row["target"] for row in data["snapshots"]] == targets
    for row in data["snapshots"]:
        assert row["status"] == "rejected"
        assert row["error"]["source"]["commit_sha"] == baseline


def test_historical_batch_reads_and_parses_each_file_once(tmp_path: Path, monkeypatch) -> None:
    write_python(tmp_path, "owner.py", "def owner(): pass\ndef sibling(): pass\n")
    git_repository(tmp_path, "owner.py")
    baseline = git_commit(tmp_path, "baseline")
    original_file = GitCommitSource.file
    original_parse = PythonSource.parse
    files = []
    parsed = []

    def read_file(commit, path):
        files.append((commit.commit_sha, path))
        return original_file(commit, path)

    def parse_source(source, warnings):
        parsed.append(source.path)
        return original_parse(source, warnings)

    monkeypatch.setattr(GitCommitSource, "file", read_file)
    monkeypatch.setattr(PythonSource, "parse", parse_source)

    report = snapshots(
        {
            "repository_root": str(tmp_path),
            "revision": "HEAD",
            "targets": [
                {"path": "owner.py", "qualified_name": "owner"},
                {"path": "owner.py", "qualified_name": "sibling"},
            ],
        }
    )

    assert report["data"]["coverage"]["profiled_targets"] == 2
    assert files == [(baseline, "owner.py")]
    assert parsed == ["owner.py"]


def capture_single_and_batch(query: dict, target: dict) -> tuple[dict, dict]:
    async def capture():
        async with Client(create_server()) as client:
            single = (await client.call_tool("python_design_snapshot", {**query, **target})).data
            batch = (
                await client.call_tool(
                    "python_design_snapshots",
                    {
                        **query,
                        "targets": [target],
                    },
                )
            ).data
            return single, batch

    return asyncio.run(capture())


@pytest.mark.parametrize("revision", [None, "HEAD"])
@pytest.mark.parametrize(
    "source",
    [
        "def selected(): return 1\n",
        "def different(): pass\n",
        "def selected(\n",
    ],
)
def test_single_and_batch_captures_preserve_the_same_evidence(tmp_path: Path, revision, source):
    write_python(tmp_path, "selected.py", source)
    git_repository(tmp_path, "selected.py")
    git_commit(tmp_path, "Capture characterization")
    target = {"path": "selected.py", "qualified_name": "selected"}
    query = {"repository_root": str(tmp_path)}
    if revision is not None:
        query["revision"] = revision

    single, batch = capture_single_and_batch(query, target)

    assert single["status"] == batch["status"] == "ok"
    row = batch["data"]["snapshots"][0]
    assert row["target"] == target
    assert row["status"] == "ok"
    assert single["data"]["source"] == row["source"]
    assert single["data"]["profile"] == row["profile"]
    assert (
        single["data"]["measurement_contract_version"]
        == batch["data"]["measurement_contract_version"]
    )


@pytest.mark.parametrize("revision", [None, "HEAD"])
def test_single_and_batch_capture_keep_unavailable_source_errors(tmp_path: Path, revision):
    write_python(tmp_path, "tracked.py", "def selected(): pass\n")
    git_repository(tmp_path, "tracked.py")
    git_commit(tmp_path, "Capture characterization")
    target = {"path": "absent.py", "qualified_name": "selected"}
    query = {"repository_root": str(tmp_path)}
    if revision is not None:
        query["revision"] = revision

    single, batch = capture_single_and_batch(query, target)

    assert single["status"] == "rejected"
    assert batch["status"] == "ok"
    row = batch["data"]["snapshots"][0]
    assert row["status"] == "rejected"
    assert row["error"] == single["error"]
    assert batch["data"]["coverage"] == {
        "requested_targets": 1,
        "captured_targets": 0,
        "profiled_targets": 0,
    }


@pytest.mark.parametrize("tool", ["python_design_snapshot", "python_design_snapshots"])
def test_invalid_target_precedes_invalid_revision(tmp_path: Path, tool):
    target = {"path": "selected.py", "qualified_name": "selected"}
    selectors = (
        {"path": "../selected.py", "qualified_name": "selected"}
        if tool == "python_design_snapshot"
        else {"targets": [target, target]}
    )

    async def invoke():
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    tool,
                    {
                        "repository_root": str(tmp_path),
                        "revision": " ",
                        **selectors,
                    },
                )
            ).data

    report = asyncio.run(invoke())

    assert report["error"]["code"] == "invalid_query"
    assert report["error"]["message"] == (
        "path must be a repository-relative Python file."
        if tool == "python_design_snapshot"
        else "Snapshot targets must be distinct."
    )
