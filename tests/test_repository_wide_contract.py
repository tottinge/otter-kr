"""Root-only operations preserve analyzer invocation and compatibility query echoes."""

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.server import OPERATION_REGISTRY, create_server
from tests.support import git_repository, write_python

OPERATIONS = [
    "python.imports",
    "python.graph_topology",
    "python.literals",
    "python.groups",
    "python.primitive_density",
    "python.duplicates",
]
ECHO_FIELDS = {
    "term": "ignored",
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


@pytest.mark.parametrize("operation", OPERATIONS)
def test_repository_wide_discovery_requires_only_root(operation):
    async def discover():
        async with Client(create_server()) as client:
            return next(
                t for t in await client.list_tools() if t.name == operation.replace(".", "_")
            )

    tool = asyncio.run(discover())
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {"repository_root": {"type": "string"}},
        "required": ["repository_root"],
    }


@pytest.mark.parametrize("operation", OPERATIONS)
def test_repository_wide_analyzer_receives_only_repository(operation):
    def analyzer(repository, /):
        return repository

    def run(command, **query):
        assert {key: value for key, value in query.items() if value is not None} == {}
        return command.execute()

    def unexpected(*args, **kwargs):
        pytest.fail("Root-only operations should use query execution.")

    definition = replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer)
    context = OperationContext(unexpected, run, unexpected, unexpected, unexpected)
    request = ResearchRequest.create(
        "/unused", operation, **ECHO_FIELDS, path="ignored", paths=["ignored"]
    )
    assert definition.execute(request, context) == Path("/unused")


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
def test_repository_wide_failures_preserve_compatibility_validation_fields(
    tmp_path, operation, typed
):
    root = str(tmp_path / "absent")
    arguments = {"repository_root": root}
    if not typed:
        arguments.update(**ECHO_FIELDS, path="ignored", paths=["ignored"])
    response = invoke(operation, typed, arguments)
    assert response["status"] == "rejected"
    assert response["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {root}",
    }
    assert response["query"] == {"repository_root": root, **({} if typed else ECHO_FIELDS)}


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
def test_repository_wide_runs_real_analyzers_and_ignores_unused_selectors(
    tmp_path, operation, typed
):
    write_python(
        tmp_path,
        "sample.py",
        "import math\n\ndef calculate(value: int) -> int:\n    return value + 1\n",
    )
    git_repository(tmp_path, "sample.py")
    arguments = {"repository_root": str(tmp_path)}
    if not typed:
        arguments.update(**ECHO_FIELDS, path="ignored", paths=["ignored"])
    response = invoke(operation, typed, arguments)
    assert response["status"] == "ok"
    assert response["operation"] == operation
    assert response["query"] == {
        "repository_root": str(tmp_path),
        **({} if typed else {"detail": "ignored"}),
    }
    assert response["data"]
