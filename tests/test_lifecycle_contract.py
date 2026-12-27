"""Optional history bounds and carrier binding for lifecycle catalog migration."""

import asyncio
from dataclasses import replace

import pytest
from fastmcp import Client

from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.server import OPERATION_REGISTRY, create_server
from tests.support import git_commit, git_repository, write_python


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_lifecycle_discovery_retains_carrier_and_nullable_optional_bounds():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                tool for tool in await client.list_tools() if tool.name == "python_object_lifecycle"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Trace a Python object lifecycle"
    assert tool.description == "Trace a bounded Python object lifecycle for a carrier name."
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "carrier": {"type": "string"},
            "since_unix_time": {"anyOf": [{"type": "integer"}, {"type": "null"}], "default": None},
            "limit": {"anyOf": [{"type": "integer"}, {"type": "null"}], "default": None},
        },
        "required": ["repository_root", "carrier"],
    }


@pytest.mark.parametrize("tool", ["python_object_lifecycle", "research"])
@pytest.mark.parametrize(
    ("bounds", "bounded"),
    [
        ({}, False),
        ({"since_unix_time": None, "limit": None}, False),
        ({"since_unix_time": 1, "limit": 1}, True),
    ],
)
def test_lifecycle_binds_carrier_and_selects_optional_history(tmp_path, tool, bounds, bounded):
    write_python(tmp_path, "owner.py", "value = 1\n")
    git_repository(tmp_path, "owner.py")
    git_commit(tmp_path, "Initial source")
    arguments = {"repository_root": str(tmp_path), **bounds}
    if tool == "research":
        arguments.update(
            operation="python.object_lifecycle",
            term="item",
            detail="ignored",
            left_path="ignored.py",
        )
    else:
        arguments["carrier"] = "item"

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["status"] == "ok"
    assert result.data["operation"] == "python.object_lifecycle"
    assert result.data["query"] == {
        "repository_root": str(tmp_path),
        "term": "item",
        **({"since_unix_time": 1, "limit": 1} if bounded else {}),
    }
    data = result.data["data"]
    assert {key: value for key, value in data.items() if key != "history_evidence"} == {
        "language": "python",
        "carrier": "item",
        "files_scanned": 1,
        "constructions": [],
        "operations": [],
        "operation_groups": [],
        "transitions": [],
        "aliases": [],
        "boundaries": [],
        "parse_failures": [],
    }
    if bounded:
        assert data["history_evidence"]["since_unix_time"] == 1
        assert data["history_evidence"]["limit"] == 1
        assert data["history_evidence"]["commit_count"] == 1
        assert [row["path"] for row in data["history_evidence"]["files"]] == ["owner.py"]
    else:
        assert data["history_evidence"] is None


@pytest.mark.parametrize("term", [{}, {"term": None}])
def test_lifecycle_missing_carrier_rejects_before_bounds_and_repository_access(term, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("A missing carrier reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke(
        "research",
        {
            "repository_root": "/unused",
            "operation": "python.object_lifecycle",
            **term,
            "since_unix_time": 0,
            "limit": -1,
            "detail": "ignored",
        },
    )

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.object_lifecycle",
        "query": {"repository_root": "/unused"},
        "error": {
            "code": "invalid_query",
            "message": "A carrier name is required for python.object_lifecycle.",
        },
    }


@pytest.mark.parametrize("tool", ["python_object_lifecycle", "research"])
@pytest.mark.parametrize(
    ("bounds", "field"),
    [
        ({"since_unix_time": 1}, "limit"),
        ({"limit": 1}, "since_unix_time"),
        ({"since_unix_time": 0, "limit": 1}, "since_unix_time"),
        ({"since_unix_time": 1, "limit": 0}, "limit"),
        ({"since_unix_time": -1, "limit": -2}, "since_unix_time"),
        ({"since_unix_time": None, "limit": 1}, "since_unix_time"),
        ({"since_unix_time": 1, "limit": None}, "limit"),
        ({"since_unix_time": 0}, "since_unix_time"),
        ({"limit": 0}, "since_unix_time"),
    ],
)
def test_lifecycle_partial_and_invalid_bounds_select_history_admission(
    tool, bounds, field, monkeypatch
):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("Invalid bounds reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    arguments = {"repository_root": "/unused", **bounds}
    if tool == "research":
        arguments.update(operation="python.object_lifecycle", term="item", detail="ignored")
    else:
        arguments["carrier"] = "item"

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.object_lifecycle",
        "query": {
            "repository_root": "/unused",
            "term": "item",
            **{key: value for key, value in bounds.items() if value is not None},
        },
        "error": {
            "code": "invalid_query",
            "message": f"A positive {field} is required for python.object_lifecycle.",
        },
    }


