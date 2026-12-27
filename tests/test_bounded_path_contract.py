"""Bounded file operations retain lexical paths and admission precedence."""

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.server import OPERATION_REGISTRY, create_server
from tests.support import git_commit, git_repository, write_python

OPERATIONS = [
    (
        "git.review_packet.file",
        "A Python file path is required for git.review_packet.file.",
        "path must be a repository-relative path without '..'.",
    ),
    (
        "git.cochange.file",
        "A focus file term is required for git.cochange.file.",
        "focus_path must be repository-relative.",
    ),
    (
        "git.branch_additions",
        "A Python file path is required for git.branch_additions.",
        "path must be a repository-relative path without '..'.",
    ),
]


def invoke(operation, typed, arguments):
    async def call():
        async with Client(create_server()) as client:
            if typed:
                return await client.call_tool(operation.replace(".", "_"), arguments)
            return await client.call_tool("research", {"operation": operation, **arguments})

    return asyncio.run(call()).data


@pytest.mark.parametrize("operation,missing,unsafe", OPERATIONS)
def test_bounded_path_discovery_requires_all_four_fields(operation, missing, unsafe):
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
            "path": {"type": "string"},
            "since_unix_time": {"type": "integer"},
            "limit": {"type": "integer"},
        },
        "required": ["repository_root", "path", "since_unix_time", "limit"],
    }


@pytest.mark.parametrize("operation,missing,unsafe", OPERATIONS)
def test_bounded_path_missing_selector_precedes_bad_bounds(operation, missing, unsafe):
    response = invoke(
        operation,
        False,
        {
            "repository_root": "/unused",
            "since_unix_time": 0,
            "limit": 0,
            "path": "ignored",
            "detail": "ignored",
        },
    )
    assert response["status"] == "rejected"
    assert response["error"] == {"code": "invalid_query", "message": missing}
    assert response["query"] == {"repository_root": "/unused", "since_unix_time": 0, "limit": 0}


@pytest.mark.parametrize("operation,missing,unsafe", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize("path", ["", "/a.py", "../a.py", "pkg/../a.py", "pkg\\a.py"])
def test_bounded_path_rejects_unsafe_paths_before_bad_bounds(
    operation, missing, unsafe, typed, path
):
    response = invoke(
        operation,
        typed,
        {
            "repository_root": "/unused",
            "path" if typed else "term": path,
            "since_unix_time": 0,
            "limit": 0,
        },
    )
    assert response["status"] == "rejected"
    assert response["error"] == {"code": "invalid_query", "message": unsafe}
    assert response["query"] == {
        "repository_root": "/unused",
        "term": path,
        "since_unix_time": 0,
        "limit": 0,
    }


@pytest.mark.parametrize("operation,missing,unsafe", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize("since,limit,field", [(0, 0, "since_unix_time"), (1, 0, "limit")])
def test_bounded_path_checks_bounds_after_path(
    operation, missing, unsafe, typed, since, limit, field
):
    response = invoke(
        operation,
        typed,
        {
            "repository_root": "/unused",
            "path" if typed else "term": "a.py",
            "since_unix_time": since,
            "limit": limit,
        },
    )
    assert response["status"] == "rejected"
    assert response["error"] == {
        "code": "invalid_query",
        "message": f"A positive {field} is required for {operation}.",
    }
    assert response["query"] == {
        "repository_root": "/unused",
        "term": "a.py",
        "since_unix_time": since,
        "limit": limit,
    }


@pytest.mark.parametrize("operation,missing,unsafe", OPERATIONS)
@pytest.mark.parametrize("path", ["pkg/a.py", "./pkg//a.py", " ", "."])
def test_bounded_path_preserves_spelling_and_projects_only_its_query(
    operation, missing, unsafe, path
):
    def analyzer(repository, path, *, since_unix_time, limit):
        return repository, path, since_unix_time, limit

    def run(name, command, **query):
        assert name == operation
        assert query == {"term": path, "since_unix_time": 1, "limit": 2}
        return command.execute()

    def unexpected(*args, **kwargs):
        pytest.fail("An admitted file query should run directly.")

    context = OperationContext(run, unexpected, unexpected, unexpected, unexpected)
    definition = replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer)
    request = ResearchRequest.create(
        "/unused",
        operation,
        term=path,
        since_unix_time=1,
        limit=2,
        detail="ignored",
        path="ignored",
    )
    assert definition.execute(request, context) == (Path("/unused"), path, 1, 2)


@pytest.mark.parametrize("operation,missing,unsafe", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
def test_bounded_path_runs_real_analyzers(tmp_path, operation, missing, unsafe, typed):
    write_python(tmp_path, "sample.py", "value = 1\n")
    git_repository(tmp_path, "sample.py")
    git_commit(tmp_path, "initial", "sample.py")
    response = invoke(
        operation,
        typed,
        {
            "repository_root": str(tmp_path),
            "path" if typed else "term": "sample.py",
            "since_unix_time": 1,
            "limit": 2,
        },
    )
    assert response["status"] == "ok"
    assert response["operation"] == operation
    assert response["query"] == {
        "repository_root": str(tmp_path),
        "term": "sample.py",
        "since_unix_time": 1,
        "limit": 2,
    }
    assert response["data"]
