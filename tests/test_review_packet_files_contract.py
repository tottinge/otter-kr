"""Path-list admission and query echoes for multi-file review packets."""

import asyncio
from dataclasses import replace
from pathlib import Path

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


def test_files_discovery_retains_required_list_without_schema_length_constraints():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                tool for tool in await client.list_tools() if tool.name == "git_review_packet_files"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Build a multi-file review packet"
    assert tool.description == "Build a bounded review packet focused on repository-relative files."
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "paths": {"type": "array", "items": {"type": "string"}},
            "since_unix_time": {"type": "integer"},
            "limit": {"type": "integer"},
        },
        "required": ["repository_root", "paths", "since_unix_time", "limit"],
    }


@pytest.mark.parametrize("tool", ["git_review_packet_files", "research"])
@pytest.mark.parametrize("paths", [["b.py", "a.py"], ["a.py", "a.py"]])
def test_files_retains_scope_order_and_duplicates_without_echoing_paths(tmp_path, tool, paths):
    write_python(tmp_path, "a.py", "def a(): return 1\n")
    write_python(tmp_path, "b.py", "def b(): return 2\n")
    git_repository(tmp_path, "a.py", "b.py")
    git_commit(tmp_path, "Initial files")
    arguments = {"repository_root": str(tmp_path), "paths": paths, "since_unix_time": 1, "limit": 2}
    if tool == "research":
        arguments.update(operation="git.review_packet.files", term="ignored", detail="ignored")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["status"] == "ok"
    assert result.data["operation"] == "git.review_packet.files"
    assert result.data["query"] == {
        "repository_root": str(tmp_path),
        "since_unix_time": 1,
        "limit": 2,
    }
    assert result.data["data"]["scope"]["paths"] == paths
    assert [row["path"] for row in result.data["data"]["names"]] == sorted(set(paths))
    assert {row["path"] for row in result.data["data"]["history"]["files"]} == set(paths)


def test_files_admits_eight_paths_and_binds_the_original_tuple():
    paths = [f"{index}.py" for index in range(8)]

    def analyzer(repository, *, paths, since_unix_time, limit):
        return repository, paths, since_unix_time, limit

    def unexpected(*args, **kwargs):
        pytest.fail("An admitted list should use bounded execution.")

    def execute(operation, command, **query):
        assert operation == "git.review_packet.files"
        assert query == {"since_unix_time": 1, "limit": 2}
        return command.execute()

    context = OperationContext(
        run=unexpected,
        query_run=unexpected,
        bounded=execute,
        reject=unexpected,
        unimplemented=unexpected,
    )
    specification = replace(OPERATION_REGISTRY.find("git.review_packet.files"), analyzer=analyzer)
    result = specification.execute(
        ResearchRequest.create(
            "/unused", "git.review_packet.files", paths=paths, since_unix_time=1, limit=2
        ),
        context,
    )

    assert result == (Path("/unused"), tuple(paths), 1, 2)


@pytest.mark.parametrize("tool", ["git_review_packet_files", "research"])
@pytest.mark.parametrize(
    ("paths", "message"),
    [
        ([], "paths must contain 1 to 8 repository-relative files."),
        ([""] * 9, "paths must contain 1 to 8 repository-relative files."),
        ([""], "paths must be repository-relative without '..'."),
        (["/a.py"], "paths must be repository-relative without '..'."),
        (["../a.py"], "paths must be repository-relative without '..'."),
        (["a\\b.py"], "paths must be repository-relative without '..'."),
    ],
)
def test_files_rejects_count_then_path_errors_before_bounds_and_execution(
    tool, paths, message, monkeypatch
):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid path list reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    arguments = {"repository_root": "/unused", "paths": paths, "since_unix_time": 0, "limit": -1}
    if tool == "research":
        arguments.update(operation="git.review_packet.files", term="ignored", detail="ignored")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.review_packet.files",
        "query": {"repository_root": "/unused"},
        "error": {"code": "invalid_query", "message": message},
    }


@pytest.mark.parametrize("paths", [{}, {"paths": None}])
def test_files_rejects_missing_legacy_list_without_echoing_bounds(paths, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("A missing path list reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke(
        "research",
        {
            "repository_root": "/unused",
            "operation": "git.review_packet.files",
            **paths,
            "since_unix_time": 0,
            "limit": -1,
            "detail": "ignored",
        },
    )

    assert not result.is_error
    assert result.data["query"] == {"repository_root": "/unused"}
    assert result.data["error"] == {
        "code": "invalid_query",
        "message": "paths must contain 1 to 8 repository-relative files.",
    }


@pytest.mark.parametrize("tool", ["git_review_packet_files", "research"])
@pytest.mark.parametrize(
    ("bounds", "field"),
    [
        ({"since_unix_time": 0, "limit": 0}, "since_unix_time"),
        ({"since_unix_time": 1, "limit": 0}, "limit"),
    ],
)
def test_files_valid_list_retains_bound_error_echoes(tool, bounds, field, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("Invalid bounds reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    arguments = {"repository_root": "/unused", "paths": ["a.py"], **bounds}
    if tool == "research":
        arguments.update(operation="git.review_packet.files", term="ignored", detail="ignored")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {"repository_root": "/unused", **bounds}
    assert result.data["error"] == {
        "code": "invalid_query",
        "message": f"A positive {field} is required for git.review_packet.files.",
    }


@pytest.mark.parametrize("tool", ["git_review_packet_files", "research"])
def test_files_preserves_repository_error_query_projection(tmp_path, tool):
    repository = str(tmp_path / "missing")
    arguments = {"repository_root": repository, "paths": ["a.py"], "since_unix_time": 1, "limit": 2}
    if tool == "research":
        arguments.update(operation="git.review_packet.files", term="ignored", detail="ignored")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == {"repository_root": repository, "since_unix_time": 1, "limit": 2}
    assert result.data["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {repository}",
    }


@pytest.mark.parametrize(
    ("fields", "error_type"),
    [
        ({}, "missing_argument"),
        ({"paths": None}, "list_type"),
        ({"paths": "a.py"}, "list_type"),
        ({"paths": [1]}, "string_type"),
    ],
)
def test_files_rejects_bad_typed_lists_before_execution(fields, error_type, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid transport request reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke(
        "git_review_packet_files",
        {"repository_root": "/unused", "since_unix_time": 1, "limit": 2, **fields},
    )

    assert result.is_error
    assert result.structured_content is None
    assert f"type={error_type}" in result.content[0].text
