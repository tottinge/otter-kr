import asyncio
from copy import deepcopy
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.python_snapshot_comparison import SnapshotComparisonError, compare_design_snapshots
from otter_kr.server import create_server
from tests.support import git_commit, git_repository, write_python


def test_single_target_comparison_preserves_provenance_and_reports_counts(tmp_path: Path) -> None:
    write_python(tmp_path, "owner.py", "def owner(): return 1\n")
    git_repository(tmp_path, "owner.py")
    git_commit(tmp_path, "Capture baseline")
    query = {
        "repository_root": str(tmp_path),
        "targets": [{"path": "owner.py", "qualified_name": "owner"}],
    }

    async def compare() -> tuple[dict, dict, dict]:
        async with Client(create_server()) as client:
            before = (
                await client.call_tool("python_design_snapshots", {**query, "revision": "HEAD"})
            ).data
            write_python(
                tmp_path, "owner.py", "def owner(flag):\n    if flag: return 1\n    return 0\n"
            )
            after = (await client.call_tool("python_design_snapshots", query)).data
            result = (
                await client.call_tool(
                    "python_compare_design_snapshots",
                    {"before": before, "after": after},
                )
            ).data
            return before, after, result

    before, after, report = asyncio.run(compare())

    assert report["status"] == "ok", report
    assert report["operation"] == "python.compare_design_snapshots"
    assert report["query"] == {}
    data = report["data"]
    assert data["language"] == "python"
    assert data["measurement_contract_version"] == "1"
    assert data["scope"] == query
    assert data["comparisons"] == [
        {
            "target": query["targets"][0],
            "before": {
                "source": before["data"]["snapshots"][0]["source"],
                "function": before["data"]["snapshots"][0]["profile"]["function"],
                "counts": {"operands": 1, "operations": 0, "paths": 1},
            },
            "after": {
                "source": after["data"]["snapshots"][0]["source"],
                "function": after["data"]["snapshots"][0]["profile"]["function"],
                "counts": {"operands": 3, "operations": 0, "paths": 2},
            },
            "delta": {"operands": 2, "operations": 0, "paths": 1},
        }
    ]

    reverse = compare_design_snapshots(after, before)
    assert reverse["comparisons"][0]["delta"] == {"operands": -2, "operations": 0, "paths": -1}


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


@pytest.fixture
def captured_report(tmp_path: Path) -> dict:
    write_python(tmp_path, "owner.py", "def owner(): pass\n")
    git_repository(tmp_path, "owner.py")
    git_commit(tmp_path, "Capture baseline")

    async def capture() -> dict:
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "python_design_snapshots",
                    {
                        "repository_root": str(tmp_path),
                        "targets": [{"path": "owner.py", "qualified_name": "owner"}],
                        "revision": "HEAD",
                    },
                )
            ).data

    return asyncio.run(capture())


def test_unchanged_committed_and_working_reports_compare_offline(captured_report, monkeypatch):
    from otter_kr import server
    from otter_kr.git_files import GitCliFileSource

    after = deepcopy(captured_report)
    del after["query"]["revision"]
    source = after["data"]["snapshots"][0]["source"]
    source["kind"] = "working_tree"
    del source["commit_sha"], source["blob_oid"]
    original = deepcopy((captured_report, after))

    def deny_research(*args, **kwargs):
        raise AssertionError("Comparison must use only captured evidence")

    monkeypatch.setattr(server, "GitRepository", deny_research)
    monkeypatch.setattr(GitCliFileSource, "resolve_commit", deny_research)
    monkeypatch.setattr(GitCliFileSource, "python_files", deny_research)
    monkeypatch.setattr(Path, "resolve", deny_research)
    result = compare_design_snapshots(captured_report, after)

    comparison = result["comparisons"][0]
    assert comparison["before"]["counts"] == {"operands": 0, "operations": 0, "paths": 1}
    assert comparison["delta"] == {"operands": 0, "operations": 0, "paths": 0}
    assert comparison["before"]["source"]["kind"] == "commit"
    assert comparison["after"]["source"]["kind"] == "working_tree"
    assert set(result) == {"language", "measurement_contract_version", "scope", "comparisons"}
    assert (captured_report, after) == original


