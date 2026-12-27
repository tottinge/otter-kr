"""Git topic selectors use direct execution and narrow compatibility query echoes."""

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.server import OPERATION_REGISTRY, create_server
from tests.support import git_commit, git_repository, write_python

TOPICS = [("git.topic", "changes"), ("git.topic_hunks", "hunks")]
UNUSED_FIELDS = {
    "since_unix_time": 0,
    "limit": -1,
    "left_path": "a.py",
    "right_path": "b.py",
    "detail": "ignored",
}


def invoke(operation, typed, arguments):
    async def call():
        async with Client(create_server()) as client:
            if typed:
                return await client.call_tool(operation.replace(".", "_"), arguments)
            return await client.call_tool("research", {"operation": operation, **arguments})

    return asyncio.run(call()).data


@pytest.mark.parametrize("operation,rows", TOPICS)
def test_topic_discovery_preserves_required_commit_alias(operation, rows):
    async def discover():
        async with Client(create_server()) as client:
            return next(
                t for t in await client.list_tools() if t.name == operation.replace(".", "_")
            )

    tool = asyncio.run(discover())
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {"repository_root": {"type": "string"}, "commit": {"type": "string"}},
        "required": ["repository_root", "commit"],
    }


@pytest.mark.parametrize("operation,rows", TOPICS)
@pytest.mark.parametrize("term", [{}, {"term": None}])
def test_topic_missing_selector_discards_unused_fields(operation, rows, term):
    response = invoke(
        operation,
        False,
        {
            "repository_root": "/unused",
            **UNUSED_FIELDS,
            "path": "ignored",
            "terms": ["ignored"],
            **term,
        },
    )
    assert response["status"] == "rejected"
    assert response["error"] == {
        "code": "invalid_query",
        "message": f"A commit reference is required for {operation}.",
    }
    assert response["query"] == {"repository_root": "/unused"}


@pytest.mark.parametrize("operation,rows", TOPICS)
@pytest.mark.parametrize("term", ["selected", ""])
def test_topic_binds_positional_selector_and_uses_direct_execution(operation, rows, term):
    def analyzer(repository, selected, /):
        return repository, selected

    def run(name, command, **query):
        assert name == operation
        assert query == {"term": term}
        return command.execute()

    def unexpected(*args, **kwargs):
        pytest.fail("Topics should use direct execution without compatibility query overrides.")

    definition = replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer)
    context = OperationContext(run, unexpected, unexpected, unexpected, unexpected)
    request = ResearchRequest.create(
        "/unused", operation, term=term, **UNUSED_FIELDS, path="ignored"
    )
    assert definition.execute(request, context) == (Path("/unused"), term)


@pytest.mark.parametrize("operation,rows", TOPICS)
@pytest.mark.parametrize("typed", [False, True])
def test_topic_invalid_reference_retains_only_its_selector(operation, rows, typed):
    arguments = {"repository_root": "/unused", "commit" if typed else "term": "not-a-sha"}
    if not typed:
        arguments.update(**UNUSED_FIELDS, path="ignored")
    response = invoke(operation, typed, arguments)
    assert response["status"] == "rejected"
    assert response["error"] == {
        "code": "invalid_query",
        "message": "tip_sha must be a Git SHA: not-a-sha",
    }
    assert response["query"] == {"repository_root": "/unused", "term": "not-a-sha"}


@pytest.mark.parametrize("operation,rows", TOPICS)
@pytest.mark.parametrize("typed", [False, True])
def test_topic_runs_real_analyzers_and_keeps_narrow_success_query(tmp_path, operation, rows, typed):
    write_python(tmp_path, "sample.py", "value = 1\n")
    git_repository(tmp_path, "sample.py")
    git_commit(tmp_path, "initial", "sample.py")
    write_python(tmp_path, "sample.py", "value = 2\n")
    commit = git_commit(tmp_path, "change", "sample.py")
    arguments = {"repository_root": str(tmp_path), "commit" if typed else "term": commit}
    if not typed:
        arguments.update(**UNUSED_FIELDS, path="ignored")
    response = invoke(operation, typed, arguments)
    assert response["status"] == "ok"
    assert response["operation"] == operation
    assert response["query"] == {"repository_root": str(tmp_path), "term": commit}
    assert response["data"]["commit_sha"] == commit
    assert {row["path"] for row in response["data"][rows]} == {"sample.py"}
