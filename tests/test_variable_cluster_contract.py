"""Variable selector admission and compatibility-only history contracts."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_variable_cluster_discovery_retains_only_three_typed_fields():
    async def discover():
        async with Client(create_server()) as client:
            return next(t for t in await client.list_tools() if t.name == "python_variable_cluster")

    tool = asyncio.run(discover())
    assert tool.title == "Find a Python variable cluster"
    assert "related Python variables" in tool.description
    assert "2–8 distinct Python identifiers in terms" in tool.description
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "term": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
            "terms": {
                "anyOf": [{"type": "array", "items": {"type": "string"}}, {"type": "null"}],
                "default": None,
            },
        },
        "required": ["repository_root"],
    }


@pytest.mark.parametrize("tool", ["python_variable_cluster", "research"])
@pytest.mark.parametrize(
    "selectors", [{"term": "count", "terms": ["count", "limit"]}, {"term": "", "terms": []}]
)
def test_variable_selectors_are_mutually_exclusive_before_io(tmp_path, tool, selectors):
    arguments = {"repository_root": str(tmp_path / "absent"), **selectors}
    if tool == "research":
        arguments.update(operation="python.variable_cluster", since_unix_time=0, limit=0)
    response = invoke(tool, arguments).data
    assert response["status"] == "rejected"
    assert response["error"]["code"] == "invalid_query"
    assert response["error"]["message"] == "term and terms are mutually exclusive."
    assert response["query"] == {"repository_root": arguments["repository_root"], **selectors}


@pytest.mark.parametrize("tool", ["python_variable_cluster", "research"])
@pytest.mark.parametrize(
    "terms", [[], ["count"], ["count", "count"], ["count", "bad-name"], list("abcdefghi")]
)
def test_variable_cluster_rejects_invalid_names_before_io(tmp_path, tool, terms):
    arguments = {"repository_root": str(tmp_path / "absent"), "terms": terms}
    if tool == "research":
        arguments.update(operation="python.variable_cluster")
    response = invoke(tool, arguments).data
    assert response["status"] == "rejected"
    assert response["error"]["code"] == "invalid_query"
    assert response["error"]["message"] == "terms must contain 2 to 8 distinct Python identifiers."
    assert response["query"] == {"repository_root": arguments["repository_root"], "terms": terms}


@pytest.mark.parametrize("selectors", [{}, {"term": None, "terms": None}])
def test_variable_cluster_no_selector_ignores_history(tmp_path, selectors):
    response = invoke(
        "research",
        {
            "repository_root": str(tmp_path / "absent"),
            "operation": "python.variable_cluster",
            "since_unix_time": 0,
            "limit": 0,
            **selectors,
        },
    ).data
    assert response["status"] == "rejected"
    assert response["error"]["code"] == "not_implemented"
    assert response["query"] == {"repository_root": str(tmp_path / "absent")}


@pytest.mark.parametrize(
    "history",
    [
        {},
        {"since_unix_time": 0},
        {"limit": 0},
        {"since_unix_time": 0, "limit": 0},
        {"since_unix_time": 1, "limit": 2},
    ],
)
def test_variable_occurrences_ignore_compatibility_history(tmp_path, history):
    write_python(tmp_path, "sample.py", "count = 1\nlimit = count\n")
    git_repository(tmp_path, "sample.py")
    response = invoke(
        "research",
        {
            "repository_root": str(tmp_path),
            "operation": "python.variable_cluster",
            "term": "count",
            **history,
        },
    ).data
    assert response["status"] == "ok"
    assert response["query"] == {"repository_root": str(tmp_path), "term": "count"}
    assert response["data"]["names"] == ["count"]
    assert response["data"]["history_evidence"] is None


@pytest.mark.parametrize(
    "history", [{}, {"since_unix_time": 0}, {"limit": 0}, {"since_unix_time": 1, "limit": 2}]
)
def test_variable_clusters_forward_partial_history_without_rejecting_it(tmp_path, history):
    write_python(tmp_path, "sample.py", "count = 1\nlimit = count\n")
    git_repository(tmp_path, "sample.py")
    response = invoke(
        "research",
        {
            "repository_root": str(tmp_path),
            "operation": "python.variable_cluster",
            "terms": ["limit", "count"],
            **history,
        },
    ).data
    assert response["status"] == "ok"
    assert response["query"] == {
        "repository_root": str(tmp_path),
        "terms": ["limit", "count"],
        **history,
    }
    assert response["data"]["names"] == ["limit", "count"]
    assert (response["data"]["history_evidence"] is not None) == (len(history) == 2)


def test_variable_cluster_typed_tool_rejects_history_fields(tmp_path):
    response = invoke(
        "python_variable_cluster",
        {"repository_root": str(tmp_path), "terms": ["count", "limit"], "limit": 2},
    )
    assert response.is_error
