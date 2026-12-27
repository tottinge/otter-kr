"""Independent public contracts for the first operation-catalog migration."""

import asyncio
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def invoke(tool: str, arguments: dict):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_inventory_discovery_retains_its_complete_contract():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                tool for tool in await client.list_tools() if tool.name == "python_inventory"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Inventory Python files"
    assert tool.description == "List tracked Python files and report parse health for a repository."
    assert tool.inputSchema == {
        "type": "object",
        "properties": {"repository_root": {"type": "string"}},
        "required": ["repository_root"],
        "additionalProperties": False,
    }
    assert tool.outputSchema == {"type": "object", "additionalProperties": True}
    assert tool.annotations.model_dump() == {
        "title": None,
        "readOnlyHint": True,
        "destructiveHint": None,
        "idempotentHint": True,
        "openWorldHint": False,
    }


@pytest.mark.parametrize("tool", ["python_inventory", "research"])
def test_inventory_reports_tracked_source_through_both_frontends(tmp_path: Path, tool: str):
    write_python(tmp_path, "sample.py", "value = 1\n")
    write_python(tmp_path, "untracked.py", "ignored = 2\n")
    git_repository(tmp_path, "sample.py")
    arguments = {"repository_root": str(tmp_path)}
    if tool == "research":
        arguments.update(operation="python.inventory", term="unused", detail="unused")

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "ok",
        "operation": "python.inventory",
        "query": {
            "repository_root": str(tmp_path),
            **({"detail": "unused"} if tool == "research" else {}),
        },
        "data": {
            "language": "python",
            "files": [
                {
                    "path": "sample.py",
                    "module": "sample",
                    "module_kind": "module",
                    "bytes": 10,
                    "lines": 1,
                    "parse_status": "ok",
                }
            ],
            "warnings": [],
        },
    }


@pytest.mark.parametrize(
    ("arguments", "error_type"),
    [
        ({}, "missing_argument"),
        ({"repository_root": None}, "string_type"),
        ({"repository_root": 1}, "string_type"),
        ({"repository_root": []}, "string_type"),
        ({"repository_root": "/repo", "term": "unused"}, "unexpected_keyword_argument"),
    ],
)
def test_inventory_rejects_bad_transport_arguments_before_execution(
    arguments, error_type, monkeypatch
):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid transport request reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)

    result = invoke("python_inventory", arguments)

    assert result.is_error
    assert result.structured_content is None
    assert f"type={error_type}" in result.content[0].text
    assert "call[python_inventory]" in result.content[0].text


@pytest.mark.parametrize("tool", ["python_inventory", "research"])
def test_inventory_preserves_repository_rejections_and_compatibility_echoes(tmp_path, tool):
    missing = str(tmp_path / "missing")
    arguments = {"repository_root": missing}
    if tool == "research":
        arguments.update(
            operation="python.inventory",
            term="",
            since_unix_time=1,
            limit=2,
            left_path="a.py",
            right_path="b.py",
            detail="unused",
            paths=["ignored.py"],
        )

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.inventory",
        "query": {
            "repository_root": missing,
            **(
                {
                    "term": "",
                    "since_unix_time": 1,
                    "limit": 2,
                    "left_path": "a.py",
                    "right_path": "b.py",
                    "detail": "unused",
                }
                if tool == "research"
                else {}
            ),
        },
        "error": {
            "code": "not_a_repository",
            "message": f"Repository is not a directory: {missing}",
        },
    }
