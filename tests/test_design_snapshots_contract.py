"""Batch snapshot validation order and normalized nullable-revision query contracts."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def snapshots(query):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool("python_design_snapshots", query, raise_on_error=False)

    return asyncio.run(call())


@pytest.mark.parametrize(
    "targets",
    [
        [],
        [{"path": "a.py", "qualified_name": "f"}] * 17,
        None,
        [{"path": "../a.py", "qualified_name": "f"}],
    ],
)
def test_design_snapshots_native_targets_validate_before_relative_root(targets, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid batch snapshot targets reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    result = snapshots({"repository_root": "relative/repo", "targets": targets, "revision": " "})
    assert result.is_error
    assert result.data is None


@pytest.mark.parametrize(
    "root,duplicate,message",
    [
        ("relative/repo", True, "repository_root must be an absolute path."),
        ("/unused", True, "Snapshot targets must be distinct."),
        ("/unused", False, "revision must be non-empty when supplied."),
    ],
)
def test_design_snapshots_admits_root_then_selection_then_state(
    root, duplicate, message, monkeypatch
):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid batch snapshot selection reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    target = {"path": "a.py", "qualified_name": "f"}
    query = {
        "repository_root": root,
        "targets": [target, target] if duplicate else [target],
        "revision": " ",
    }
    response = snapshots(query).data
    assert response == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.design_snapshots",
        "query": query,
        "error": {"code": "invalid_query", "message": message},
    }


def test_design_snapshots_normalizes_targets_and_omits_explicit_null_revision(tmp_path):
    write_python(tmp_path, "a.py", "def f(): return 1\n")
    git_repository(tmp_path, "a.py")
    response = snapshots(
        {
            "repository_root": str(tmp_path),
            "targets": [{"path": "a.py", "qualified_name": "f", "note": "ignored"}],
            "revision": None,
        }
    ).data
    targets = [{"path": "a.py", "qualified_name": "f"}]
    assert response["status"] == "ok"
    assert response["query"] == {"repository_root": str(tmp_path), "targets": targets}
    assert response["data"]["snapshots"][0]["target"] == targets[0]
    assert response["data"]["snapshots"][0]["source"]["kind"] == "working_tree"


def test_design_snapshots_nested_root_keeps_canonical_capture_and_requested_echo(tmp_path):
    write_python(tmp_path, "a.py", "def f(): return 1\n")
    git_repository(tmp_path, "a.py")
    nested = tmp_path / "nested"
    nested.mkdir()
    query = {"repository_root": str(nested), "targets": [{"path": "a.py", "qualified_name": "f"}]}
    response = snapshots(query).data
    assert response["status"] == "ok"
    assert response["query"] == query
    assert response["data"]["snapshots"][0]["source"]["repository_root"] == str(tmp_path.resolve())


def test_design_snapshots_remains_outside_the_compatibility_router():
    async def call():
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "research",
                    {"repository_root": "/unused", "operation": "python.design_snapshots"},
                )
            ).data

    response = asyncio.run(call())
    assert response["error"]["code"] == "not_implemented"
    assert "python.design_snapshots" not in response["error"]["correction"]["valid_operations"]
