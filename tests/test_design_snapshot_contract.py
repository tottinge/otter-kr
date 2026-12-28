"""Single snapshot admission order, nullable revision echo, and canonical Git roots."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def snapshot(query):
    async def call():
        async with Client(create_server()) as client:
            return (await client.call_tool("python_design_snapshot", query)).data

    return asyncio.run(call())


def test_design_snapshot_explicit_null_revision_uses_working_tree_and_omits_revision_echo(tmp_path):
    write_python(tmp_path, "a.py", "def f(): return 1\n")
    git_repository(tmp_path, "a.py")
    query = {"repository_root": str(tmp_path), "path": "a.py", "qualified_name": "f"}
    response = snapshot({**query, "revision": None})
    assert response["status"] == "ok"
    assert response["query"] == query
    assert response["data"]["source"]["kind"] == "working_tree"
    assert response["data"]["profile"]["match_status"] == "found"


def test_design_snapshot_nested_root_preserves_requested_query_and_canonical_source_root(tmp_path):
    write_python(tmp_path, "a.py", "def f(): return 1\n")
    git_repository(tmp_path, "a.py")
    nested = tmp_path / "nested"
    nested.mkdir()
    query = {"repository_root": str(nested), "path": "a.py", "qualified_name": "f"}
    response = snapshot(query)
    assert response["status"] == "ok"
    assert response["query"] == query
    assert response["data"]["source"]["repository_root"] == str(tmp_path.resolve())
    assert response["data"]["profile"]["function"]["path"] == "a.py"


@pytest.mark.parametrize(
    "root,path,name,message",
    [
        ("relative/repo", "../a.py", "bad name", "repository_root must be an absolute path."),
        ("/unused", "../a.py", "bad name", "path must be a repository-relative Python file."),
        (
            "/unused",
            "a.py",
            "bad name",
            "qualified_name must be a dot-separated Python identifier.",
        ),
        ("/unused", "a.py", "valid", "revision must be non-empty when supplied."),
    ],
)
def test_design_snapshot_admits_root_then_target_then_state_before_git(
    root, path, name, message, monkeypatch
):
    def unexpected(*args, **kwargs):
        pytest.fail("An invalid snapshot selector reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    query = {"repository_root": root, "path": path, "qualified_name": name, "revision": " "}
    assert snapshot(query) == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.design_snapshot",
        "query": query,
        "error": {"code": "invalid_query", "message": message},
    }


def test_design_snapshot_remains_outside_the_compatibility_router():
    async def call():
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "research",
                    {"repository_root": "/unused", "operation": "python.design_snapshot"},
                )
            ).data

    response = asyncio.run(call())
    assert response["error"]["code"] == "not_implemented"
    assert "python.design_snapshot" not in response["error"]["correction"]["valid_operations"]
