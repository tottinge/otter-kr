"""Bounds, coercion, and query-echo contracts for history catalog migration."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_commit, git_repository, write_python


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_history_discovery_retains_required_integer_bounds_without_schema_constraints():
    async def discover():
        async with Client(create_server()) as client:
            return next(tool for tool in await client.list_tools() if tool.name == "git_history")

    tool = asyncio.run(discover())
    assert tool.title == "Read bounded Git history"
    assert (
        tool.description
        == "Return bounded Git history after a positive timestamp, capped by limit."
    )
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "since_unix_time": {"type": "integer"},
            "limit": {"type": "integer"},
        },
        "required": ["repository_root", "since_unix_time", "limit"],
    }


@pytest.mark.parametrize("tool", ["git_history", "research"])
@pytest.mark.parametrize("value", [1, "1"])
def test_history_binds_and_coerces_bounds_while_retaining_provenance_and_truncation(
    tmp_path, tool, value
):
    write_python(tmp_path, "owner.py", "value = 1\n")
    git_repository(tmp_path, "owner.py")
    first = git_commit(tmp_path, "First")
    write_python(tmp_path, "owner.py", "value = 2\n")
    second = git_commit(tmp_path, "Second", "owner.py")
    arguments = {"repository_root": str(tmp_path), "since_unix_time": value, "limit": value}
    if tool == "research":
        arguments.update(
            operation="git.history", term="ignored", detail="ignored", left_path="ignored.py"
        )

    result = invoke(tool, arguments)

    assert not result.is_error
    report = result.data
    assert report["status"] == "ok"
    assert report["operation"] == "git.history"
    assert report["query"] == {"repository_root": str(tmp_path), "since_unix_time": 1, "limit": 1}
    data = report["data"]
    assert data["report_version"] == "1"
    assert data["repository_root"] == str(tmp_path.resolve())
    assert data["tip_revision"] == "HEAD"
    assert data["since_unix_time"] == 1
    assert data["limit"] == 1
    assert data["commit_count"] == 1
    assert data["truncated"] is True
    assert data["source_file_filter"] == {
        "tracked_by": "git",
        "language": "python",
        "pathspec": "*.py",
        "tip_revision": "HEAD",
    }
    assert len(data["commits"]) == 1
    assert data["commits"][0]["sha"] == second
    assert data["commits"][0]["parent_shas"] == [first]
    assert data["commits"][0]["subject"] == "Second"
    assert data["commits"][0]["committed_unix_time"] > 1


@pytest.mark.parametrize(
    ("bounds", "field"),
    [
        ({}, "since_unix_time"),
        ({"limit": 2}, "since_unix_time"),
        ({"since_unix_time": 1}, "limit"),
        ({"since_unix_time": None, "limit": 2}, "since_unix_time"),
        ({"since_unix_time": 1, "limit": None}, "limit"),
    ],
)
def test_missing_legacy_history_bounds_reject_before_execution_with_original_echoes(
    bounds, field, monkeypatch
):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("Invalid bounds reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke(
        "research",
        {
            "repository_root": "/unused",
            "operation": "git.history",
            **bounds,
            "term": "ignored",
            "detail": "ignored",
            "left_path": "ignored.py",
        },
    )

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.history",
        "query": {
            "repository_root": "/unused",
            **{k: v for k, v in bounds.items() if v is not None},
        },
        "error": {
            "code": "invalid_query",
            "message": f"A positive {field} is required for git.history.",
        },
    }


@pytest.mark.parametrize("tool", ["git_history", "research"])
@pytest.mark.parametrize(
    ("bounds", "field"),
    [
        ({"since_unix_time": 0, "limit": 2}, "since_unix_time"),
        ({"since_unix_time": 1, "limit": 0}, "limit"),
        ({"since_unix_time": -1, "limit": -2}, "since_unix_time"),
    ],
)
def test_nonpositive_history_bounds_preserve_validation_order_before_execution(
    tool, bounds, field, monkeypatch
):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("Invalid bounds reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    arguments = {"repository_root": "/unused", **bounds}
    if tool == "research":
        arguments.update(operation="git.history", term="ignored", detail="ignored")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {"repository_root": "/unused", **bounds}
    assert result.data["error"] == {
        "code": "invalid_query",
        "message": f"A positive {field} is required for git.history.",
    }


@pytest.mark.parametrize("tool", ["git_history", "research"])
def test_history_repository_failure_does_not_echo_unrelated_legacy_inputs(tmp_path, tool):
    repository = str(tmp_path / "missing")
    arguments = {"repository_root": repository, "since_unix_time": 1, "limit": 2}
    if tool == "research":
        arguments.update(
            operation="git.history", term="ignored", detail="ignored", left_path="ignored.py"
        )

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {"repository_root": repository, "since_unix_time": 1, "limit": 2}
    assert result.data["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {repository}",
    }


@pytest.mark.parametrize("tool", ["git_history", "research"])
def test_history_keeps_adapter_limit_validation_and_its_error_policy(tmp_path, tool, monkeypatch):
    def unexpected_git(*args, **kwargs):
        pytest.fail("The adapter should reject excessive limits before Git execution.")

    monkeypatch.setattr("otter_kr.git_cli_history.GitCliHistory._run", unexpected_git)
    arguments = {"repository_root": str(tmp_path), "since_unix_time": 1, "limit": 5001}
    if tool == "research":
        arguments.update(operation="git.history", term="ignored", detail="ignored")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {
        "repository_root": str(tmp_path),
        "since_unix_time": 1,
        "limit": 5001,
    }
    assert result.data["error"] == {
        "code": "invalid_query",
        "message": "limit must be between 1 and 5000: 5001",
    }


@pytest.mark.parametrize(
    ("bounds", "error_type"),
    [
        ({"since_unix_time": 1}, "missing_argument"),
        ({"limit": 2}, "missing_argument"),
        ({"since_unix_time": None, "limit": 2}, "int_type"),
        ({"since_unix_time": 1, "limit": None}, "int_type"),
        ({"since_unix_time": "bad", "limit": 2}, "int_parsing"),
    ],
)
def test_history_rejects_bad_typed_bounds_before_execution(bounds, error_type, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid transport request reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke("git_history", {"repository_root": "/unused", **bounds})

    assert result.is_error
    assert result.structured_content is None
    assert f"type={error_type}" in result.content[0].text
