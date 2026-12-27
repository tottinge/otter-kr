"""Shared repository bounds, query projection, and real analyzer contracts."""

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.server import OPERATION_REGISTRY, create_server
from tests.support import git_commit, git_repository, write_python

OPERATION_KEYS = {
    "python.representation_inventory": {"hotspots", "duplicates", "distributions", "ownership"},
    "git.review_packet": {"scope", "inventory", "history", "names"},
    "git.hotspots": {"files", "since_unix_time", "limit"},
    "git.cochange": {"pairs", "since_unix_time", "limit"},
}


def invoke(operation, typed, arguments):
    async def call():
        async with Client(create_server()) as client:
            if typed:
                return await client.call_tool(operation.replace(".", "_"), arguments)
            return await client.call_tool("research", {"operation": operation, **arguments})

    return asyncio.run(call()).data


@pytest.mark.parametrize("operation", OPERATION_KEYS)
def test_bounded_repository_discovery_requires_integer_bounds(operation):
    async def discover():
        async with Client(create_server()) as client:
            return next(
                t for t in await client.list_tools() if t.name == operation.replace(".", "_")
            )

    tool = asyncio.run(discover())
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


@pytest.mark.parametrize("operation", OPERATION_KEYS)
@pytest.mark.parametrize(
    "bounds,field",
    [({}, "since_unix_time"), ({"limit": 2}, "since_unix_time"), ({"since_unix_time": 1}, "limit")],
)
def test_bounded_repository_missing_bounds_discard_unused_compatibility_fields(
    operation, bounds, field
):
    response = invoke(
        operation,
        False,
        {
            "repository_root": "/unused",
            "term": "ignored",
            "detail": "ignored",
            "path": "ignored",
            **bounds,
        },
    )
    assert response["status"] == "rejected"
    assert response["error"] == {
        "code": "invalid_query",
        "message": f"A positive {field} is required for {operation}.",
    }
    assert response["query"] == {"repository_root": "/unused", **bounds}


@pytest.mark.parametrize("operation", OPERATION_KEYS)
@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize("since,limit,field", [(0, 0, "since_unix_time"), (1, -1, "limit")])
def test_bounded_repository_invalid_bounds_reject_before_io(operation, typed, since, limit, field):
    response = invoke(
        operation, typed, {"repository_root": "/unused", "since_unix_time": since, "limit": limit}
    )
    assert response["status"] == "rejected"
    assert response["error"] == {
        "code": "invalid_query",
        "message": f"A positive {field} is required for {operation}.",
    }
    assert response["query"] == {
        "repository_root": "/unused",
        "since_unix_time": since,
        "limit": limit,
    }


@pytest.mark.parametrize("operation", OPERATION_KEYS)
def test_bounded_repository_binds_only_its_history_fields(operation):
    def analyzer(repository, **bounds):
        return repository, bounds

    def bounded(name, command, **query):
        assert name == operation
        assert query == {"since_unix_time": 1, "limit": 2}
        return command.execute()

    def unexpected(*args, **kwargs):
        pytest.fail("Repository history should use bounded execution.")

    context = OperationContext(unexpected, unexpected, bounded, unexpected, unexpected)
    definition = replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer)
    request = ResearchRequest.create(
        "/unused",
        operation,
        since_unix_time=1,
        limit=2,
        term="ignored",
        detail="ignored",
        path="ignored",
    )
    assert definition.execute(request, context) == (
        Path("/unused"),
        {"since_unix_time": 1, "limit": 2},
    )


@pytest.mark.parametrize("operation", OPERATION_KEYS)
@pytest.mark.parametrize("typed", [False, True])
def test_bounded_repository_coerces_bounds_and_runs_real_analyzers(tmp_path, operation, typed):
    write_python(tmp_path, "sample.py", "value = 1\n")
    git_repository(tmp_path, "sample.py")
    git_commit(tmp_path, "initial", "sample.py")
    arguments = {"repository_root": str(tmp_path), "since_unix_time": "1", "limit": "2"}
    if not typed:
        arguments.update(term="ignored", detail="ignored", path="ignored", paths=["ignored"])
    response = invoke(operation, typed, arguments)
    assert response["status"] == "ok"
    assert response["operation"] == operation
    assert response["query"] == {"repository_root": str(tmp_path), "since_unix_time": 1, "limit": 2}
    assert OPERATION_KEYS[operation] <= response["data"].keys()
