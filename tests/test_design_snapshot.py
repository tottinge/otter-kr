import asyncio
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def snapshot(query: dict) -> dict:
    async def invoke() -> dict:
        async with Client(create_server()) as client:
            return (await client.call_tool("python_design_snapshot", query)).data

    return asyncio.run(invoke())


def test_working_tree_snapshot_identifies_the_measured_source(tmp_path: Path) -> None:
    write_python(tmp_path, "pricing.py", "def price(amount: int):\n    return amount\n")
    git_repository(tmp_path, "pricing.py")
    query = {
        "repository_root": str(tmp_path),
        "path": "pricing.py",
        "qualified_name": "price",
    }

    report = snapshot(query)

    assert report["schema_version"] == "1"
    assert report["status"] == "ok", report
    assert report["operation"] == "python.design_snapshot"
    assert report["query"] == query
    data = report["data"]
    assert data["language"] == "python"
    assert data["measurement_contract_version"] == "1"
    assert data["source"] == {
        "kind": "working_tree",
        "repository_root": str(tmp_path.resolve()),
        "path": "pricing.py",
        "byte_count": 42,
        "content_sha256": "96dedb60584425b3cd517855320815874f68c65be6de9a3def237d4c3c94d13b",
    }
    profile = data["profile"]
    assert profile["match_status"] == "found"
    assert profile["function"] == {
        "path": "pricing.py",
        "qualified_name": "price",
        "kind": "function",
        "line": 1,
        "column": 0,
        "end_line": 2,
    }
    assert profile["structural_complexity"] == {
        "operands": {"count": 1},
        "operations": {"count": 0},
        "paths": {"count": 1},
    }
    assert profile["primitive_density"] == {
        "primitive_count": 1,
        "specialized_count": 0,
        "total_count": 1,
        "primitive_ratio": 1.0,
    }


@pytest.mark.parametrize("revision", ["HEAD", "does-not-exist"])
def test_revision_snapshots_remain_closed(tmp_path: Path, revision: str) -> None:
    query = {
        "repository_root": str(tmp_path),
        "path": "pricing.py",
        "qualified_name": "price",
        "revision": revision,
    }

    report = snapshot(query)

    assert report["status"] == "rejected"
    assert report["query"] == query
    assert report["error"]["code"] == "not_implemented"
    assert "data" not in report


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("repository_root", "relative/repo"),
        ("path", "../pricing.py"),
        ("path", "/absolute/pricing.py"),
        ("path", "pricing.txt"),
        ("qualified_name", "not a name"),
        ("revision", ""),
        ("revision", "   "),
    ],
)
def test_malformed_snapshot_selector_is_invalid(tmp_path: Path, field: str, value: str) -> None:
    query = {
        "repository_root": str(tmp_path),
        "path": "pricing.py",
        "qualified_name": "Pricing.price",
        field: value,
    }

    report = snapshot(query)

    assert report["status"] == "rejected"
    assert report["operation"] == "python.design_snapshot"
    assert report["query"] == query
    assert report["error"]["code"] == "invalid_query"
    assert report["error"]["message"]
    assert "data" not in report


def test_snapshot_contract_is_discoverable_without_changing_the_compatibility_router() -> None:
    async def inspect() -> tuple[object, object]:
        async with Client(create_server()) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            return tools["python_design_snapshot"], tools["research"]

    tool, router = asyncio.run(inspect())

    assert tool.inputSchema["required"] == ["repository_root", "path", "qualified_name"]
    assert set(tool.inputSchema["properties"]) == {
        "repository_root",
        "path",
        "qualified_name",
        "revision",
    }
    assert tool.inputSchema["properties"]["revision"]["default"] is None
    assert tool.annotations.readOnlyHint is True
    assert tool.annotations.idempotentHint is True
    assert tool.annotations.openWorldHint is False
    assert "python.design_snapshot" not in router.inputSchema["properties"]["operation"]["enum"]


def test_revision_snapshot_does_not_read_target_source(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "pricing.py"
    target.write_text('raise AssertionError("target must never execute")\n')
    original_open = Path.open

    def guard_source_read(path, *args, **kwargs):
        if path == target:
            pytest.fail("Closed snapshot must not open target source")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard_source_read)

    report = snapshot(
        {
            "repository_root": str(tmp_path),
            "path": "pricing.py",
            "qualified_name": "price",
            "revision": "HEAD",
        }
    )

    assert report["error"]["code"] == "not_implemented"


def test_working_tree_edits_change_snapshot_identity_and_measurements(tmp_path: Path) -> None:
    write_python(tmp_path, "pricing.py", "def price(amount: int):\n    return amount\n")
    git_repository(tmp_path, "pricing.py")
    query = {"repository_root": str(tmp_path), "path": "pricing.py", "qualified_name": "price"}
    before = snapshot(query)["data"]

    write_python(
        tmp_path,
        "pricing.py",
        "def price(amount: int):\n    if amount < 0:\n        return 0\n    return amount\n",
    )
    after = snapshot(query)["data"]

    assert before["source"]["content_sha256"] != after["source"]["content_sha256"]
    assert before["profile"]["structural_complexity"]["paths"] == {"count": 1}
    assert after["profile"]["structural_complexity"]["paths"] == {"count": 2}
    assert snapshot(query)["data"] == after


