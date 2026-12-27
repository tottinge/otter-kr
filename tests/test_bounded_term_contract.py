"""Bounded selectors retain aliases, missing-value precedence, and query projection."""

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.server import OPERATION_REGISTRY, create_server
from tests.support import git_commit, git_repository, write_python

OPERATIONS = [
    ("git.topic_walk", "commit", "A commit reference is required for git.topic_walk.", "HEAD"),
    ("git.topic_family", "commit", "A commit reference is required for git.topic_family.", "HEAD"),
    ("python.term_change_evidence", "term", "A term is required.", "value"),
    (
        "git.review_packet.revision",
        "revision",
        "A commit reference is required for git.review_packet.revision.",
        "HEAD",
    ),
    (
        "python.external_field_rules.history",
        "carrier",
        "A carrier name is required for python.external_field_rules.history.",
        "value",
    ),
    (
        "python.neighborhood.historical",
        "seed",
        "A seed is required for python.neighborhood.historical.",
        "value",
    ),
]


def invoke(operation, typed, arguments):
    async def call():
        async with Client(create_server()) as client:
            if typed:
                return await client.call_tool(operation.replace(".", "_"), arguments)
            return await client.call_tool("research", {"operation": operation, **arguments})

    return asyncio.run(call()).data


@pytest.mark.parametrize("operation,selector,missing,value", OPERATIONS)
def test_bounded_term_discovery_preserves_required_selector_alias(
    operation, selector, missing, value
):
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
            selector: {"type": "string"},
            "since_unix_time": {"type": "integer"},
            "limit": {"type": "integer"},
        },
        "required": ["repository_root", selector, "since_unix_time", "limit"],
    }


@pytest.mark.parametrize("operation,selector,missing,value", OPERATIONS)
@pytest.mark.parametrize("term", [{}, {"term": None}])
def test_bounded_term_missing_selector_discards_bounds_and_unused_fields(
    operation, selector, missing, value, term
):
    response = invoke(
        operation,
        False,
        {
            "repository_root": "/unused",
            "since_unix_time": 0,
            "limit": 0,
            "path": "ignored",
            "detail": "ignored",
            **term,
        },
    )
    assert response["status"] == "rejected"
    assert response["error"] == {"code": "invalid_query", "message": missing}
    assert response["query"] == {"repository_root": "/unused"}


@pytest.mark.parametrize("operation,selector,missing,value", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
@pytest.mark.parametrize(
    "term,since,limit,field",
    [
        ("selected", 0, 0, "since_unix_time"),
        ("selected", 1, 0, "limit"),
        ("", 0, 0, "since_unix_time"),
    ],
)
def test_bounded_term_admits_empty_selector_then_checks_bounds(
    operation, selector, missing, value, typed, term, since, limit, field
):
    response = invoke(
        operation,
        typed,
        {
            "repository_root": "/unused",
            selector if typed else "term": term,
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
        "term": term,
        "since_unix_time": since,
        "limit": limit,
    }


@pytest.mark.parametrize("operation,selector,missing,value", OPERATIONS)
@pytest.mark.parametrize("term", ["selected", ""])
def test_bounded_term_binds_selector_and_only_its_bounds(operation, selector, missing, value, term):
    def analyzer(repository, selected, *, since_unix_time, limit):
        return repository, selected, since_unix_time, limit

    def bounded(name, command, **query):
        assert name == operation
        assert query == {"term": term, "since_unix_time": 1, "limit": 2}
        return command.execute()

    def unexpected(*args, **kwargs):
        pytest.fail("Bounded selectors should use bounded execution.")

    context = OperationContext(unexpected, unexpected, bounded, unexpected, unexpected)
    definition = replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer)
    request = ResearchRequest.create(
        "/unused",
        operation,
        term=term,
        since_unix_time=1,
        limit=2,
        detail="ignored",
        path="ignored",
    )
    assert definition.execute(request, context) == (Path("/unused"), term, 1, 2)


@pytest.mark.parametrize("operation,selector,missing,value", OPERATIONS)
@pytest.mark.parametrize("typed", [False, True])
def test_bounded_term_runs_real_analyzers(tmp_path, operation, selector, missing, value, typed):
    write_python(tmp_path, "sample.py", "value = 1\n")
    git_repository(tmp_path, "sample.py")
    commit = git_commit(tmp_path, "initial", "sample.py")
    if value == "HEAD":
        value = commit
    response = invoke(
        operation,
        typed,
        {
            "repository_root": str(tmp_path),
            selector if typed else "term": value,
            "since_unix_time": 1,
            "limit": 2,
        },
    )
    assert response["status"] == "ok"
    assert response["operation"] == operation
    assert response["query"] == {
        "repository_root": str(tmp_path),
        "term": value,
        "since_unix_time": 1,
        "limit": 2,
    }
    assert response["data"]