def set_report_field(report, path, value):
    owner = report
    for key in path[:-1]:
        owner = owner[key]
    owner[path[-1]] = value


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("status",), "rejected"),
        (("schema_version",), "2"),
        (("operation",), "python.design_snapshot"),
        (("data", "coverage", "captured_targets"), 0),
        (("data", "coverage", "profiled_targets"), 0),
        (("data", "snapshots", 0, "status"), "rejected"),
        (("data", "snapshots", 0, "profile", "match_status"), "not_found"),
        (("data", "snapshots", 0, "profile", "match_status"), "ambiguous"),
        (("data", "snapshots", 0, "profile", "match_status"), "unavailable"),
        (("data", "snapshots", 0, "profile", "warnings"), [{"code": "invalid_python"}]),
        (
            ("data", "snapshots", 0, "profile", "structural_complexity", "operations"),
            {"diagnostic": "unsupported"},
        ),
        (("data", "snapshots", 0, "profile", "structural_complexity", "operands"), {}),
        (("data", "snapshots", 0, "profile", "structural_complexity", "operands"), {"count": True}),
        (("data", "snapshots", 0, "profile", "structural_complexity", "operands"), {"count": "0"}),
        (("data", "snapshots", 0, "profile", "structural_complexity", "operands"), {"count": -1}),
        (("data", "snapshots", 0, "profile", "structural_complexity", "paths"), {"count": 0}),
        (("data", "snapshots", 0, "source", "path"), "different.py"),
        (("data", "snapshots", 0, "source", "content_sha256"), "invalid"),
        (("data", "snapshots", 0, "profile", "function", "qualified_name"), "different"),
        (("query", "repository_root"), "/alias/root"),
        (("query", "revision"), None),
        (("query", "revision"), ""),
        (("query", "revision"), "   "),
    ],
)
def test_incomplete_or_inconsistent_reports_are_not_admitted(captured_report, path, value):
    after = deepcopy(captured_report)
    set_report_field(after, path, value)

    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(captured_report, after)

    assert failure.value.code == "not_implemented"
    assert failure.value.side == "after"


def test_captured_rows_must_match_the_requested_targets(captured_report):
    after = deepcopy(captured_report)
    after["query"]["targets"].append({"path": "other.py", "qualified_name": "other"})
    after["data"]["snapshots"].append(deepcopy(after["data"]["snapshots"][0]))
    after["data"]["coverage"] = dict.fromkeys(
        ["requested_targets", "captured_targets", "profiled_targets"], 2
    )
    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(captured_report, after)
    assert failure.value.code == "not_implemented"


@pytest.mark.parametrize("field", ["root", "target"])
def test_different_scopes_are_incompatible(captured_report, field):
    after = deepcopy(captured_report)
    if field == "root":
        after["query"]["repository_root"] = "/another/repository"
        after["data"]["snapshots"][0]["source"]["repository_root"] = "/another/repository"
    else:
        after["query"]["targets"][0]["qualified_name"] = "another"
        after["data"]["snapshots"][0]["target"]["qualified_name"] = "another"
        after["data"]["snapshots"][0]["profile"]["function"]["qualified_name"] = "another"
    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(captured_report, after)
    assert failure.value.code == "incompatible_scope"


@pytest.mark.parametrize(("before_version", "after_version"), [("1", "2"), ("2", "2")])
def test_unknown_measurement_contracts_are_incompatible(
    captured_report, before_version, after_version
):
    after = deepcopy(captured_report)
    captured_report["data"]["measurement_contract_version"] = before_version
    after["data"]["measurement_contract_version"] = after_version
    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(captured_report, after)
    assert failure.value.code == "incompatible_contract"


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("profile", "structural_complexity", "operands", "count"), 3),
        (("source", "byte_count"), 999),
        (("profile", "function", "end_line"), 2),
    ],
)
def test_identical_bytes_cannot_have_conflicting_observations(captured_report, path, value):
    after = deepcopy(captured_report)
    set_report_field(after["data"]["snapshots"][0], path, value)
    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(captured_report, after)
    assert failure.value.code == "inconsistent_evidence"


def test_incompatible_reports_return_rejection_without_payloads(captured_report):
    after = deepcopy(captured_report)
    after["data"]["measurement_contract_version"] = "unknown"

    async def invoke():
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "python_compare_design_snapshots",
                    {
                        "before": captured_report,
                        "after": after,
                    },
                )
            ).data

    result = asyncio.run(invoke())
    assert result["status"] == "rejected"
    assert result["error"]["code"] == "incompatible_contract"
    assert result["query"] == {}
    assert "data" not in result
    assert "content_sha256" not in str(result)


