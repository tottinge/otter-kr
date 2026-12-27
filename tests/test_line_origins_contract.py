"""Revision aliases, line ordering, and failure policies for line origins."""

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


def test_origins_discovery_exposes_revision_and_an_unconstrained_line_list():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                tool for tool in await client.list_tools() if tool.name == "git_line_origins"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Find Git line origins"
    assert (
        tool.description
        == "Find line origins at a Git revision for a repository-relative path and line list."
    )
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "revision": {"type": "string"},
            "path": {"type": "string"},
            "lines": {"type": "array", "items": {"type": "integer"}},
        },
        "required": ["repository_root", "revision", "path", "lines"],
    }


@pytest.mark.parametrize("tool", ["git_line_origins", "research"])
def test_origins_preserves_full_rows_order_duplicates_and_unavailable_lines(tmp_path, tool):
    write_python(tmp_path, "owner.py", "first = 1\nsecond = 2\n")
    git_repository(tmp_path, "owner.py")
    commit = git_commit(tmp_path, "Initial lines")
    arguments = {"repository_root": str(tmp_path), "path": "owner.py", "lines": [2, 1, 2, 99]}
    if tool == "research":
        arguments.update(
            operation="git.line_origins", term="HEAD", since_unix_time=0, limit=-1, detail="ignored"
        )
    else:
        arguments["revision"] = "HEAD"

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "ok",
        "operation": "git.line_origins",
        "query": {"repository_root": str(tmp_path), "term": "HEAD"},
        "data": {
            "revision": "HEAD",
            "path": "owner.py",
            "origins": [
                {
                    "path": "owner.py",
                    "line": line,
                    "text": text,
                    "origin_commit": commit,
                    "status": "resolved",
                    "revision": "HEAD",
                    "source_line": line,
                    "source_span": 1,
                }
                for line, text in [(2, "second = 2"), (1, "first = 1"), (2, "second = 2")]
            ]
            + [
                {
                    "path": "owner.py",
                    "line": 99,
                    "text": "",
                    "origin_commit": None,
                    "status": "unavailable",
                    "revision": "HEAD",
                    "source_line": None,
                    "source_span": None,
                }
            ],
        },
    }


@pytest.mark.parametrize("tool", ["git_line_origins", "research"])
def test_origins_missing_repository_remains_an_unavailable_row(tmp_path, tool):
    repository = str(tmp_path / "missing")
    arguments = {"repository_root": repository, "path": "owner.py", "lines": [1]}
    if tool == "research":
        arguments.update(operation="git.line_origins", term="HEAD", detail="ignored")
    else:
        arguments["revision"] = "HEAD"

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "ok",
        "operation": "git.line_origins",
        "query": {"repository_root": repository, "term": "HEAD"},
        "data": {
            "revision": "HEAD",
            "path": "owner.py",
            "origins": [
                {
                    "path": "owner.py",
                    "line": 1,
                    "text": "",
                    "origin_commit": None,
                    "status": "unavailable",
                    "revision": "HEAD",
                    "source_line": None,
                    "source_span": None,
                }
            ],
        },
    }


@pytest.mark.parametrize(
    ("fields", "term"),
    [
        ({}, None),
        ({"term": None, "path": "owner.py", "lines": [1]}, None),
        ({"term": "HEAD", "lines": [1]}, "HEAD"),
        ({"term": "HEAD", "path": None, "lines": [1]}, "HEAD"),
        ({"term": "HEAD", "path": "owner.py"}, "HEAD"),
        ({"term": "HEAD", "path": "owner.py", "lines": None}, "HEAD"),
        ({"term": "HEAD", "path": "owner.py", "lines": []}, "HEAD"),
        ({"term": "", "path": "owner.py", "lines": []}, ""),
    ],
)
def test_origins_rejects_missing_legacy_input_before_execution(fields, term, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("A missing query field reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke(
        "research",
        {
            "repository_root": "/unused",
            "operation": "git.line_origins",
            **fields,
            "since_unix_time": 0,
            "limit": -1,
            "detail": "ignored",
        },
    )

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.line_origins",
        "query": {"repository_root": "/unused", **({"term": term} if term is not None else {})},
        "error": {
            "code": "invalid_query",
            "message": "term, path, and at least one line are required for git.line_origins.",
        },
    }


def test_origins_keeps_nonpositive_lines_in_the_admitted_query_object():
    def analyzer(repository, query):
        return repository, query.revision, query.path, query.lines

    def unexpected(*args, **kwargs):
        pytest.fail("The query should use direct operation execution.")

    def execute(operation, command, **query):
        assert operation == "git.line_origins"
        assert query == {"term": "HEAD"}
        return command.execute()

    context = OperationContext(
        run=execute,
        query_run=unexpected,
        bounded=unexpected,
        reject=unexpected,
        unimplemented=unexpected,
    )
    specification = replace(OPERATION_REGISTRY.find("git.line_origins"), analyzer=analyzer)
    result = specification.execute(
        ResearchRequest.create(
            "/unused", "git.line_origins", term="HEAD", path="owner.py", lines=[0, -1, 0]
        ),
        context,
    )

    assert result == (Path("/unused"), "HEAD", "owner.py", (0, -1, 0))


@pytest.mark.parametrize("tool", ["git_line_origins", "research"])
@pytest.mark.parametrize(
    ("revision", "path", "message"),
    [
        ("", "/owner.py", "paths must be repository-relative: /owner.py"),
        ("HEAD", "pkg//owner.py", "paths must be repository-relative: pkg//owner.py"),
        ("", "owner.py", "revision must be a Git revision name, SHA, or simple parent selector."),
    ],
)
def test_origins_preserves_adapter_path_then_revision_errors(
    tool, revision, path, message, monkeypatch
):
    def unexpected_git(*args, **kwargs):
        pytest.fail("Invalid adapter inputs should not invoke Git.")

    monkeypatch.setattr("otter_kr.git_cli_history.GitCliHistory._run", unexpected_git)
    arguments = {"repository_root": "/unused", "path": path, "lines": [1]}
    if tool == "research":
        arguments.update(operation="git.line_origins", term=revision, detail="ignored")
    else:
        arguments["revision"] = revision

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.line_origins",
        "query": {"repository_root": "/unused", "term": revision},
        "error": {"code": "invalid_query", "message": message},
    }


@pytest.mark.parametrize(
    ("fields", "error_type"),
    [
        ({"path": "owner.py", "lines": [1]}, "missing_argument"),
        ({"revision": None, "path": "owner.py", "lines": [1]}, "string_type"),
        ({"revision": "HEAD", "path": "owner.py", "lines": None}, "list_type"),
        ({"revision": "HEAD", "path": "owner.py", "lines": ["bad"]}, "int_parsing"),
        (
            {"revision": "HEAD", "term": "other", "path": "owner.py", "lines": [1]},
            "unexpected_keyword_argument",
        ),
    ],
)
def test_origins_rejects_bad_typed_arguments_before_execution(fields, error_type, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid transport request reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke("git_line_origins", {"repository_root": "/unused", **fields})

    assert result.is_error
    assert result.structured_content is None
    assert f"type={error_type}" in result.content[0].text
