"""Ordinary selectors retain aliases, positional invocation, and legacy query echoes."""

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.server import OPERATION_REGISTRY, create_server
from tests.support import git_repository, write_python

OPERATIONS = [
    ("python.names", "term", "A term is required for python.names."),
    (
        "python.external_field_rules",
        "carrier",
        "A carrier name is required for python.external_field_rules.",
    ),
    (
        "python.neighborhood.structural",
        "seed",
        "A seed is required for python.neighborhood.structural.",
    ),
    ("python.seed_evidence", "seed", "A seed is required for python.seed_evidence."),
    ("python.discriminations", "term", "A term is required for python.discriminations."),
    ("python.tests", "term", "A term is required for python.tests."),
]
ECHO_FIELDS = {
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


@pytest.mark.parametrize("operation,selector,missing", OPERATIONS)
def test_term_discovery_preserves_the_required_selector(operation, selector, missing):
    async def discover():
        async with Client(create_server()) as client:
            return next(
                t for t in await client.list_tools() if t.name == operation.replace(".", "_")
            )

    tool = asyncio.run(discover())
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {"repository_root": {"type": "string"}, selector: {"type": "string"}},
        "required": ["repository_root", selector],
    }


@pytest.mark.parametrize("operation,selector,missing", OPERATIONS)
@pytest.mark.parametrize("term", [{}, {"term": None}])
def test_missing_term_preserves_compatibility_validation_fields(operation, selector, missing, term):
    response = invoke(
        operation,
        False,
        {
            "repository_root": "/unused",
            **ECHO_FIELDS,
            "path": "ignored",
            "terms": ["ignored"],
            **term,
        },
    )
    assert response["status"] == "rejected"
    assert response["error"] == {"code": "invalid_query", "message": missing}
    assert response["query"] == {"repository_root": "/unused", **ECHO_FIELDS}


@pytest.mark.parametrize("operation,selector,missing", OPERATIONS)
@pytest.mark.parametrize("term", ["Item", ""])
def test_term_binds_a_positional_selector_and_uses_query_execution(
    operation, selector, missing, term
):
    def analyzer(repository, selected, /):
        return repository, selected

    def run(command, **query):
        assert query == {"term": term}
        return command.execute()

    def unexpected(*args, **kwargs):
        pytest.fail("Ordinary selectors should use query execution.")

    definition = replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer)
    context = OperationContext(unexpected, run, unexpected, unexpected, unexpected)
    request = ResearchRequest.create("/unused", operation, term=term, **ECHO_FIELDS, path="ignored")
    assert definition.execute(request, context) == (Path("/unused"), term)


@pytest.mark.parametrize("operation,selector,missing", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
def test_term_repository_failure_retains_validation_echoes(
    tmp_path, operation, selector, missing, typed
):
    root = str(tmp_path / "absent")
    arguments = {"repository_root": root, selector if typed else "term": "Item"}
    if not typed:
        arguments.update(**ECHO_FIELDS, path="ignored", terms=["ignored"])
    response = invoke(operation, typed, arguments)
    assert response["status"] == "rejected"
    assert response["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {root}",
    }
    assert response["query"] == {
        "repository_root": root,
        "term": "Item",
        **({} if typed else ECHO_FIELDS),
    }


@pytest.mark.parametrize("operation,selector,missing", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
def test_term_runs_real_analyzers_without_forwarding_unused_history(
    tmp_path, operation, selector, missing, typed
):
    write_python(tmp_path, "sample.py", "class Item:\n    def run(self):\n        return 1\n")
    git_repository(tmp_path, "sample.py")
    arguments = {"repository_root": str(tmp_path), selector if typed else "term": "Item"}
    if not typed:
        arguments.update(**ECHO_FIELDS, path="ignored", terms=["ignored"])
    response = invoke(operation, typed, arguments)
    assert response["status"] == "ok"
    assert response["operation"] == operation
    assert response["query"] == {
        "repository_root": str(tmp_path),
        "term": "Item",
        **({} if typed else {"detail": "ignored"}),
    }
    assert response["data"]


@pytest.mark.parametrize("typed", [False, True])
def test_name_search_exposes_method_uses_as_attribute_references(tmp_path, typed):
    write_python(
        tmp_path, "sample.py", "def observe_source():\n    pass\nneighborhood.observe_source()\n"
    )
    git_repository(tmp_path, "sample.py")

    response = invoke(
        "python.names", typed, {"repository_root": str(tmp_path), "term": "observe_source"}
    )

    assert response["status"] == "ok"
    assert response["data"]["occurrences"] == [
        {"path": "sample.py", "line": 1, "column": 0, "name": "observe_source", "kind": "function"},
        {
            "path": "sample.py",
            "line": 3,
            "column": 0,
            "name": "observe_source",
            "kind": "attribute_reference",
        },
    ]


@pytest.mark.parametrize("typed", [False, True])
def test_structural_neighborhood_emits_one_node_per_neighbor(tmp_path, typed):
    write_python(
        tmp_path, "sample.py", "def payment(amount):\n    total = amount\n    return total\n"
    )
    git_repository(tmp_path, "sample.py")

    response = invoke(
        "python.neighborhood.structural",
        typed,
        {"repository_root": str(tmp_path), "seed" if typed else "term": "payment"},
    )

    assert response["status"] == "ok"
    assert response["data"]["nodes"] == [
        {"name": "amount", "occurrence_count": 2},
        {"name": "total", "occurrence_count": 2},
    ]
    assert response["data"]["edges"] == [
        {"seed": "payment", "neighbor": "amount", "weight": 1, "reason": "shared file"},
        {"seed": "payment", "neighbor": "amount", "weight": 1, "reason": "shared scope"},
        {"seed": "payment", "neighbor": "total", "weight": 1, "reason": "shared file"},
        {"seed": "payment", "neighbor": "total", "weight": 1, "reason": "shared scope"},
    ]