def test_complete_target_sets_match_by_identity_and_preserve_baseline_order(tmp_path: Path):
    write_python(tmp_path, "owner.py", "def owner(): return 1\n\ndef stable(): pass\n")
    write_python(tmp_path, "other.py", "def other(value): return value + 1\n")
    git_repository(tmp_path, "owner.py", "other.py")
    git_commit(tmp_path, "Capture affected scope")
    targets = [
        {"path": "owner.py", "qualified_name": "owner"},
        {"path": "other.py", "qualified_name": "other"},
        {"path": "owner.py", "qualified_name": "stable"},
    ]
    query = {"repository_root": str(tmp_path), "targets": targets}

    async def compare():
        async with Client(create_server()) as client:
            before = (
                await client.call_tool(
                    "python_design_snapshots",
                    {
                        **query,
                        "revision": "HEAD",
                    },
                )
            ).data
            write_python(
                tmp_path,
                "owner.py",
                "def owner(flag):\n    if flag: return 1\n    return 0\n\ndef stable(): pass\n",
            )
            write_python(tmp_path, "other.py", "def other(): return 1\n")
            after = (
                await client.call_tool(
                    "python_design_snapshots",
                    {
                        **query,
                        "targets": list(reversed(targets)),
                    },
                )
            ).data
            report = (
                await client.call_tool(
                    "python_compare_design_snapshots",
                    {
                        "before": before,
                        "after": after,
                    },
                )
            ).data
            return before, after, report

    before, after, report = asyncio.run(compare())

    assert report["status"] == "ok", report
    data = report["data"]
    assert data["scope"] == query
    assert [row["target"] for row in data["comparisons"]] == targets
    assert [row["delta"] for row in data["comparisons"]] == [
        {"operands": 2, "operations": 0, "paths": 1},
        {"operands": -1, "operations": -1, "paths": 0},
        {"operands": 0, "operations": 0, "paths": 0},
    ]
    assert set(data) == {"language", "measurement_contract_version", "scope", "comparisons"}
    for comparison, old, new in zip(
        data["comparisons"],
        before["data"]["snapshots"],
        reversed(after["data"]["snapshots"]),
        strict=True,
    ):
        for side, captured in (("before", old), ("after", new)):
            assert comparison[side]["source"] == captured["source"]
            assert comparison[side]["function"] == captured["profile"]["function"]


def captured_file_scope(single_report, paths):
    """Supplied reports of identical owner() bytes captured at distinct file paths."""
    report = deepcopy(single_report)
    rows = []
    for path in paths:
        row = deepcopy(single_report["data"]["snapshots"][0])
        row["target"]["path"] = path
        row["source"]["path"] = path
        row["profile"]["function"]["path"] = path
        rows.append(row)
    report["query"]["targets"] = [deepcopy(row["target"]) for row in rows]
    report["data"]["snapshots"] = rows
    report["data"]["coverage"] = dict.fromkeys(
        ["requested_targets", "captured_targets", "profiled_targets"], len(rows)
    )
    return report


@pytest.fixture
def complete_scope(captured_report):
    return captured_file_scope(captured_report, ["first.py", "second.py"])


def test_sixteen_targets_with_repeated_names_keep_distinct_file_identity(
    captured_report, monkeypatch
):
    report = captured_file_scope(captured_report, [f"owner_{n}.py" for n in range(16)])
    original = deepcopy(report)

    def deny_io(*args, **kwargs):
        raise AssertionError("Captured scope comparison must remain offline")

    monkeypatch.setattr(Path, "read_bytes", deny_io)
    monkeypatch.setattr(Path, "resolve", deny_io)
    result = compare_design_snapshots(report, report)

    assert [row["target"] for row in result["comparisons"]] == report["query"]["targets"]
    assert [row["delta"] for row in result["comparisons"]] == [
        {"operands": 0, "operations": 0, "paths": 0}
    ] * 16
    assert report == original


@pytest.mark.parametrize("size", [0, 17])
def test_empty_and_oversized_scope_reports_are_not_admitted(captured_report, size):
    report = captured_file_scope(captured_report, [f"owner_{n}.py" for n in range(size)])
    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(report, report)
    assert failure.value.code == "not_implemented"


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("data", "coverage", "requested_targets"), 1),
        (("data", "coverage", "captured_targets"), 1),
        (("data", "coverage", "profiled_targets"), 1),
        (("data", "snapshots", 1, "source", "repository_root"), "/different/root"),
        (("data", "snapshots", 1, "source", "kind"), "working_tree"),
        (("data", "snapshots", 1, "source", "commit_sha"), "f" * 40),
    ],
)
def test_batch_coverage_and_provenance_must_describe_one_scope(complete_scope, path, value):
    after = deepcopy(complete_scope)
    set_report_field(after, path, value)
    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(complete_scope, after)
    assert failure.value.code == "not_implemented"
    assert failure.value.side == "after"


