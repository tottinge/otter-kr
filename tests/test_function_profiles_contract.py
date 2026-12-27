"""Batch function targets retain native validation, normalization, and multiplicity."""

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


def test_function_profiles_schema_retains_bounded_typed_targets():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                t for t in await client.list_tools() if t.name == "python_function_profiles"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Profile selected Python functions"
    assert (
        tool.description
        == "Combine evidence for up to 16 exact tracked Python functions or methods."
    )
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "targets": {
                "type": "array",
                "minItems": 1,
                "maxItems": 16,
                "items": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "qualified_name": {"type": "string"},
                    },
                    "required": ["path", "qualified_name"],
                },
            },
        },
        "required": ["repository_root", "targets"],
    }


@pytest.mark.parametrize(
    "targets",
    [
        [],
        [{"path": "a.py", "qualified_name": "f"}] * 17,
        None,
        [{}],
        [{"path": "a.txt", "qualified_name": "f"}],
        [{"path": "a.py", "qualified_name": "bad name"}],
    ],
)
def test_function_profiles_invalid_targets_use_native_errors_before_execution(targets, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid batch targets reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    result = invoke("python_function_profiles", {"repository_root": "/unused", "targets": targets})
    assert result.is_error
    assert result.data is None


def test_function_profiles_accepts_sixteen_duplicate_targets_without_collapsing_results(tmp_path):
    write_python(tmp_path, "a.py", "def f(): return 1\n")
    git_repository(tmp_path, "a.py")
    targets = [{"path": "a.py", "qualified_name": "f"}] * 16
    query = {"repository_root": str(tmp_path), "targets": targets}
    response = invoke("python_function_profiles", query).data
    assert response["status"] == "ok"
    assert response["query"] == query
    assert len(response["data"]["profiles"]) == 16
    assert [profile["target"] for profile in response["data"]["profiles"]] == targets
    assert all(profile["match_status"] == "found" for profile in response["data"]["profiles"])


def test_function_profiles_echoes_normalized_target_objects(tmp_path):
    write_python(tmp_path, "a.py", "def f(): return 1\n")
    git_repository(tmp_path, "a.py")
    targets = [{"path": "a.py", "qualified_name": "f", "note": "ignored"}]
    response = invoke(
        "python_function_profiles", {"repository_root": str(tmp_path), "targets": targets}
    ).data
    expected = [{"path": "a.py", "qualified_name": "f"}]
    assert response["status"] == "ok"
    assert response["query"] == {"repository_root": str(tmp_path), "targets": expected}
    assert response["data"]["profiles"][0]["target"] == expected[0]


def test_function_profiles_valid_targets_preserve_repository_failure_query(tmp_path):
    root = str(tmp_path / "absent")
    query = {"repository_root": root, "targets": [{"path": "a.py", "qualified_name": "f"}]}
    response = invoke("python_function_profiles", query).data
    assert response["status"] == "rejected"
    assert response["query"] == query
    assert response["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {root}",
    }


def test_function_profiles_remains_outside_the_compatibility_router():
    response = invoke(
        "research", {"repository_root": "/unused", "operation": "python.function_profiles"}
    ).data
    assert response["status"] == "rejected"
    assert response["error"]["code"] == "not_implemented"
    assert "python.function_profiles" not in response["error"]["correction"]["valid_operations"]
