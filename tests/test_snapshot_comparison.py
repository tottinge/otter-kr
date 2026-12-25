import asyncio
from pathlib import Path

from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def test_comparison_stays_explicitly_closed_for_captured_reports(tmp_path: Path) -> None:
    write_python(tmp_path, "owner.py", "def owner(): return 1\n")
    git_repository(tmp_path, "owner.py")
    query = {
        "repository_root": str(tmp_path),
        "targets": [{"path": "owner.py", "qualified_name": "owner"}],
    }

    async def compare() -> dict:
        async with Client(create_server()) as client:
            before = (await client.call_tool("python_design_snapshots", query)).data
            write_python(
                tmp_path, "owner.py", "def owner(flag):\n    if flag: return 1\n    return 0\n"
            )
            after = (await client.call_tool("python_design_snapshots", query)).data
            assert (
                before["data"]["snapshots"][0]["source"] != after["data"]["snapshots"][0]["source"]
            )
            return (
                await client.call_tool(
                    "python_compare_design_snapshots",
                    {"before": before, "after": after},
                )
            ).data

    report = asyncio.run(compare())

    assert report == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.compare_design_snapshots",
        "query": {},
        "error": {
            "code": "not_implemented",
            "message": "Captured design-state comparison has not been admitted yet.",
        },
    }


def test_comparison_contract_takes_reports_without_a_repository_request() -> None:
    async def inspect() -> object:
        async with Client(create_server()) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            return tools["python_compare_design_snapshots"]

    tool = asyncio.run(inspect())

    assert tool.inputSchema["required"] == ["before", "after"]
    assert set(tool.inputSchema["properties"]) == {"before", "after"}
    assert tool.inputSchema["properties"]["before"]["type"] == "object"
    assert tool.inputSchema["properties"]["after"]["type"] == "object"
    assert tool.annotations.readOnlyHint is True
    assert tool.annotations.idempotentHint is True
    assert tool.annotations.openWorldHint is False


def test_closed_comparison_does_not_research_sources(monkeypatch) -> None:
    from otter_kr import server
    from otter_kr.git_files import GitCliFileSource

    def deny_research(*args, **kwargs):
        raise AssertionError("Captured-report comparison must not research the repository")

    monkeypatch.setattr(server, "GitRepository", deny_research)
    monkeypatch.setattr(GitCliFileSource, "python_files", deny_research)
    monkeypatch.setattr(GitCliFileSource, "resolve_commit", deny_research)

    async def invoke() -> dict:
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "python_compare_design_snapshots",
                    {
                        "before": {"status": "ok", "query": {"repository_root": "/example/repo"}},
                        "after": {"status": "rejected"},
                    },
                )
            ).data

    report = asyncio.run(invoke())

    assert report["status"] == "rejected"
    assert report["error"]["code"] == "not_implemented"
    assert report["query"] == {}
    assert "data" not in report
