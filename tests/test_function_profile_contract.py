"""Exact function target admission precedes repository execution."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments)

    return asyncio.run(call()).data


def test_function_profile_schema_retains_three_required_strings():
    async def discover():
        async with Client(create_server()) as client:
            return next(t for t in await client.list_tools() if t.name == "python_function_profile")

    tool = asyncio.run(discover())
    assert tool.title == "Profile an exact Python function"
    assert (
        tool.description
        == "Combine complexity and primitive density for one tracked Python function or method."
    )
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "path": {"type": "string"},
            "qualified_name": {"type": "string"},
        },
        "required": ["repository_root", "path", "qualified_name"],
    }


@pytest.mark.parametrize(
    "path,name,message",
    [
        ("/a.py", "", "path must be a repository-relative Python file."),
        ("a.txt", "valid", "path must be a repository-relative Python file."),
        ("./a.py", "valid", "path must be a repository-relative Python file."),
        ("../a.py", "bad name", "path must be a repository-relative Python file."),
        ("a.py", "", "qualified_name must be a dot-separated Python identifier."),
        ("a.py", "Thing.", "qualified_name must be a dot-separated Python identifier."),
        ("a.py", "bad name", "qualified_name must be a dot-separated Python identifier."),
    ],
)
def test_function_profile_rejects_invalid_target_before_repository_access(
    path, name, message, monkeypatch
):
    def unexpected(*args, **kwargs):
        pytest.fail("An invalid target reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    query = {"repository_root": "/unused", "path": path, "qualified_name": name}
    assert invoke("python_function_profile", query) == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.function_profile",
        "query": query,
        "error": {"code": "invalid_query", "message": message},
    }


def test_function_profile_valid_target_retains_repository_failure_query(tmp_path):
    root = str(tmp_path / "absent")
    query = {"repository_root": root, "path": "a.py", "qualified_name": "Thing.run"}
    response = invoke("python_function_profile", query)
    assert response["status"] == "rejected"
    assert response["query"] == query
    assert response["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {root}",
    }


def test_function_profile_remains_outside_the_compatibility_router():
    response = invoke(
        "research", {"repository_root": "/unused", "operation": "python.function_profile"}
    )
    assert response["status"] == "rejected"
    assert response["error"]["code"] == "not_implemented"
    assert "python.function_profile" not in response["error"]["correction"]["valid_operations"]
