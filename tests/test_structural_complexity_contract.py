"""Typed-only measure selection retains structured rejection and repository ordering."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments)

    return asyncio.run(call()).data


def test_structural_complexity_schema_keeps_measure_as_unconstrained_string():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                t for t in await client.list_tools() if t.name == "python_structural_complexity"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Measure Python structural complexity"
    assert (
        tool.description
        == "Count operands, operations, or structural paths in tracked Python functions."
    )
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {"repository_root": {"type": "string"}, "measure": {"type": "string"}},
        "required": ["repository_root", "measure"],
    }


@pytest.mark.parametrize("measure", ["", "Operands", "cyclomatic"])
def test_structural_complexity_unsupported_measure_rejects_before_repository_access(
    measure, monkeypatch
):
    def unexpected(*args, **kwargs):
        pytest.fail("An unsupported measure reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    response = invoke(
        "python_structural_complexity", {"repository_root": "/unused", "measure": measure}
    )
    assert response == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.structural_complexity",
        "query": {"repository_root": "/unused", "measure": measure},
        "error": {
            "code": "unsupported_measure",
            "message": f"Structural complexity measure '{measure}' is not admitted yet.",
        },
    }


@pytest.mark.parametrize("measure", ["operands", "operations", "paths"])
def test_structural_complexity_admitted_measure_retains_repository_error_context(tmp_path, measure):
    root = str(tmp_path / "absent")
    response = invoke("python_structural_complexity", {"repository_root": root, "measure": measure})
    assert response["status"] == "rejected"
    assert response["query"] == {"repository_root": root, "measure": measure}
    assert response["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {root}",
    }


def test_structural_complexity_remains_outside_the_compatibility_router():
    response = invoke(
        "research", {"repository_root": "/unused", "operation": "python.structural_complexity"}
    )
    assert response["status"] == "rejected"
    assert response["error"]["code"] == "not_implemented"
    assert "python.structural_complexity" not in response["error"]["correction"]["valid_operations"]
    assert response["query"] == {"repository_root": "/unused"}
