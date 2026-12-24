import asyncio
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.server import create_server


def snapshot(query: dict) -> dict:
    async def invoke() -> dict:
        async with Client(create_server()) as client:
            return (await client.call_tool("python_design_snapshot", query)).data

    return asyncio.run(invoke())


def test_snapshot_request_reports_closed_capability(tmp_path: Path) -> None:
    query = {
        "repository_root": str(tmp_path),
        "path": "pricing.py",
        "qualified_name": "price",
    }

    report = snapshot(query)

    assert report == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.design_snapshot",
        "query": query,
        "error": {
            "code": "not_implemented",
            "message": "Design-state snapshots have not been admitted yet.",
        },
    }


@pytest.mark.parametrize("revision", ["HEAD", "does-not-exist"])
def test_revision_snapshots_remain_closed(tmp_path: Path, revision: str) -> None:
    query = {
        "repository_root": str(tmp_path),
        "path": "pricing.py",
        "qualified_name": "price",
        "revision": revision,
    }

    report = snapshot(query)

    assert report["status"] == "rejected"
    assert report["query"] == query
    assert report["error"]["code"] == "not_implemented"
    assert "data" not in report


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("repository_root", "relative/repo"),
        ("path", "../pricing.py"),
        ("path", "/absolute/pricing.py"),
        ("path", "pricing.txt"),
        ("qualified_name", "not a name"),
        ("revision", ""),
        ("revision", "   "),
    ],
)
def test_malformed_snapshot_selector_is_invalid(tmp_path: Path, field: str, value: str) -> None:
    query = {
        "repository_root": str(tmp_path),
        "path": "pricing.py",
        "qualified_name": "Pricing.price",
        field: value,
    }

    report = snapshot(query)

    assert report["status"] == "rejected"
    assert report["operation"] == "python.design_snapshot"
    assert report["query"] == query
    assert report["error"]["code"] == "invalid_query"
    assert report["error"]["message"]
    assert "data" not in report


def test_snapshot_contract_is_discoverable_without_changing_the_compatibility_router() -> None:
    async def inspect() -> tuple[object, object]:
        async with Client(create_server()) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            return tools["python_design_snapshot"], tools["research"]

    tool, router = asyncio.run(inspect())

    assert tool.inputSchema["required"] == ["repository_root", "path", "qualified_name"]
    assert set(tool.inputSchema["properties"]) == {
        "repository_root",
        "path",
        "qualified_name",
        "revision",
    }
    assert tool.inputSchema["properties"]["revision"]["default"] is None
    assert tool.annotations.readOnlyHint is True
    assert tool.annotations.idempotentHint is True
    assert tool.annotations.openWorldHint is False
    assert "python.design_snapshot" not in router.inputSchema["properties"]["operation"]["enum"]


def test_closed_snapshot_does_not_read_target_source(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "pricing.py"
    target.write_text('raise AssertionError("target must never execute")\n')
    original_open = Path.open

    def guard_source_read(path, *args, **kwargs):
        if path == target:
            pytest.fail("Closed snapshot must not open target source")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guard_source_read)

    report = snapshot(
        {
            "repository_root": str(tmp_path),
            "path": "pricing.py",
            "qualified_name": "price",
        }
    )

    assert report["error"]["code"] == "not_implemented"