@pytest.mark.parametrize("corruption", ["missing_row", "duplicate_target", "row_order"])
def test_scope_rows_are_complete_distinct_and_in_request_order(complete_scope, corruption):
    after = deepcopy(complete_scope)
    if corruption == "missing_row":
        after["data"]["snapshots"].pop()
    elif corruption == "duplicate_target":
        after["query"]["targets"][1] = deepcopy(after["query"]["targets"][0])
        after["data"]["snapshots"][1] = deepcopy(after["data"]["snapshots"][0])
    else:
        after["data"]["snapshots"].reverse()
    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(complete_scope, after)
    assert failure.value.code == "not_implemented"


@pytest.mark.parametrize("size", [1, 3])
def test_different_complete_target_sets_are_incompatible(complete_scope, captured_report, size):
    after = captured_file_scope(captured_report, ["first.py", "second.py", "third.py"][:size])
    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(complete_scope, after)
    assert failure.value.code == "incompatible_scope"


def test_targets_in_one_file_must_share_one_source_identity(complete_scope):
    targets = complete_scope["query"]["targets"]
    rows = complete_scope["data"]["snapshots"]
    targets[1] = {"path": "first.py", "qualified_name": "another"}
    rows[1]["target"] = deepcopy(targets[1])
    rows[1]["profile"]["function"].update(targets[1])
    rows[1]["source"]["path"] = "first.py"
    rows[1]["source"]["content_sha256"] = "f" * 64
    with pytest.raises(SnapshotComparisonError) as failure:
        compare_design_snapshots(complete_scope, complete_scope)
    assert failure.value.code == "not_implemented"


@pytest.mark.parametrize(
    ("observation", "expected_code"),
    [
        ({"diagnostic": "unsupported syntax"}, "not_implemented"),
        ({"count": 2}, "inconsistent_evidence"),
    ],
)
def test_one_unusable_target_rejects_the_whole_comparison(
    complete_scope, observation, expected_code
):
    after = deepcopy(complete_scope)
    after["data"]["snapshots"][1]["profile"]["structural_complexity"]["operations"] = observation

    async def invoke():
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "python_compare_design_snapshots",
                    {
                        "before": complete_scope,
                        "after": after,
                    },
                )
            ).data

    result = asyncio.run(invoke())
    assert result["status"] == "rejected"
    assert result["error"]["code"] == expected_code
    assert "data" not in result


@pytest.mark.parametrize(
    ("arguments", "error_type"),
    [
        ({}, "missing_argument"),
        ({"before": {}}, "missing_argument"),
        ({"after": {}}, "missing_argument"),
        ({"before": None, "after": {}}, "dict_type"),
        ({"before": {}, "after": []}, "dict_type"),
        ({"before": 1, "after": {}}, "dict_type"),
        ({"before": {}, "after": {}, "repository_root": "/unused"}, "unexpected_keyword_argument"),
    ],
)
def test_comparison_rejects_transport_arguments_before_reading_reports(
    arguments, error_type, monkeypatch
):
    def unexpected_read(*args, **kwargs):
        pytest.fail("An invalid transport request reached report comparison.")

    monkeypatch.setattr("otter_kr.python_snapshot_comparison._read_report", unexpected_read)

    async def invoke():
        async with Client(create_server()) as client:
            return await client.call_tool(
                "python_compare_design_snapshots", arguments, raise_on_error=False
            )

    result = asyncio.run(invoke())

    assert result.is_error
    assert result.structured_content is None
    assert f"type={error_type}" in result.content[0].text
    assert "call[python_compare_design_snapshots]" in result.content[0].text


def test_comparison_remains_typed_only():
    async def inspect_and_call():
        async with Client(create_server()) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}
            result = await client.call_tool(
                "research",
                {"repository_root": "/unused", "operation": "python.compare_design_snapshots"},
            )
            return tools["research"], result.data

    tool, result = asyncio.run(inspect_and_call())

    assert (
        "python.compare_design_snapshots" not in tool.inputSchema["properties"]["operation"]["enum"]
    )
    assert result["status"] == "rejected"
    assert result["error"]["code"] == "not_implemented"
    assert result["query"] == {"repository_root": "/unused"}
    assert (
        "python.compare_design_snapshots" not in result["error"]["correction"]["valid_operations"]
    )


def test_successful_comparison_transport_stays_offline(captured_report, monkeypatch):
    def unexpected_repository_execution(*args, **kwargs):
        pytest.fail("Supplied-report comparison attempted repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_repository_execution)

    async def invoke():
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "python_compare_design_snapshots",
                    {"before": captured_report, "after": captured_report},
                )
            ).data

    result = asyncio.run(invoke())

    assert result["status"] == "ok"
    assert result["operation"] == "python.compare_design_snapshots"
    assert result["query"] == {}
    assert result["data"]["comparisons"][0]["delta"] == {
        "operands": 0,
        "operations": 0,
        "paths": 0,
    }
