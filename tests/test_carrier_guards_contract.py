"""Optional normalized path scope and carrier alias contracts for guards."""

import asyncio
from dataclasses import replace

import pytest
from fastmcp import Client

from otter_kr.operation_registry import OperationContext, ResearchRequest
from otter_kr.server import OPERATION_REGISTRY, create_server
from tests.support import git_repository, write_python


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_guards_discovery_retains_carrier_and_nullable_optional_path():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                tool for tool in await client.list_tools() if tool.name == "python_carrier_guards"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Find Python carrier guards"
    assert tool.description == "Find guards for a Python carrier, optionally scoped to a path."
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "carrier": {"type": "string"},
            "path": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
        },
        "required": ["repository_root", "carrier"],
    }


@pytest.mark.parametrize("tool", ["python_carrier_guards", "research"])
@pytest.mark.parametrize(
    ("path", "scoped"),
    [
        ({}, False),
        ({"path": None}, False),
        ({"path": " ./pkg//a.py "}, True),
    ],
)
def test_guards_preserves_unbounded_and_normalized_file_scopes(tmp_path, tool, path, scoped):
    write_python(tmp_path, "pkg/a.py", "if item.kind == 'open':\n    item.run()\n")
    write_python(tmp_path, "pkg/b.py", "if item.kind == 'closed':\n    item.finish()\n")
    write_python(tmp_path, "broken.py", "def broken(:\n")
    git_repository(tmp_path, "pkg", "broken.py")
    arguments = {"repository_root": str(tmp_path), **path}
    if tool == "research":
        arguments.update(
            operation="python.carrier_guards",
            term="item",
            since_unix_time=0,
            limit=-1,
            detail="ignored",
        )
    else:
        arguments["carrier"] = "item"

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["status"] == "ok"
    assert result.data["operation"] == "python.carrier_guards"
    assert result.data["query"] == {"repository_root": str(tmp_path), "term": "item"}
    data = result.data["data"]
    assert data["language"] == "python"
    assert data["carrier"] == "item"
    assert data["path_bound"] == (["pkg/a.py"] if scoped else None)
    assert [row["path"] for row in data["occurrences"]] == (
        ["pkg/a.py"] if scoped else ["pkg/a.py", "pkg/b.py"]
    )
    assert [row["path"] for row in data["warnings"]] == ([] if scoped else ["broken.py"])


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ({}, None),
        ({"path": None}, None),
        ({"path": " ./pkg//a.py "}, ("pkg/a.py",)),
        ({"path": " . "}, (".",)),
    ],
)
def test_guards_always_forwards_the_normalized_paths_keyword(path, expected):
    def analyzer(repository, carrier, **scope):
        return carrier, scope

    def execute(operation, command, **query):
        assert operation == "python.carrier_guards"
        assert query == {"term": "item"}
        return command.execute()

    def unexpected(*args, **kwargs):
        pytest.fail("Guards should use direct operation execution.")

    context = OperationContext(
        run=execute,
        query_run=unexpected,
        bounded=unexpected,
        reject=unexpected,
        unimplemented=unexpected,
    )
    specification = replace(OPERATION_REGISTRY.find("python.carrier_guards"), analyzer=analyzer)
    result = specification.execute(
        ResearchRequest.create(
            "/unused", "python.carrier_guards", term="item", since_unix_time=0, limit=-1, **path
        ),
        context,
    )

    assert result == ("item", {"paths": expected})


@pytest.mark.parametrize("term", [{}, {"term": None}])
def test_guards_missing_carrier_rejects_before_unsafe_scope_and_execution(term, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("A missing carrier reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke(
        "research",
        {
            "repository_root": "/unused",
            "operation": "python.carrier_guards",
            **term,
            "path": "../a.py",
            "since_unix_time": 0,
            "limit": -1,
            "detail": "ignored",
        },
    )

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.carrier_guards",
        "query": {"repository_root": "/unused"},
        "error": {
            "code": "invalid_query",
            "message": "A carrier name is required for python.carrier_guards.",
        },
    }


@pytest.mark.parametrize("tool", ["python_carrier_guards", "research"])
@pytest.mark.parametrize("path", ["", "   ", "/a.py", "../a.py", "pkg/../a.py"])
def test_guards_rejects_unsafe_or_empty_scope_before_repository_execution(tool, path, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid scope reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    arguments = {"repository_root": "/unused", "path": path}
    if tool == "research":
        arguments.update(
            operation="python.carrier_guards",
            term="item",
            since_unix_time=0,
            limit=-1,
            detail="ignored",
        )
    else:
        arguments["carrier"] = "item"

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.carrier_guards",
        "query": {"repository_root": "/unused", "term": "item"},
        "error": {
            "code": "invalid_query",
            "message": "path must be a repository-relative path without '..'.",
        },
    }


@pytest.mark.parametrize("tool", ["python_carrier_guards", "research"])
def test_guards_unsafe_path_precedes_empty_carrier_analysis(tool, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid scope reached carrier analysis.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    arguments = {"repository_root": "/unused", "path": "../a.py"}
    arguments.update(
        {"operation": "python.carrier_guards", "term": ""}
        if tool == "research"
        else {"carrier": ""}
    )

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {"repository_root": "/unused", "term": ""}
    assert result.data["error"] == {
        "code": "invalid_query",
        "message": "path must be a repository-relative path without '..'.",
    }


@pytest.mark.parametrize("tool", ["python_carrier_guards", "research"])
@pytest.mark.parametrize("missing_repository", [False, True])
def test_guards_empty_carrier_retains_analyzer_validation_order(tmp_path, tool, missing_repository):
    repository = tmp_path / "missing" if missing_repository else tmp_path
    arguments = {"repository_root": str(repository)}
    arguments.update(
        {"operation": "python.carrier_guards", "term": "", "detail": "ignored"}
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
        else "A non-empty carrier identifier is required.",
    }


@pytest.mark.parametrize("tool", ["python_carrier_guards", "research"])
def test_guards_repository_failure_does_not_echo_scope_or_unused_fields(tmp_path, tool):
    repository = str(tmp_path / "missing")
    arguments = {"repository_root": repository, "path": " ./pkg//a.py "}
    if tool == "research":
        arguments.update(
            operation="python.carrier_guards",
            term="item",
            since_unix_time=0,
            limit=-1,
            detail="ignored",
        )
    else:
        arguments["carrier"] = "item"

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {"repository_root": repository, "term": "item"}
    assert result.data["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {repository}",
    }


@pytest.mark.parametrize(
    ("fields", "error_type"),
    [
        ({}, "missing_argument"),
        ({"carrier": None}, "string_type"),
        ({"carrier": "item", "path": []}, "string_type"),
        ({"carrier": "item", "term": "extra"}, "unexpected_keyword_argument"),
    ],
)
def test_guards_rejects_bad_typed_arguments_before_execution(fields, error_type, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid transport request reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke("python_carrier_guards", {"repository_root": "/unused", **fields})

    assert result.is_error
    assert result.structured_content is None
    assert f"type={error_type}" in result.content[0].text
