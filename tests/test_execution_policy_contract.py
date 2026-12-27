"""Operation-specific repository contexts and unexpected-error propagation."""

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.git_files import GitRepository, InvalidGitRepository
from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.python_behavioral_neighborhood import InvalidBehavioralSeed
from otter_kr.server import OPERATION_REGISTRY, _run_operation, create_server
from tests.support import git_repository, write_python

OPERATIONS = ["python.neighborhood.behavioral", "python.complexity"]


def invoke(operation, typed, arguments):
    async def call():
        async with Client(create_server()) as client:
            if typed:
                return await client.call_tool(operation.replace(".", "_"), arguments)
            return await client.call_tool("research", {"operation": operation, **arguments})

    return asyncio.run(call()).data


def execute(operation, definition, root):
    request = ResearchRequest.create(str(root), operation, term="amount")

    def run(command, **query):
        return _run_operation(operation, command, **query)

    def unexpected(*args, **kwargs):
        pytest.fail("Custom policies should use query execution.")

    context = OperationContext(unexpected, run, unexpected, unexpected, unexpected)
    return definition.execute(request, context)


@pytest.mark.parametrize("operation", OPERATIONS)
def test_execution_policy_discovery_retains_original_parameters(operation):
    async def discover():
        async with Client(create_server()) as client:
            return next(
                t for t in await client.list_tools() if t.name == operation.replace(".", "_")
            )

    properties = {"repository_root": {"type": "string"}}
    if operation == "python.neighborhood.behavioral":
        properties["seed"] = {"type": "string"}
    assert asyncio.run(discover()).inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": properties,
        "required": list(properties),
    }


@pytest.mark.parametrize("operation", OPERATIONS)
def test_execution_policy_preserves_repository_type_and_nested_root(tmp_path, operation):
    write_python(tmp_path, "sample.py", "amount.validate()\n")
    git_repository(tmp_path, "sample.py")
    nested = tmp_path / "nested"
    nested.mkdir()

    def analyzer(repository, *selectors):
        if operation == "python.neighborhood.behavioral":
            assert isinstance(repository, GitRepository)
            assert repository.root == tmp_path.resolve()
            assert selectors == ("amount",)
        else:
            assert isinstance(repository, Path)
            assert repository == nested
            assert selectors == ()
        return {"verified": True}

    definition = replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer)
    assert execute(operation, definition, nested)["data"] == {"verified": True}


@pytest.mark.parametrize("operation", OPERATIONS)
def test_execution_policy_propagates_the_original_unclassified_value_error(tmp_path, operation):
    write_python(tmp_path, "sample.py", "value = 1\n")
    git_repository(tmp_path, "sample.py")
    error = ValueError("unexpected analyzer failure")

    def analyzer(*args, **kwargs):
        raise error

    definition = replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer)
    with pytest.raises(ValueError) as failure:
        execute(operation, definition, tmp_path)
    assert failure.value is error


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize(
    "error,code",
    [
        (InvalidGitRepository("explicit repository error"), "not_a_repository"),
        (InvalidBehavioralSeed("explicit seed error"), "invalid_query"),
    ],
)
def test_execution_policy_still_classifies_explicit_errors(tmp_path, operation, error, code):
    write_python(tmp_path, "sample.py", "value = 1\n")
    git_repository(tmp_path, "sample.py")

    def analyzer(*args, **kwargs):
        raise error

    response = execute(
        operation, replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer), tmp_path
    )
    assert response["status"] == "rejected"
    assert response["error"] == {"code": code, "message": str(error)}


@pytest.mark.parametrize("selector", [{}, {"term": None}])
def test_behavioral_missing_seed_rejects_before_repository_discovery(selector):
    response = invoke(
        "python.neighborhood.behavioral",
        False,
        {"repository_root": "/unused", "since_unix_time": 0, "detail": "ignored", **selector},
    )
    assert response["error"] == {
        "code": "invalid_query",
        "message": "A seed is required for python.neighborhood.behavioral.",
    }
    assert response["query"] == {
        "repository_root": "/unused",
        "since_unix_time": 0,
        "detail": "ignored",
    }


@pytest.mark.parametrize("typed", [False, True])
def test_behavioral_invalid_seed_uses_explicit_query_rejection(tmp_path, typed):
    write_python(tmp_path, "sample.py", "value = 1\n")
    git_repository(tmp_path, "sample.py")
    response = invoke(
        "python.neighborhood.behavioral",
        typed,
        {"repository_root": str(tmp_path), "seed" if typed else "term": "not an identifier"},
    )
    assert response["error"] == {
        "code": "invalid_query",
        "message": "Seed must be a Python identifier",
    }


@pytest.mark.parametrize("operation", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
def test_execution_policy_runs_real_analyzers_and_preserves_query_echo(tmp_path, operation, typed):
    write_python(
        tmp_path, "sample.py", "def payment(amount):\n    amount.validate()\n    return amount\n"
    )
    git_repository(tmp_path, "sample.py")
    arguments = {"repository_root": str(tmp_path)}
    expected = dict(arguments)
    if operation == "python.neighborhood.behavioral":
        arguments["seed" if typed else "term"] = "amount"
        expected["term"] = "amount"
    if not typed:
        arguments.update(since_unix_time=0, limit=-1, detail="ignored")
        expected["detail"] = "ignored"
    response = invoke(operation, typed, arguments)
    assert response["status"] == "ok"
    assert response["query"] == expected
    if operation == "python.neighborhood.behavioral":
        assert any(row["neighbor"] == "validate" for row in response["data"]["edges"])
    else:
        assert [row["qualified_name"] for row in response["data"]["functions"]] == ["payment"]
