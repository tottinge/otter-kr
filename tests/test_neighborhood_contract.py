"""Public seed/term binding and error contracts for neighborhood migration."""

import asyncio
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_neighborhood_discovery_uses_seed_without_exposing_legacy_term():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                tool for tool in await client.list_tools() if tool.name == "python_neighborhood"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Find a Python neighborhood"
    assert tool.description == "Find the Python neighborhood around a seed."
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {"repository_root": {"type": "string"}, "seed": {"type": "string"}},
        "required": ["repository_root", "seed"],
    }


@pytest.mark.parametrize("tool", ["python_neighborhood", "research"])
def test_neighborhood_binds_seed_and_preserves_legacy_query_echo(tmp_path: Path, tool):
    write_python(tmp_path, "owner.py", "payment = 1\n")
    git_repository(tmp_path, "owner.py")
    arguments = {"repository_root": str(tmp_path)}
    if tool == "research":
        arguments.update(
            operation="python.neighborhood",
            term="payment",
            since_unix_time=1,
            limit=2,
            left_path="unused.py",
            detail="unused",
        )
    else:
        arguments["seed"] = "payment"

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "ok",
        "operation": "python.neighborhood",
        "query": {
            "repository_root": str(tmp_path),
            "term": "payment",
            **({"detail": "unused"} if tool == "research" else {}),
        },
        "data": {
            "language": "python",
            "seed": "payment",
            "files_scanned": 1,
            "nodes": [
                {
                    "name": "payment",
                    "occurrence_count": 1,
                    "locations": [{"path": "owner.py", "line": 1, "column": 0}],
                }
            ],
            "edges": [
                {
                    "seed": "payment",
                    "neighbor": "payment",
                    "weight": 1,
                    "discovery_pass": "exact",
                    "reason": "exact identifier match",
                }
            ],
            "parse_failures": [],
        },
    }


@pytest.mark.parametrize("term", [{}, {"term": None}])
def test_missing_legacy_seed_rejects_before_repository_access(term, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("A missing seed reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)

    result = invoke(
        "research",
        {
            "repository_root": "/unused",
            "operation": "python.neighborhood",
            **term,
            "since_unix_time": 0,
            "limit": -1,
            "left_path": "a.py",
            "right_path": "b.py",
            "detail": "unused",
            "path": "ignored.py",
            "paths": ["ignored.py"],
            "lines": [1],
            "terms": ["ignored"],
        },
    )

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.neighborhood",
        "query": {
            "repository_root": "/unused",
            "since_unix_time": 0,
            "limit": -1,
            "left_path": "a.py",
            "right_path": "b.py",
            "detail": "unused",
        },
        "error": {
            "code": "invalid_query",
            "message": "A seed is required for python.neighborhood.",
        },
    }


@pytest.mark.parametrize("tool", ["python_neighborhood", "research"])
@pytest.mark.parametrize("missing_repository", [False, True])
def test_empty_seed_retains_existing_validation_order_and_error_policy(
    tmp_path, tool, missing_repository
):
    repository = tmp_path / "missing" if missing_repository else tmp_path
    arguments = {"repository_root": str(repository)}
    arguments.update(
        {"operation": "python.neighborhood", "term": ""} if tool == "research" else {"seed": ""}
    )

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.neighborhood",
        "query": {"repository_root": str(repository), "term": ""},
        "error": {
            "code": "not_a_repository",
            "message": f"Repository is not a directory: {repository}"
            if missing_repository
            else "Seed must contain at least one letter or number",
        },
    }


@pytest.mark.parametrize("tool", ["python_neighborhood", "research"])
def test_neighborhood_repository_rejection_preserves_compatibility_overrides(tmp_path, tool):
    repository = str(tmp_path / "missing")
    arguments = {"repository_root": repository}
    if tool == "research":
        arguments.update(
            operation="python.neighborhood",
            term="payment",
            since_unix_time=1,
            limit=2,
            detail="unused",
        )
    else:
        arguments["seed"] = "payment"

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {
        "repository_root": repository,
        "term": "payment",
        **({"since_unix_time": 1, "limit": 2, "detail": "unused"} if tool == "research" else {}),
    }
    assert result.data["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {repository}",
    }


@pytest.mark.parametrize(
    ("arguments", "error_type"),
    [
        ({"repository_root": "/unused"}, "missing_argument"),
        ({"repository_root": "/unused", "seed": None}, "string_type"),
        ({"repository_root": "/unused", "seed": 1}, "string_type"),
        ({"repository_root": "/unused", "term": "payment"}, "unexpected_keyword_argument"),
        (
            {"repository_root": "/unused", "seed": "payment", "term": "other"},
            "unexpected_keyword_argument",
        ),
    ],
)
def test_neighborhood_rejects_bad_typed_arguments_before_execution(
    arguments, error_type, monkeypatch
):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid transport request reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)

    result = invoke("python_neighborhood", arguments)

    assert result.is_error
    assert result.structured_content is None
    assert f"type={error_type}" in result.content[0].text
