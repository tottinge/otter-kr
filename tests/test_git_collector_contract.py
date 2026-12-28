"""Typed Git collectors expose their required history bounds and accurate help."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_commit, git_repository, write_python

DESCRIPTIONS = {
    "git.snapshot": "Project one bounded Git window into compact per-file evidence.",
    "git.distributions": "Summarize bounded weekly commit counts and commit-message categories.",
}


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


@pytest.mark.parametrize("operation", DESCRIPTIONS)
def test_git_collector_discovery_requires_bounds_and_describes_collector(operation):
    async def discover():
        async with Client(create_server()) as client:
            return next(
                t for t in await client.list_tools() if t.name == operation.replace(".", "_")
            )

    tool = asyncio.run(discover())
    assert tool.description == DESCRIPTIONS[operation]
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


@pytest.mark.parametrize("operation", DESCRIPTIONS)
@pytest.mark.parametrize("value", [1, "1"])
def test_git_tool_returns_collector_evidence_with_supplied_bounds(tmp_path, operation, value):
    write_python(tmp_path, "a.py", "value = 1\n")
    git_repository(tmp_path, "a.py")
    git_commit(tmp_path, "feat: first", "a.py")
    write_python(tmp_path, "a.py", "value = 2\n")
    latest = git_commit(tmp_path, "fix: second", "a.py")
    arguments = {"repository_root": str(tmp_path), "since_unix_time": value, "limit": value}
    result = invoke(operation.replace(".", "_"), arguments)
    assert not result.is_error
    response = result.data
    assert response["status"] == "ok"
    assert response["operation"] == operation
    assert response["query"] == {"repository_root": str(tmp_path), "since_unix_time": 1, "limit": 1}
    assert response["data"]["commit_count"] == 1
    assert response["data"]["truncated"] is True
    compatibility = invoke("research", {"operation": operation, **arguments})
    assert not compatibility.is_error
    assert response == compatibility.data
    if operation == "git.snapshot":
        assert response["data"]["files"] == [
            {"path": "a.py", "commit_count": 1, "recent_commits": [latest]}
        ]
    else:
        assert response["data"]["weeks"]
        assert {
            item["normalized_category"]
            for week in response["data"]["weeks"]
            for item in week["categories"]
        } <= {"feature", "fix"}


@pytest.mark.parametrize("operation", DESCRIPTIONS)
@pytest.mark.parametrize("bounds", [{}, {"since_unix_time": 1}, {"limit": 1}])
def test_git_collector_missing_bounds_use_native_required_argument_errors(
    operation, bounds, monkeypatch
):
    def unexpected(*args, **kwargs):
        pytest.fail("Missing bounds reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    result = invoke(operation.replace(".", "_"), {"repository_root": "/unused", **bounds})
    assert result.is_error
    assert result.data is None


@pytest.mark.parametrize("operation", DESCRIPTIONS)
@pytest.mark.parametrize("since,limit,field", [(0, 0, "since_unix_time"), (1, 0, "limit")])
def test_git_collector_rejects_nonpositive_bounds_before_execution(
    operation, since, limit, field, monkeypatch
):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid bounds reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    arguments = {"repository_root": "/unused", "since_unix_time": since, "limit": limit}
    result = invoke(operation.replace(".", "_"), arguments)
    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": operation,
        "query": arguments,
        "error": {
            "code": "invalid_query",
            "message": f"A positive {field} is required for {operation}.",
        },
    }