def test_source_identity_and_profile_use_one_capture(tmp_path: Path, monkeypatch) -> None:
    write_python(tmp_path, "pricing.py", "def price(amount: int):\n    return amount\n")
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

    report = snapshot(
        {
            "repository_root": str(tmp_path),
            "path": "pricing.py",
            "qualified_name": "price",
        }
    )

    assert report["status"] == "ok", report
    assert reads == [target]
    assert report["data"]["source"]["content_sha256"] == (
        "96dedb60584425b3cd517855320815874f68c65be6de9a3def237d4c3c94d13b"
    )
    assert report["data"]["profile"]["match_status"] == "found"
    assert report["data"]["profile"]["function"]["qualified_name"] == "price"


@pytest.mark.parametrize(
    ("source", "qualified_name", "status", "warning_code"),
    [
        (b"def other(): pass\n", "price", "not_found", None),
        (b"def price(): pass\ndef price(): pass\n", "price", "ambiguous", None),
        (b"def price(:\n", "price", "unavailable", "invalid_python"),
        (b"\xff\n", "price", "unavailable", "unreadable_file"),
    ],
)
def test_snapshot_preserves_target_and_parse_diagnostics(
    tmp_path: Path, source: bytes, qualified_name: str, status: str, warning_code: str | None
) -> None:
    (tmp_path / "pricing.py").write_bytes(source)
    git_repository(tmp_path, "pricing.py")

    report = snapshot(
        {
            "repository_root": str(tmp_path),
            "path": "pricing.py",
            "qualified_name": qualified_name,
        }
    )

    assert report["status"] == "ok", report
    data = report["data"]
    assert data["source"]["byte_count"] == len(source)
    assert data["profile"]["match_status"] == status
    assert "structural_complexity" not in data["profile"]
    if warning_code:
        assert data["profile"]["warnings"][0]["code"] == warning_code
    else:
        assert data["profile"]["warnings"] == []


def test_snapshot_keeps_unsupported_measure_separate_from_available_counts(tmp_path: Path) -> None:
    write_python(
        tmp_path, "pricing.py", "def price(amount: int):\n    while amount:\n        amount -= 1\n"
    )
    git_repository(tmp_path, "pricing.py")

    report = snapshot(
        {
            "repository_root": str(tmp_path),
            "path": "pricing.py",
            "qualified_name": "price",
        }
    )

    measures = report["data"]["profile"]["structural_complexity"]
    assert measures["operands"]["count"] == 2
    assert measures["paths"] == {"count": 2}
    assert "diagnostic" in measures["operations"]
    assert "count" not in measures["operations"]


def test_snapshot_rejects_untracked_source(tmp_path: Path) -> None:
    write_python(tmp_path, "tracked.py", "def existing(): pass\n")
    write_python(tmp_path, "pricing.py", "def price(): pass\n")
    git_repository(tmp_path, "tracked.py")

    report = snapshot(
        {
            "repository_root": str(tmp_path),
            "path": "pricing.py",
            "qualified_name": "price",
        }
    )

    assert report["status"] == "rejected"
    assert report["error"]["code"] == "untracked_source"
    assert "data" not in report


@pytest.mark.parametrize("unavailable", ["deleted", "symlink", "unreadable"])
def test_snapshot_rejects_unavailable_tracked_source(
    tmp_path: Path, unavailable: str, monkeypatch
) -> None:
    write_python(tmp_path, "pricing.py", "def price(): pass\n")
    git_repository(tmp_path, "pricing.py")
    target = tmp_path / "pricing.py"
    if unavailable in {"deleted", "symlink"}:
        target.unlink()
    if unavailable == "symlink":
        write_python(tmp_path, "other.py", "def price(): pass\n")
        target.symlink_to(tmp_path / "other.py")
    if unavailable == "unreadable":
        original_read = Path.read_bytes

        def deny_target_read(path):
            if path == target:
                raise PermissionError("fixture denies reading target")
            return original_read(path)

        monkeypatch.setattr(Path, "read_bytes", deny_target_read)

    report = snapshot(
        {
            "repository_root": str(tmp_path),
            "path": "pricing.py",
            "qualified_name": "price",
        }
    )

    assert report["status"] == "rejected"
    assert report["error"]["code"] == "source_unavailable"
    assert "data" not in report


def test_working_tree_snapshot_never_executes_source(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "pricing.py",
        'raise AssertionError("must not execute")\ndef price(amount: int):\n    return amount\n',
    )
    git_repository(tmp_path, "pricing.py")

    report = snapshot(
        {
            "repository_root": str(tmp_path),
            "path": "pricing.py",
            "qualified_name": "price",
        }
    )

    assert report["status"] == "ok", report
    assert report["data"]["profile"]["match_status"] == "found"
    assert report["data"]["profile"]["function"]["line"] == 2
