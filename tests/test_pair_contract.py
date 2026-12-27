"""Path-pair admission and bound-query contracts for the catalog migration."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_commit, git_repository, write_python


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_pair_discovery_retains_two_required_paths_and_integer_bounds():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                tool for tool in await client.list_tools() if tool.name == "git_cochange_pair"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Compare two co-changing files"
    assert (
        tool.description
        == "Compare co-change evidence for two repository-relative paths within bounded history."
    )
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "left_path": {"type": "string"},
            "right_path": {"type": "string"},
            "since_unix_time": {"type": "integer"},
            "limit": {"type": "integer"},
        },
        "required": ["repository_root", "left_path", "right_path", "since_unix_time", "limit"],
    }


@pytest.mark.parametrize("tool", ["git_cochange_pair", "research"])
@pytest.mark.parametrize("reverse", [False, True])
def test_pair_retains_requested_path_order_and_canonical_evidence(tmp_path, tool, reverse):
    write_python(tmp_path, "a.py", "a = 1\n")
    write_python(tmp_path, "b.py", "b = 1\n")
    git_repository(tmp_path, "a.py", "b.py")
    commit = git_commit(tmp_path, "Change both")
    left, right = ("b.py", "a.py") if reverse else ("a.py", "b.py")
    query = {
        "repository_root": str(tmp_path),
        "left_path": left,
        "right_path": right,
        "since_unix_time": 1,
        "limit": 2,
    }
    arguments = dict(query)
    if tool == "research":
        arguments.update(operation="git.cochange.pair", term="ignored", detail="ignored")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["status"] == "ok"
    assert result.data["operation"] == "git.cochange.pair"
    assert result.data["query"] == query
    data = result.data["data"]
    assert (data["left_path"], data["right_path"]) == (left, right)
    assert data["since_unix_time"] == 1
    assert data["limit"] == 2
    assert data["commit_count"] == 1
    assert data["eligible_commit_count"] == 1
    assert data["excluded_single_file_commits"] == 0
    assert data["truncated"] is False
    assert data["pair"] == {
        "left_path": "a.py",
        "right_path": "b.py",
        "score": 1.0,
        "commit_count": 1,
        "contributing_commits": [commit],
    }


@pytest.mark.parametrize(
    "paths",
    [
        {},
        {"left_path": "a.py"},
        {"right_path": "b.py"},
        {"left_path": None, "right_path": "b.py"},
        {"left_path": "a.py", "right_path": None},
    ],
)
def test_missing_pair_paths_reject_before_bounds_and_execution(paths, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("Missing paths reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke(
        "research",
        {
            "repository_root": "/unused",
            "operation": "git.cochange.pair",
            **paths,
            "since_unix_time": 0,
            "limit": 0,
            "term": "ignored",
            "detail": "ignored",
        },
    )

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.cochange.pair",
        "query": {
            "repository_root": "/unused",
            "since_unix_time": 0,
            "limit": 0,
            **{k: v for k, v in paths.items() if v is not None},
        },
        "error": {
            "code": "invalid_query",
            "message": "left_path and right_path are required for git.cochange.pair.",
        },
    }


@pytest.mark.parametrize("tool", ["git_cochange_pair", "research"])
@pytest.mark.parametrize(
    ("left", "right", "since", "limit", "message"),
    [
        ("a.py", "a.py", 0, 0, "left_path and right_path must be different files."),
        ("", "", 0, 0, "left_path and right_path must be different files."),
        ("/a.py", "b.py", 0, 0, "file paths must be repository-relative."),
        ("a.py", "../b.py", 0, 0, "file paths must be repository-relative."),
        ("a.py", "b\\file.py", 0, 0, "file paths must be repository-relative."),
        ("a.py", "b.py", 0, 0, "A positive since_unix_time is required for git.cochange.pair."),
        ("a.py", "b.py", 1, 0, "A positive limit is required for git.cochange.pair."),
    ],
)
def test_pair_preserves_path_then_bounds_validation_order(
    tool, left, right, since, limit, message, monkeypatch
):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid pair query reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    query = {
        "repository_root": "/unused",
        "left_path": left,
        "right_path": right,
        "since_unix_time": since,
        "limit": limit,
    }
    arguments = dict(query)
    if tool == "research":
        arguments.update(operation="git.cochange.pair", term="ignored", detail="ignored")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.cochange.pair",
        "query": query,
        "error": {"code": "invalid_query", "message": message},
    }


@pytest.mark.parametrize("tool", ["git_cochange_pair", "research"])
@pytest.mark.parametrize("left", ["a.py", "pkg//a.py"])
def test_pair_retains_post_admission_path_and_repository_error_policies(
    tmp_path, tool, left, monkeypatch
):
    def unexpected_git(*args, **kwargs):
        pytest.fail("This rejected request should not invoke Git.")

    monkeypatch.setattr("otter_kr.git_cli_history.GitCliHistory._run", unexpected_git)
    repository = str(tmp_path / "missing")
    query = {
        "repository_root": repository,
        "left_path": left,
        "right_path": "b.py",
        "since_unix_time": 1,
        "limit": 2,
    }
    arguments = dict(query)
    if tool == "research":
        arguments.update(operation="git.cochange.pair", term="ignored", detail="ignored")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data["query"] == query
    assert result.data["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {repository}"
        if left == "a.py"
        else "file paths must be repository-relative.",
    }


@pytest.mark.parametrize(
    ("fields", "error_type"),
    [
        ({"left_path": "a.py", "since_unix_time": 1, "limit": 2}, "missing_argument"),
        (
            {"left_path": None, "right_path": "b.py", "since_unix_time": 1, "limit": 2},
            "string_type",
        ),
        (
            {"left_path": "a.py", "right_path": "b.py", "since_unix_time": 1, "limit": None},
            "int_type",
        ),
        (
            {"left_path": "a.py", "right_path": "b.py", "since_unix_time": 1, "limit": "bad"},
            "int_parsing",
        ),
        (
            {
                "left_path": "a.py",
                "right_path": "b.py",
                "since_unix_time": 1,
                "limit": 2,
                "detail": "extra",
            },
            "unexpected_keyword_argument",
        ),
    ],
)
def test_pair_rejects_bad_typed_arguments_before_execution(fields, error_type, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid transport request reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    result = invoke("git_cochange_pair", {"repository_root": "/unused", **fields})

    assert result.is_error
    assert result.structured_content is None
    assert f"type={error_type}" in result.content[0].text