@pytest.mark.parametrize("tool", ["python_object_lifecycle", "research"])
@pytest.mark.parametrize("missing_repository", [False, True])
def test_lifecycle_empty_carrier_preserves_analyzer_validation_order(
    tmp_path, tool, missing_repository
):
    repository = tmp_path / "missing" if missing_repository else tmp_path
    arguments = {"repository_root": str(repository)}
    arguments.update(
        {"operation": "python.object_lifecycle", "term": "", "detail": "ignored"}
        if tool == "research"
        else {"carrier": ""}
    )

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {"repository_root": str(repository), "term": ""}
    assert result.data["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {repository}"
        if missing_repository
        else "Carrier must be a Python identifier",
    }


@pytest.mark.parametrize("tool", ["python_object_lifecycle", "research"])
def test_lifecycle_invalid_bounds_precede_empty_carrier_analysis(tool, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("Invalid bounds reached carrier analysis.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    arguments = {"repository_root": "/unused", "since_unix_time": 0, "limit": 0}
    arguments.update(
        {"operation": "python.object_lifecycle", "term": ""}
        if tool == "research"
        else {"carrier": ""}
    )

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {
        "repository_root": "/unused",
        "term": "",
        "since_unix_time": 0,
        "limit": 0,
    }
    assert result.data["error"] == {
        "code": "invalid_query",
        "message": "A positive since_unix_time is required for python.object_lifecycle.",
    }


@pytest.mark.parametrize(
    ("bounds", "route", "expected"),
    [
        ({}, "unbounded", {}),
        ({"since_unix_time": None, "limit": None}, "unbounded", {}),
        ({"since_unix_time": 1, "limit": 2}, "bounded", {"since_unix_time": 1, "limit": 2}),
        ({"limit": 0}, "bounded", {"since_unix_time": None, "limit": 0}),
    ],
)
def test_lifecycle_omits_history_keywords_only_when_both_bounds_are_absent(bounds, route, expected):
    def analyzer(repository, carrier, **history):
        return carrier, history

    def execute(selected):
        def run(operation, command, **query):
            return selected, command.execute(), query

        return run

    def unexpected(*args, **kwargs):
        pytest.fail("An admitted carrier should reach the selected execution service.")

    context = OperationContext(
        run=execute("unbounded"),
        query_run=unexpected,
        bounded=execute("bounded"),
        reject=unexpected,
        unimplemented=unexpected,
    )
    specification = replace(OPERATION_REGISTRY.find("python.object_lifecycle"), analyzer=analyzer)
    result = specification.execute(
        ResearchRequest.create("/unused", "python.object_lifecycle", term="item", **bounds),
        context,
    )

    assert result == (route, ("item", expected), {"term": "item", **expected})


@pytest.mark.parametrize(
    ("fields", "error_type"),
    [
        ({}, "missing_argument"),
        ({"carrier": None}, "string_type"),
        ({"carrier": "item", "since_unix_time": "bad"}, "int_parsing"),
        ({"carrier": "item", "term": "extra"}, "unexpected_keyword_argument"),
    ],
)
def test_lifecycle_rejects_bad_typed_arguments_before_execution(fields, error_type, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid transport request reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke("python_object_lifecycle", {"repository_root": "/unused", **fields})

    assert result.is_error
    assert result.structured_content is None
    assert f"type={error_type}" in result.content[0].text
