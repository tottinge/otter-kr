"""Exact function target admission precedes repository execution."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments)

    return asyncio.run(call()).data


@pytest.fixture(
    params=[
        ("python_function_profile", {"qualified_name": "Service.run"}, ()),
        (
            "python_function_profiles",
            {"targets": [{"path": "service.py", "qualified_name": "Service.run"}]},
            ("profiles", 0),
        ),
        ("python_class_profile", {"qualified_name": "Service"}, ("methods", 0)),
        ("python_design_snapshot", {"qualified_name": "Service.run"}, ("profile",)),
        (
            "python_design_snapshots",
            {"targets": [{"path": "service.py", "qualified_name": "Service.run"}]},
            ("snapshots", 0, "profile"),
        ),
    ],
)
def profile_consumer(request, tmp_path):
    tool, selector, profile_path = request.param

    def capture(source):
        write_python(tmp_path, "service.py", source)
        git_repository(tmp_path, "service.py")
        query = {"repository_root": str(tmp_path), **selector}
        if "targets" not in selector:
            query["path"] = "service.py"
        response = invoke(tool, query)
        assert response["status"] == "ok", response
        profile = response["data"]
        for field in profile_path:
            profile = profile[field]
        return profile

    return capture


def test_profile_consumers_preserve_signature_and_body_evidence(profile_consumer):
    profile = profile_consumer(
        "class Service:\n    def run(self, value: Token) -> Result:\n"
        "        return self.client.send(value)\n"
    )
    assert profile["call_sites"]["site_count"] == 1
    assert profile["call_sites"]["sites"][0]["callee"] == {
        "expression": "self.client.send",
        "expression_truncated": False,
    }
    assert profile["call_sites"]["sites"][0]["arguments"]["items"] == [
        {"kind": "positional", "expression": "value", "expression_truncated": False},
    ]
    assert profile["return_sites"] == {
        "site_count": 1,
        "truncated": False,
        "sites": [
            {
                "line": 3,
                "column": 8,
                "end_line": 3,
                "end_column": 38,
                "value": {"expression": "self.client.send(value)", "expression_truncated": False},
            },
        ],
    }
    assert profile["structural_complexity"]["operations"] == {"count": 3}
    assert profile["structural_complexity"]["paths"] == {"count": 1}
    assert profile["annotation_sites"]["site_count"] == 2
    assert [
        (site["kind"], site["expression"]) for site in profile["annotation_sites"]["sites"]
    ] == [
        ("parameter", "Token"),
        ("return", "Result"),
    ]


def test_profile_consumers_preserve_assignment_evidence(profile_consumer):
    profile = profile_consumer(
        "class Service:\n    def run(self, value):\n"
        "        result = self.client.send(value)\n"
        "        return result\n"
    )

    assert profile["assignment_sites"]["site_count"] == 1
    site = profile["assignment_sites"]["sites"][0]
    assert site["targets"] == {
        "target_count": 1,
        "truncated": False,
        "items": [{"expression": "result", "expression_truncated": False}],
    }
    assert site["value"] == {"expression": "self.client.send(value)", "expression_truncated": False}
    assert profile["call_sites"]["site_count"] == 1
    assert profile["return_sites"]["sites"][0]["value"]["expression"] == "result"


def test_profile_consumers_preserve_typed_declarations_and_initializers(profile_consumer):
    profile = profile_consumer(
        "class Service:\n    def run(self, value):\n"
        "        prepared: Token\n"
        "        result: Result = self.client.send(value)\n"
        "        return result\n"
    )

    stream = profile["annotated_assignment_sites"]
    assert stream["site_count"] == 2
    assert stream["sites"][0]["target"]["expression"] == "prepared"
    assert stream["sites"][0]["value"] is None
    assert stream["sites"][1]["annotation"]["expression"] == "Result"
    assert stream["sites"][1]["value"]["expression"] == "self.client.send(value)"
    assert profile["assignment_sites"]["site_count"] == 0
    assert profile["call_sites"]["site_count"] == 1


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
