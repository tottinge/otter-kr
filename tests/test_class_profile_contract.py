"""Class profile defaults and native limits remain separate from target admission."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def invoke(arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool("python_class_profile", arguments, raise_on_error=False)

    return asyncio.run(call())


def test_class_profile_schema_preserves_default_and_native_limit_bounds():
    async def discover():
        async with Client(create_server()) as client:
            return next(t for t in await client.list_tools() if t.name == "python_class_profile")

    tool = asyncio.run(discover())
    assert tool.title == "Profile an exact Python class"
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "path": {"type": "string"},
            "qualified_name": {"type": "string"},
            "limit": {"type": "integer", "default": 8, "minimum": 1, "maximum": 16},
        },
        "required": ["repository_root", "path", "qualified_name"],
    }


@pytest.mark.parametrize(
    "limit,expected", [({}, 8), ({"limit": 1}, 1), ({"limit": "2"}, 2), ({"limit": 16}, 16)]
)
def test_class_profile_default_coercion_and_method_bounds(tmp_path, limit, expected):
    source = "class Service:\n" + "".join(f"    def m{i}(self): pass\n" for i in range(10))
    write_python(tmp_path, "a.py", source)
    git_repository(tmp_path, "a.py")
    arguments = {
        "repository_root": str(tmp_path),
        "path": "a.py",
        "qualified_name": "Service",
        **limit,
    }
    response = invoke(arguments).data
    assert response["status"] == "ok"
    assert response["query"] == {
        "repository_root": str(tmp_path),
        "path": "a.py",
        "qualified_name": "Service",
        "limit": expected,
    }
    assert response["data"]["method_count"] == 10
    assert response["data"]["methods_truncated"] == (expected < 10)
    assert [m["function"]["qualified_name"] for m in response["data"]["methods"]] == [
        f"Service.m{i}" for i in range(min(10, expected))
    ]


@pytest.mark.parametrize("limit", [0, 17, None])
def test_class_profile_native_limit_validation_precedes_target_and_repository(limit, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid class profile input reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    result = invoke(
        {
            "repository_root": "/unused",
            "path": "/bad.txt",
            "qualified_name": "bad name",
            "limit": limit,
        }
    )
    assert result.is_error
    assert result.data is None


@pytest.mark.parametrize(
    "path,name,message",
    [
        ("/a.py", "", "path must be a repository-relative Python file."),
        ("a.py", "bad name", "qualified_name must be a dot-separated Python identifier."),
    ],
)
def test_class_profile_invalid_target_echoes_the_default_limit(path, name, message, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid class target reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    response = invoke({"repository_root": "/unused", "path": path, "qualified_name": name}).data
    assert response["status"] == "rejected"
    assert response["error"] == {"code": "invalid_query", "message": message}
    assert response["query"] == {
        "repository_root": "/unused",
        "path": path,
        "qualified_name": name,
        "limit": 8,
    }


def test_class_profile_valid_target_retains_repository_failure_query(tmp_path):
    root = str(tmp_path / "absent")
    response = invoke({"repository_root": root, "path": "a.py", "qualified_name": "Service"}).data
    assert response["query"] == {
        "repository_root": root,
        "path": "a.py",
        "qualified_name": "Service",
        "limit": 8,
    }
    assert response["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {root}",
    }


@pytest.mark.parametrize("name,status", [("Missing", "not_found"), ("Service", "ambiguous")])
def test_class_profile_preserves_unresolved_identity(tmp_path, name, status):
    write_python(tmp_path, "a.py", "class Service: pass\nclass Service: pass\n")
    git_repository(tmp_path, "a.py")
    response = invoke(
        {"repository_root": str(tmp_path), "path": "a.py", "qualified_name": name}
    ).data
    assert response["status"] == "ok"
    assert response["data"]["match_status"] == status
    assert "class" not in response["data"]


def test_class_profile_remains_outside_the_compatibility_router():
    async def call():
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "research", {"repository_root": "/unused", "operation": "python.class_profile"}
                )
            ).data

    response = asyncio.run(call())
    assert response["error"]["code"] == "not_implemented"
    assert "python.class_profile" not in response["error"]["correction"]["valid_operations"]
