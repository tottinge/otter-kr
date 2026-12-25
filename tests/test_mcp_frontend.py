import asyncio
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.server import OPERATION_REGISTRY, create_server
from tests.support import (
    assert_invalid_python_warning,
    assert_syntax_error_details,
    assert_unreadable_file_warning,
    call_research,
    git_commit,
    git_repository,
    list_tools,
    write_bytes,
    write_python,
)


def assert_ok_report(
    report: dict,
    *,
    operation: str,
    repository_root: str,
    term: str | None = None,
    since_unix_time: int | None = None,
    limit: int | None = None,
    left_path: str | None = None,
    right_path: str | None = None,
) -> dict:
    assert report["schema_version"] == "1"
    assert report["status"] == "ok"
    assert report["operation"] == operation
    expected_query = {"repository_root": repository_root}
    if term is not None:
        expected_query["term"] = term
    if since_unix_time is not None:
        expected_query["since_unix_time"] = since_unix_time
    if limit is not None:
        expected_query["limit"] = limit
    if left_path is not None:
        expected_query["left_path"] = left_path
    if right_path is not None:
        expected_query["right_path"] = right_path
    assert report["query"] == expected_query
    return report["data"]


def research(server: object, request: dict) -> dict:
    return asyncio.run(call_research(server, request))


def test_research_tool_reports_python_inventory_and_parse_health(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/__init__.py", '"""Package."""\n')
    write_python(
        tmp_path, "pkg/service.py", "def collect_payment(amount: int) -> int:\n    return amount\n"
    )
    write_python(tmp_path, "broken.py", "def nope(:\n")
    write_bytes(tmp_path, "bad_encoding.py", b"\xff\n")
    write_python(tmp_path, ".hidden/secret.py", "secret = 1\n")
    write_python(tmp_path, ".venv/lib.py", "virtual = 1\n")
    write_python(tmp_path, "venv/lib.py", "virtual = 2\n")
    git_repository(tmp_path, "pkg", "broken.py", "bad_encoding.py")

    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {"repository_root": str(tmp_path), "operation": "python.inventory"},
        )
    )
    tool_names = asyncio.run(list_tools(server))

    assert {
        "research",
        "python_inventory",
        "git_history",
        "git_line_origins",
    } <= set(tool_names)
    assert report["schema_version"] == "1"
    assert report["status"] == "ok"
    assert report["operation"] == "python.inventory"
    assert report["query"] == {"repository_root": str(tmp_path)}
    data = report["data"]
    assert data["language"] == "python"
    assert data["files"][0] == {
        "path": "bad_encoding.py",
        "module": "bad_encoding",
        "module_kind": "module",
        "bytes": 2,
        "lines": 1,
        "parse_status": "unreadable",
    }
    assert data["files"][1]["path"] == "broken.py"
    assert data["files"][1]["module"] == "broken"
    assert data["files"][1]["module_kind"] == "module"
    assert data["files"][1]["bytes"] == 11
    assert data["files"][1]["lines"] == 1
    assert data["files"][1]["parse_status"] == "syntax_error"
    assert_syntax_error_details(data["files"][1]["syntax_error"], "def nope(:\n")
    assert data["files"][2] == {
        "path": "pkg/__init__.py",
        "module": "pkg",
        "module_kind": "package",
        "bytes": 15,
        "lines": 1,
        "parse_status": "ok",
    }
    assert data["files"][3] == {
        "path": "pkg/service.py",
        "module": "pkg.service",
        "module_kind": "module",
        "bytes": 59,
        "lines": 2,
        "parse_status": "ok",
    }
    assert_unreadable_file_warning(data["warnings"][0], "bad_encoding.py")
    assert_invalid_python_warning(data["warnings"][1], "broken.py")


def test_every_admitted_operation_has_a_typed_frontend() -> None:
    async def inspect_tools() -> list[str]:
        async with Client(create_server()) as client:
            return [tool.name for tool in await client.list_tools()]

    typed_names = {
        "python_inventory",
        "git_history",
        "git_line_origins",
        "python_names",
        "git_cochange_pair",
        "python_imports",
        "python_graph_topology",
        "python_complexity",
        "python_literals",
        "python_groups",
        "python_primitive_density",
        "python_duplicates",
        "git_snapshot",
        "git_distributions",
        "git_hotspots",
        "git_cochange",
        "git_topic",
        "git_topic_hunks",
        "git_topic_walk",
        "git_topic_family",
        "python_term_change_evidence",
        "python_representation_inventory",
        "git_review_packet",
        "git_review_packet_file",
        "git_review_packet_files",
        "git_review_packet_revision",
        "git_cochange_file",
        "git_branch_additions",
        "python_variable_cluster",
        "python_object_lifecycle",
        "python_carrier_guards",
        "python_external_field_rules",
        "python_external_field_rules_history",
        "python_neighborhood",
        "python_neighborhood_structural",
        "python_neighborhood_historical",
        "python_neighborhood_behavioral",
        "python_seed_evidence",
        "python_discriminations",
        "python_tests",
        "python_duplicates_compact",
    }

    assert typed_names <= set(asyncio.run(inspect_tools()))


def test_research_tool_schema_guides_operation_selection() -> None:
    async def inspect_tool() -> object:
        async with Client(create_server()) as client:
            return (await client.list_tools())[0]

    tool = asyncio.run(inspect_tool())

    assert "Compatibility router" in tool.description
    assert "operation-specific typed tool" in tool.description
    operation_schema = tool.inputSchema["properties"]["operation"]
    assert operation_schema["enum"] == list(OPERATION_REGISTRY.names())
    assert {"git.history", "python.inventory", "python.tests"} <= set(operation_schema["enum"])


def test_python_inventory_tool_has_a_typed_contract() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_inventory")
            result = await client.call_tool(
                "python_inventory",
                {"repository_root": "/repo"},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "tracked Python files" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "python.inventory"


def test_git_history_tool_has_a_typed_bounded_contract() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "git_history")
            result = await client.call_tool(
                "git_history",
                {"repository_root": "/repo", "since_unix_time": 1, "limit": 10},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "bounded Git history" in tool.description
    assert tool.inputSchema["required"] == ["repository_root", "since_unix_time", "limit"]
    assert set(tool.inputSchema["properties"]) == {
        "repository_root",
        "since_unix_time",
        "limit",
    }
    assert result["operation"] == "git.history"


def test_git_line_origins_tool_has_named_inputs() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "git_line_origins")
            result = await client.call_tool(
                "git_line_origins",
                {
                    "repository_root": "/repo",
                    "revision": "HEAD",
                    "path": "service.py",
                    "lines": [1],
                },
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "revision" in tool.description
    assert tool.inputSchema["required"] == ["repository_root", "revision", "path", "lines"]
    assert set(tool.inputSchema["properties"]) == {
        "repository_root",
        "revision",
        "path",
        "lines",
    }
    assert result["operation"] == "git.line_origins"


def test_python_names_tool_has_a_required_term() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_names")
            result = await client.call_tool(
                "python_names",
                {"repository_root": "/repo", "term": "payment"},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "symbol" in tool.description
    assert tool.inputSchema["required"] == ["repository_root", "term"]
    assert set(tool.inputSchema["properties"]) == {"repository_root", "term"}
    assert result["operation"] == "python.names"


def test_git_cochange_pair_tool_has_two_paths_and_bounds() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "git_cochange_pair")
            result = await client.call_tool(
                "git_cochange_pair",
                {
                    "repository_root": "/repo",
                    "left_path": "a.py",
                    "right_path": "b.py",
                    "since_unix_time": 1,
                    "limit": 10,
                },
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "two repository-relative paths" in tool.description
    assert tool.inputSchema["required"] == [
        "repository_root",
        "left_path",
        "right_path",
        "since_unix_time",
        "limit",
    ]
    assert set(tool.inputSchema["properties"]) == {
        "repository_root",
        "left_path",
        "right_path",
        "since_unix_time",
        "limit",
    }
    assert result["operation"] == "git.cochange.pair"


def test_python_imports_tool_has_a_repository_only_contract() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_imports")
            result = await client.call_tool(
                "python_imports",
                {"repository_root": "/repo"},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "imports" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "python.imports"


def test_python_graph_topology_tool_has_a_repository_only_contract() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_graph_topology")
            result = await client.call_tool(
                "python_graph_topology",
                {"repository_root": "/repo"},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "import graph" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "python.graph_topology"


def test_python_complexity_tool_has_a_repository_only_contract(tmp_path: Path) -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_complexity")
            result = await client.call_tool(
                "python_complexity",
                {"repository_root": str(tmp_path)},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "complexity" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "python.complexity"


def test_python_structural_complexity_rejects_unadmitted_measure(tmp_path: Path) -> None:
    measure = "cyclomatic"

    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_structural_complexity")
            result = await client.call_tool(
                "python_structural_complexity",
                {"repository_root": str(tmp_path), "measure": measure},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert tool.inputSchema["required"] == ["repository_root", "measure"]
    assert set(tool.inputSchema["properties"]) == {"repository_root", "measure"}
    assert result == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.structural_complexity",
        "query": {"repository_root": str(tmp_path), "measure": measure},
        "error": {
            "code": "unsupported_measure",
            "message": f"Structural complexity measure '{measure}' is not admitted yet.",
        },
    }


@pytest.mark.parametrize(
    ("measure", "body", "expected_count"),
    [
        ("operands", "return x + x + 1 + 1", 2),
        ("operations", "value = x.c.d + x.c.d\n    return value", 6),
        ("paths", "for a in x:\n        for b in a:\n            pass", 4),
    ],
)
def test_python_structural_complexity_reports_admitted_measure(
    tmp_path: Path, measure: str, body: str, expected_count: int
) -> None:
    write_python(tmp_path, "example.py", f"def f(x):\n    {body}\n")
    git_repository(tmp_path, "example.py")

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            result = await client.call_tool(
                "python_structural_complexity",
                {"repository_root": str(tmp_path), "measure": measure},
            )
            return result.data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    assert result["operation"] == "python.structural_complexity"
    assert result["query"] == {"repository_root": str(tmp_path), "measure": measure}
    assert result["data"]["measure"] == measure
    assert [
        (row["path"], row["qualified_name"], row["line"], row["count"])
        for row in result["data"]["functions"]
    ] == [("example.py", "f", 1, expected_count)]


def test_python_function_profile_combines_evidence_for_one_exact_method(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "example.py",
        "def choose():\n    pass\n\n"
        "class Service:\n"
        "    def choose(self, x: int, order: Order):\n"
        "        if x:\n"
        "            return order\n"
        "        return None\n",
    )
    git_repository(tmp_path, "example.py")
    query = {
        "repository_root": str(tmp_path),
        "path": "example.py",
        "qualified_name": "Service.choose",
    }

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            return (await client.call_tool("python_function_profile", query)).data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    assert result["query"] == query
    profile = result["data"]
    assert profile["match_status"] == "found"
    assert profile["function"] == {
        "path": "example.py",
        "qualified_name": "Service.choose",
        "kind": "method",
        "line": 5,
        "column": 4,
        "end_line": 8,
    }
    assert profile["complexity"]["cyclomatic_count"] == 2
    assert profile["primitive_density"] == {
        "primitive_count": 1,
        "specialized_count": 1,
        "total_count": 2,
        "primitive_ratio": 0.5,
    }
    assert profile["structural_complexity"] == {
        "operands": {"count": 4},
        "operations": {"count": 0},
        "paths": {"count": 2},
    }


@pytest.mark.parametrize(
    ("qualified_name", "status"), [("missing", "not_found"), ("choose", "ambiguous")]
)
def test_python_function_profile_reports_unresolved_identity(
    tmp_path: Path, qualified_name: str, status: str
) -> None:
    write_python(tmp_path, "example.py", "def choose(): pass\ndef choose(): pass\n")
    git_repository(tmp_path, "example.py")

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            result = await client.call_tool(
                "python_function_profile",
                {
                    "repository_root": str(tmp_path),
                    "path": "example.py",
                    "qualified_name": qualified_name,
                },
            )
            return result.data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    assert result["data"]["match_status"] == status
    assert "function" not in result["data"]


def test_python_function_profiles_reports_each_requested_target_in_order(tmp_path: Path) -> None:
    write_python(tmp_path, "a.py", "def first(): pass\ndef second(): pass\n")
    write_python(tmp_path, "b.py", "def first(x: int): return x\n")
    git_repository(tmp_path, "a.py", "b.py")
    targets = [
        {"path": "b.py", "qualified_name": "first"},
        {"path": "a.py", "qualified_name": "missing"},
        {"path": "a.py", "qualified_name": "second"},
        {"path": "a.py", "qualified_name": "first"},
    ]

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            result = await client.call_tool(
                "python_function_profiles", {"repository_root": str(tmp_path), "targets": targets}
            )
            return result.data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    assert result["query"] == {"repository_root": str(tmp_path), "targets": targets}
    profiles = result["data"]["profiles"]
    assert [profile["target"] for profile in profiles] == targets
    assert [profile["match_status"] for profile in profiles] == [
        "found",
        "not_found",
        "found",
        "found",
    ]
    assert profiles[0]["primitive_density"]["primitive_count"] == 1
    assert profiles[2]["function"]["line"] == 2
    assert profiles[3]["function"]["line"] == 1


def test_python_class_profile_selects_exact_class_and_bounds_methods(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "example.py",
        "class Service: pass\n"
        "class Outer:\n"
        "    class Service:\n"
        "        count: int = 0\n"
        "        order: Order\n"
        "        def choose(self, x: int): return x\n"
        "        async def reset(self): pass\n"
        "        class Nested:\n"
        "            def unrelated(self): pass\n",
    )
    git_repository(tmp_path, "example.py")
    query = {
        "repository_root": str(tmp_path),
        "path": "example.py",
        "qualified_name": "Outer.Service",
        "limit": 1,
    }

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            return (await client.call_tool("python_class_profile", query)).data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    assert result["query"] == query
    profile = result["data"]
    assert profile["class"]["qualified_name"] == "Outer.Service"
    assert profile["class"]["line"] == 3
    assert profile["field_density"]["primitive_count"] == 1
    assert profile["field_density"]["specialized_count"] == 1
    assert profile["method_count"] == 2
    assert profile["methods_truncated"] is True
    assert [method["function"]["qualified_name"] for method in profile["methods"]] == [
        "Outer.Service.choose"
    ]
    assert profile["methods"][0]["primitive_density"]["primitive_count"] == 1


def test_python_class_profile_reports_direct_field_reads_and_writes(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "example.py",
        "class Counter:\n"
        "    count: int\n"
        "    def increment(receiver, other):\n"
        "        def nested(): return receiver.count\n"
        "        receiver.count += other.count\n"
        "        receiver.undeclared = 1\n"
        "        return receiver.count\n"
        "    def reset(self): self.count = 0\n"
        "    @staticmethod\n"
        "    def unrelated(receiver): return receiver.count\n",
    )
    git_repository(tmp_path, "example.py")

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            result = await client.call_tool(
                "python_class_profile",
                {
                    "repository_root": str(tmp_path),
                    "path": "example.py",
                    "qualified_name": "Counter",
                },
            )
            return result.data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    increment, reset, unrelated = result["data"]["methods"]
    evidence = increment["field_accesses"]
    assert evidence["site_count"] == 2
    assert evidence["truncated"] is False
    assert [(site["field"], site["line"], site["operations"]) for site in evidence["sites"]] == [
        ("count", 5, ["read", "write"]),
        ("count", 7, ["read"]),
    ]
    assert [site["operations"] for site in reset["field_accesses"]["sites"]] == [["write"]]
    assert unrelated["field_accesses"]["sites"] == []


def test_python_function_profile_reports_bounded_if_guard_locations(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "example.py",
        "def choose(x):\n"
        "    def nested():\n"
        "        if x: pass\n" + "".join(f"    if x == {index}: pass\n" for index in range(17)),
    )
    git_repository(tmp_path, "example.py")

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            result = await client.call_tool(
                "python_function_profile",
                {
                    "repository_root": str(tmp_path),
                    "path": "example.py",
                    "qualified_name": "choose",
                },
            )
            return result.data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    guards = result["data"]["if_guards"]
    assert guards["site_count"] == 17
    assert guards["truncated"] is True
    assert [site["line"] for site in guards["sites"]] == list(range(4, 20))
    assert guards["sites"][0] == {"line": 4, "column": 7, "end_line": 4, "end_column": 13}


def test_python_function_profile_reports_bounded_comparisons(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "example.py",
        "def check(x):\n"
        "    def nested(): return x is None\n"
        "    if 0 < x <= 10: pass\n" + "".join(f"    x != {index}\n" for index in range(16)),
    )
    git_repository(tmp_path, "example.py")

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            result = await client.call_tool(
                "python_function_profile",
                {"repository_root": str(tmp_path), "path": "example.py", "qualified_name": "check"},
            )
            return result.data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    comparisons = result["data"]["comparisons"]
    assert comparisons["site_count"] == 17
    assert comparisons["truncated"] is True
    assert [site["line"] for site in comparisons["sites"]] == list(range(3, 19))
    assert comparisons["sites"][0] == {
        "line": 3,
        "column": 7,
        "end_line": 3,
        "end_column": 18,
        "operators": ["lt", "lt_eq"],
    }
    assert comparisons["sites"][1]["operators"] == ["not_eq"]
    assert result["data"]["if_guards"]["sites"] == [
        {"line": 3, "column": 7, "end_line": 3, "end_column": 18}
    ]


def test_python_function_profile_reports_bounded_attribute_accesses(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "example.py",
        "def update(item):\n"
        "    def nested(): return item.hidden\n"
        "    item.count += item.step\n"
        "    item.ready = True\n"
        "    del item.old\n" + "    item.count\n" * 14,
    )
    git_repository(tmp_path, "example.py")

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            result = await client.call_tool(
                "python_function_profile",
                {
                    "repository_root": str(tmp_path),
                    "path": "example.py",
                    "qualified_name": "update",
                },
            )
            return result.data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    accesses = result["data"]["attribute_accesses"]
    assert accesses["site_count"] == 17
    assert accesses["truncated"] is True
    assert len(accesses["sites"]) == 16
    assert accesses["sites"][:3] == [
        {"attribute": "count", "line": 3, "column": 4, "operations": ["read", "write"]},
        {"attribute": "step", "line": 3, "column": 18, "operations": ["read"]},
        {"attribute": "ready", "line": 4, "column": 4, "operations": ["write"]},
    ]


def test_python_function_profile_reports_comprehension_structure(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "example.py",
        "def collect(rows):\n"
        "    def nested(): return {x for x in rows}\n"
        "    return [[x if x else 0 for x in row if x] for row in rows for _ in row if row]\n",
    )
    git_repository(tmp_path, "example.py")

    async def call_tool() -> dict:
        async with Client(create_server()) as client:
            result = await client.call_tool(
                "python_function_profile",
                {
                    "repository_root": str(tmp_path),
                    "path": "example.py",
                    "qualified_name": "collect",
                },
            )
            return result.data

    result = asyncio.run(call_tool())

    assert result["status"] == "ok", result
    profile = result["data"]
    assert profile["structural_complexity"]["operations"] == {"count": 1}
    assert profile["structural_complexity"]["paths"] == {"count": 1}
    evidence = profile["comprehensions"]
    assert evidence["site_count"] == 2
    assert evidence["truncated"] is False
    assert evidence["sites"][0]["line"] == evidence["sites"][1]["line"] == 3
    assert [
        (
            site["generator_count"],
            site["filter_count"],
            site["conditional_result"],
            site["nested_comprehension"],
        )
        for site in evidence["sites"]
    ] == [(2, 1, False, True), (1, 1, True, False)]


def test_python_literals_tool_has_a_repository_only_contract(tmp_path: Path) -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_literals")
            result = await client.call_tool(
                "python_literals",
                {"repository_root": str(tmp_path)},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "literals" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "python.literals"


def test_python_groups_tool_has_a_repository_only_contract(tmp_path: Path) -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_groups")
            result = await client.call_tool(
                "python_groups",
                {"repository_root": str(tmp_path)},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "groups" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "python.groups"


def test_python_primitive_density_tool_has_a_repository_only_contract(tmp_path: Path) -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_primitive_density")
            result = await client.call_tool(
                "python_primitive_density",
                {"repository_root": str(tmp_path)},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "primitive" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "python.primitive_density"


def test_python_duplicates_tool_has_a_repository_only_contract(tmp_path: Path) -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "python_duplicates")
            result = await client.call_tool(
                "python_duplicates",
                {"repository_root": str(tmp_path)},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "duplicate" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "python.duplicates"


def test_git_snapshot_tool_has_a_repository_only_contract(tmp_path: Path) -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "git_snapshot")
            result = await client.call_tool(
                "git_snapshot",
                {"repository_root": str(tmp_path)},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "snapshot" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "git.snapshot"


def test_git_distributions_tool_has_a_repository_only_contract(tmp_path: Path) -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "git_distributions")
            result = await client.call_tool(
                "git_distributions",
                {"repository_root": str(tmp_path)},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "distribution" in tool.description
    assert tool.inputSchema["required"] == ["repository_root"]
    assert set(tool.inputSchema["properties"]) == {"repository_root"}
    assert result["operation"] == "git.distributions"


def test_git_hotspots_tool_has_a_typed_bounded_contract() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "git_hotspots")
            result = await client.call_tool(
                "git_hotspots",
                {"repository_root": "/repo", "since_unix_time": 1, "limit": 10},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "hotspot" in tool.description
    assert tool.inputSchema["required"] == ["repository_root", "since_unix_time", "limit"]
    assert set(tool.inputSchema["properties"]) == {
        "repository_root",
        "since_unix_time",
        "limit",
    }
    assert result["operation"] == "git.hotspots"


def test_git_cochange_tool_has_a_typed_bounded_contract() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "git_cochange")
            result = await client.call_tool(
                "git_cochange",
                {"repository_root": "/repo", "since_unix_time": 1, "limit": 10},
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "co-change" in tool.description
    assert tool.inputSchema["required"] == ["repository_root", "since_unix_time", "limit"]
    assert set(tool.inputSchema["properties"]) == {
        "repository_root",
        "since_unix_time",
        "limit",
    }
    assert result["operation"] == "git.cochange"


def test_git_review_packet_file_has_a_typed_path_contract() -> None:
    async def inspect_and_call() -> tuple[object, dict]:
        async with Client(create_server()) as client:
            tools = await client.list_tools()
            tool = next(tool for tool in tools if tool.name == "git_review_packet_file")
            result = await client.call_tool(
                "git_review_packet_file",
                {
                    "repository_root": "/repo",
                    "path": "service.py",
                    "since_unix_time": 1,
                    "limit": 10,
                },
            )
            return tool, result.data

    tool, result = asyncio.run(inspect_and_call())

    assert "one repository-relative file" in tool.description
    assert tool.inputSchema["required"] == [
        "repository_root",
        "path",
        "since_unix_time",
        "limit",
    ]
    assert set(tool.inputSchema["properties"]) == {
        "repository_root",
        "path",
        "since_unix_time",
        "limit",
    }
    assert result["operation"] == "git.review_packet.file"


def test_research_tool_reports_external_field_rules(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "orders.py",
        "class Order:\n"
        "    status: str\n"
        "    total: int\n"
        "\n"
        "def close(order: Order):\n"
        "    if order.status == 'open':\n"
        "        return order.total\n"
        "\n"
        "def summarize(order: Order):\n"
        "    if order.status == 'open':\n"
        "        return order.status, order.total\n",
    )
    git_repository(tmp_path, "orders.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.external_field_rules",
                "term": "Order",
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="python.external_field_rules",
        repository_root=str(tmp_path),
        term="Order",
    )
    assert data["carrier"] == "Order"
    assert data["affinities"][0]["fields"] == ["status", "total"]
    assert data["rules"][0]["normalized"] == {
        "field": "status",
        "operator": "==",
        "value": "'open'",
    }


def test_research_tool_reports_bounded_external_field_rule_history(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "orders.py",
        "class Order:\n    status: str\n\ndef close(order: Order):\n    return order.status\n",
    )
    git_repository(tmp_path, "orders.py")
    git_commit(tmp_path, "add order", "orders.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.external_field_rules.history",
                "term": "Order",
                "since_unix_time": 1,
                "limit": 10,
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="python.external_field_rules.history",
        repository_root=str(tmp_path),
        term="Order",
        since_unix_time=1,
        limit=10,
    )
    assert data["history_evidence"]["files"][0]["path"] == "orders.py"


def test_graph_topology_uses_module_identity_for_import_edges(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/__init__.py", "import pkg.a\n")
    write_python(tmp_path, "pkg/a.py", "value = 1\n")
    write_python(tmp_path, "pkg/b.py", "import pkg\nimport pkg.a\n")
    git_repository(tmp_path, "pkg")

    report = asyncio.run(
        call_research(
            create_server(),
            {"repository_root": str(tmp_path), "operation": "python.graph_topology"},
        )
    )
    data = assert_ok_report(
        report,
        operation="python.graph_topology",
        repository_root=str(tmp_path),
    )

    assert data["nodes"] == ["pkg", "pkg.a", "pkg.b"]
    assert {(edge["source"], edge["target"]) for edge in data["edges"]} == {
        ("pkg", "pkg.a"),
        ("pkg.b", "pkg"),
        ("pkg.b", "pkg.a"),
    }
    assert data["topology"]["component_sizes"] == [3]


def test_graph_topology_resolves_absolute_imports_in_src_layout(tmp_path: Path) -> None:
    write_python(tmp_path, "src/pkg/__init__.py", "from .a import value\n")
    write_python(tmp_path, "src/pkg/a.py", "value = 1\n")
    write_python(tmp_path, "src/pkg/b.py", "import pkg\nimport pkg.a\nimport external.a\n")
    git_repository(tmp_path, "src")

    report = asyncio.run(
        call_research(
            create_server(),
            {"repository_root": str(tmp_path), "operation": "python.graph_topology"},
        )
    )
    data = assert_ok_report(
        report,
        operation="python.graph_topology",
        repository_root=str(tmp_path),
    )

    assert {edge["target"] for edge in data["edges"] if edge["source"] == "src.pkg.b"} == {
        "src.pkg",
        "src.pkg.a",
        "module:external.a",
    }
    assert "module:pkg.a" not in data["nodes"]
    assert "module:pkg" not in data["nodes"]
    assert "src.pkg.__init__" not in data["nodes"]
    assert {edge["target"] for edge in data["edges"] if edge["source"] == "src.pkg"} == {
        "src.pkg.a"
    }


def test_graph_topology_preserves_parameters_and_formula_evidence(tmp_path: Path) -> None:
    write_python(tmp_path, "a.py", "value = 1\n")
    write_python(tmp_path, "b.py", "import a\n")
    git_repository(tmp_path, "a.py", "b.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {"repository_root": str(tmp_path), "operation": "python.graph_topology"},
        )
    )
    data = assert_ok_report(
        report,
        operation="python.graph_topology",
        repository_root=str(tmp_path),
    )

    topology = data["topology"]
    assert topology["parameters"] == {
        "language": "python",
        "pathspec": "*.py",
        "tracked_by": "git",
    }
    assert topology["formulas"] == {
        "average_degree": "sum(degrees) / node_count",
        "average_edge_weight": "sum(edge_weights) / edge_count",
        "bridge_score": "sum(edge_betweenness) / node_degree",
        "bridge_edge_ratio": "bridge_edge_count / edge_count",
        "cross_community_edge_ratio": "cross_community_edge_count / edge_count",
    }


def test_graph_topology_reports_zero_ratios_for_isolated_nodes(tmp_path: Path) -> None:
    write_python(tmp_path, "standalone.py", "value = 1\n")
    git_repository(tmp_path, "standalone.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {"repository_root": str(tmp_path), "operation": "python.graph_topology"},
        )
    )
    data = assert_ok_report(
        report,
        operation="python.graph_topology",
        repository_root=str(tmp_path),
    )

    topology = data["topology"]
    assert topology["node_count"] == 1
    assert topology["edge_count"] == 0
    assert topology["component_sizes"] == [1]
    assert topology["bridge_edge_ratio"] == 0.0
    assert topology["cross_community_edge_ratio"] == 0.0


def test_research_tool_rejects_non_admitted_operations_with_stable_shape() -> None:
    server = create_server()

    rejection = research(
        server,
        {"repository_root": "/repo/two", "operation": "git.affinity"},
    )

    assert rejection["schema_version"] == "1"
    assert rejection["status"] == "rejected"
    assert rejection["operation"] == "git.affinity"
    assert rejection["query"] == {"repository_root": "/repo/two"}
    assert rejection["error"]["code"] == "not_implemented"
    assert rejection["error"]["message"] == (
        "No repository research capabilities have been admitted yet."
    )
    assert rejection["error"]["correction"]["action"] == (
        "Retry with one of the admitted operation names."
    )


def test_research_tool_corrects_unknown_operation_with_admitted_names() -> None:
    rejection = research(
        create_server(),
        {"repository_root": "/repo", "operation": "python.unknown"},
    )

    assert rejection["error"]["correction"] == {
        "action": "Retry with one of the admitted operation names.",
        "valid_operations": list(OPERATION_REGISTRY.names()),
    }


def test_git_topic_missing_commit_rejects_without_irrelevant_bounds_in_query() -> None:
    server = create_server()

    rejection = asyncio.run(
        call_research(
            server,
            {
                "repository_root": "/repo",
                "operation": "git.topic",
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    assert rejection == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.topic",
        "query": {"repository_root": "/repo"},
        "error": {
            "code": "invalid_query",
            "message": "A commit reference is required for git.topic.",
        },
    }


def test_git_topic_reports_one_commit_without_irrelevant_bounds_in_query(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    commit_sha = git_commit(tmp_path, "initial import")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "git.topic",
                "term": commit_sha,
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="git.topic",
        repository_root=str(tmp_path),
        term=commit_sha,
    )
    assert data["commit_sha"] == commit_sha
    assert data["subject"] == "initial import"
    assert data["status"] == "initial"
    assert data["changes"] == [
        {
            "status": "A",
            "path": "pkg/service.py",
            "previous_path": None,
            "hunk_status": "initial",
            "hunks": [],
        }
    ]


def test_git_topic_invalid_commit_retains_invalid_query_envelope(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    git_commit(tmp_path, "initial import")
    server = create_server()

    rejection = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "git.topic",
                "term": "missing-commit",
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    assert rejection == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.topic",
        "query": {"repository_root": str(tmp_path), "term": "missing-commit"},
        "error": {
            "code": "invalid_query",
            "message": "tip_sha must be a Git SHA: missing-commit",
        },
    }


def test_git_topic_hunks_missing_commit_rejects_without_irrelevant_bounds_in_query() -> None:
    server = create_server()

    rejection = asyncio.run(
        call_research(
            server,
            {
                "repository_root": "/repo",
                "operation": "git.topic_hunks",
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    assert rejection == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.topic_hunks",
        "query": {"repository_root": "/repo"},
        "error": {
            "code": "invalid_query",
            "message": "A commit reference is required for git.topic_hunks.",
        },
    }


def test_git_topic_hunks_reports_one_commit_without_irrelevant_bounds_in_query(
    tmp_path: Path,
) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    git_commit(tmp_path, "initial import")
    write_python(tmp_path, "pkg/service.py", "value = 2\n")
    commit_sha = git_commit(tmp_path, "adjust service", "pkg/service.py")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "git.topic_hunks",
                "term": commit_sha,
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="git.topic_hunks",
        repository_root=str(tmp_path),
        term=commit_sha,
    )
    assert data["commit_sha"] == commit_sha
    assert len(data["hunks"]) == 1
    assert data["hunks"][0]["path"] == "pkg/service.py"
    assert data["hunks"][0]["lines"] == ["-value = 1", "+value = 2"]


def test_git_topic_walk_missing_commit_rejects_without_bounds_in_query() -> None:
    server = create_server()

    rejection = asyncio.run(
        call_research(
            server,
            {
                "repository_root": "/repo",
                "operation": "git.topic_walk",
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    assert rejection == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.topic_walk",
        "query": {"repository_root": "/repo"},
        "error": {
            "code": "invalid_query",
            "message": "A commit reference is required for git.topic_walk.",
        },
    }


def test_git_topic_family_missing_commit_rejects_without_bounds_in_query() -> None:
    server = create_server()

    rejection = asyncio.run(
        call_research(
            server,
            {
                "repository_root": "/repo",
                "operation": "git.topic_family",
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    assert rejection == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.topic_family",
        "query": {"repository_root": "/repo"},
        "error": {
            "code": "invalid_query",
            "message": "A commit reference is required for git.topic_family.",
        },
    }


@pytest.mark.parametrize(
    ("bounds", "query", "message"),
    [
        (
            {"limit": 2},
            {"repository_root": "/repo", "term": "topic", "limit": 2},
            "A positive since_unix_time is required for git.topic_family.",
        ),
        (
            {"since_unix_time": 1, "limit": 0},
            {
                "repository_root": "/repo",
                "term": "topic",
                "since_unix_time": 1,
                "limit": 0,
            },
            "A positive limit is required for git.topic_family.",
        ),
    ],
)
def test_git_topic_family_rejects_missing_or_non_positive_bounds(
    bounds: dict[str, int], query: dict[str, object], message: str
) -> None:
    server = create_server()

    rejection = asyncio.run(
        call_research(
            server,
            {
                "repository_root": "/repo",
                "operation": "git.topic_family",
                "term": "topic",
                **bounds,
            },
        )
    )

    assert rejection == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.topic_family",
        "query": query,
        "error": {"code": "invalid_query", "message": message},
    }


def test_git_topic_family_reports_a_bounded_family_in_the_query_envelope(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    first = git_commit(tmp_path, "initial import")
    write_python(tmp_path, "pkg/service.py", "value = 2\n")
    topic = git_commit(tmp_path, "adjust service", "pkg/service.py")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "git.topic_family",
                "term": topic,
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="git.topic_family",
        repository_root=str(tmp_path),
        term=topic,
        since_unix_time=1,
        limit=2,
    )
    assert data["topic_sha"] == topic
    assert data["topic_metadata"]["sha"] == topic
    assert data["budget_limit"] == 2
    assert [commit["sha"] for commit in data["history_commits"]] == [topic, first]


def test_git_topic_family_normalizes_a_short_topic_reference(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    first = git_commit(tmp_path, "initial import")
    write_python(tmp_path, "pkg/service.py", "value = 2\n")
    topic = git_commit(tmp_path, "adjust service", "pkg/service.py")
    short_topic = topic[:7]

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "git.topic_family",
                "term": short_topic,
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="git.topic_family",
        repository_root=str(tmp_path),
        term=short_topic,
        since_unix_time=1,
        limit=2,
    )
    assert data["topic_sha"] == topic
    assert [commit["sha"] for commit in data["history_commits"]] == [topic, first]


def test_git_topic_family_reports_matches_unmatched_hunks_and_ancestry(tmp_path: Path) -> None:
    initial = (
        "\n".join(
            ["value = 0", *(f"context_{index} = {index}" for index in range(1, 16)), "other = 0"]
        )
        + "\n"
    )
    write_python(tmp_path, "a.py", initial)
    git_repository(tmp_path, "a.py")
    git_commit(tmp_path, "initial")
    write_python(tmp_path, "a.py", initial.replace("value = 0", "value = 1", 1))
    prior = git_commit(tmp_path, "change a", "a.py")
    write_python(tmp_path, "a.py", initial)
    git_commit(tmp_path, "reset a", "a.py")
    topic_source = initial.replace("value = 0", "value = 1", 1).replace("other = 0", "other = 2", 1)
    write_python(tmp_path, "a.py", topic_source)
    topic = git_commit(tmp_path, "change a and other", "a.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "git.topic_family",
                "term": topic,
                "since_unix_time": 1,
                "limit": 5,
            },
        )
    )
    data = assert_ok_report(
        report,
        operation="git.topic_family",
        repository_root=str(tmp_path),
        term=topic,
        since_unix_time=1,
        limit=5,
    )

    assert data["termination"] == "exhausted"
    assert any(member["commit_sha"] == prior for member in data["members"])
    assert any(
        match["prior_commit_sha"] == prior
        and match["method"]
        in {
            "exact_normalized_body",
            "context_overlap",
            "range_overlap",
        }
        for match in data["matches"]
    )
    assert any(hunk["path"] == "a.py" for hunk in data["unmatched_hunks"])
    assert any(edge["child_commit_sha"] == prior for edge in data["ancestry_edges"])
    assert any(
        transition["commit_sha"] == prior and transition["status"] == "modified"
        for transition in data["path_transitions"]
    )


@pytest.mark.parametrize(
    ("bounds", "query", "message"),
    [
        (
            {"limit": 2},
            {"repository_root": "/repo", "term": "topic", "limit": 2},
            "A positive since_unix_time is required for git.topic_walk.",
        ),
        (
            {"since_unix_time": 0, "limit": 2},
            {
                "repository_root": "/repo",
                "term": "topic",
                "since_unix_time": 0,
                "limit": 2,
            },
            "A positive since_unix_time is required for git.topic_walk.",
        ),
        (
            {"since_unix_time": 1},
            {"repository_root": "/repo", "term": "topic", "since_unix_time": 1},
            "A positive limit is required for git.topic_walk.",
        ),
        (
            {"since_unix_time": 1, "limit": 0},
            {
                "repository_root": "/repo",
                "term": "topic",
                "since_unix_time": 1,
                "limit": 0,
            },
            "A positive limit is required for git.topic_walk.",
        ),
    ],
)
def test_git_topic_walk_rejects_missing_or_non_positive_bounds(
    bounds: dict[str, int], query: dict[str, object], message: str
) -> None:
    server = create_server()

    rejection = asyncio.run(
        call_research(
            server,
            {
                "repository_root": "/repo",
                "operation": "git.topic_walk",
                "term": "topic",
                **bounds,
            },
        )
    )

    assert rejection == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.topic_walk",
        "query": query,
        "error": {"code": "invalid_query", "message": message},
    }


def test_git_topic_walk_reports_bounded_first_parent_history(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    first = git_commit(tmp_path, "initial import")
    write_python(tmp_path, "pkg/service.py", "value = 2\n")
    second = git_commit(tmp_path, "adjust service", "pkg/service.py")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "git.topic_walk",
                "term": second,
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="git.topic_walk",
        repository_root=str(tmp_path),
        term=second,
        since_unix_time=1,
        limit=2,
    )
    assert data["topic_sha"] == second
    assert data["termination"] == "root"
    assert data["commits"][0]["parent_shas"] == [first]
    assert data["commits"][1]["parent_shas"] == []
    assert data["commits"][0]["changes"] == [
        {"status": "M", "path": "pkg/service.py", "previous_path": None}
    ]
    assert data["commits"][0]["hunk_status"] == "available"
    assert data["commits"][0]["hunks"]
    assert data["commits"][1]["changes"] == [
        {"status": "A", "path": "pkg/service.py", "previous_path": None}
    ]
    assert data["commits"][1]["hunk_status"] == "initial"
    assert data["commits"][1]["hunks"] == []


def test_research_tool_reports_bounded_git_history_context(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    first = git_commit(tmp_path, "initial import")
    write_python(tmp_path, "pkg/service.py", "value = 2\n")
    second = git_commit(tmp_path, "adjust service", "pkg/service.py")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "git.history",
            "since_unix_time": 1,
            "limit": 2,
        },
    )
    data = assert_ok_report(
        report,
        operation="git.history",
        repository_root=str(tmp_path),
        since_unix_time=1,
        limit=2,
    )
    assert data["report_version"] == "1"
    assert data["repository_root"] == str(tmp_path)
    assert data["tip_revision"] == "HEAD"
    assert data["since_unix_time"] == 1
    assert data["limit"] == 2
    assert data["commit_count"] == 2
    assert data["truncated"] is False
    assert data["source_file_filter"] == {
        "tracked_by": "git",
        "language": "python",
        "pathspec": "*.py",
        "tip_revision": "HEAD",
    }
    assert data["commits"] == [
        {
            "sha": second,
            "parent_shas": [first],
            "committed_unix_time": data["commits"][0]["committed_unix_time"],
            "subject": "adjust service",
        },
        {
            "sha": first,
            "parent_shas": [],
            "committed_unix_time": data["commits"][1]["committed_unix_time"],
            "subject": "initial import",
        },
    ]


def test_research_tool_reports_git_hotspots(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    git_commit(tmp_path, "initial import")
    write_python(tmp_path, "pkg/service.py", "value = 2\nvalue2 = 3\n")
    git_commit(tmp_path, "adjust service", "pkg/service.py")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "git.hotspots",
            "since_unix_time": 1,
            "limit": 10,
        },
    )
    data = assert_ok_report(
        report,
        operation="git.hotspots",
        repository_root=str(tmp_path),
        since_unix_time=1,
        limit=10,
    )
    assert data["commit_count"] == 2
    assert data["truncated"] is False
    assert data["files"][0]["path"] == "pkg/service.py"


def test_research_tool_reports_git_history_snapshot(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    git_commit(tmp_path, "initial")
    write_python(tmp_path, "pkg/service.py", "value = 2\n")
    git_commit(tmp_path, "update", "pkg/service.py")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "git.snapshot",
            "since_unix_time": 1,
            "limit": 10,
        },
    )
    data = assert_ok_report(
        report,
        operation="git.snapshot",
        repository_root=str(tmp_path),
        since_unix_time=1,
        limit=10,
    )
    assert data["files"][0]["path"] == "pkg/service.py"
    assert data["files"][0]["commit_count"] == 2


def test_research_tool_reports_git_distributions(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "value = 1\n")
    git_repository(tmp_path, "pkg")
    git_commit(tmp_path, "feat: initial")
    write_python(tmp_path, "pkg/service.py", "value = 2\n")
    git_commit(tmp_path, "routine maintenance", "pkg/service.py")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "git.distributions",
            "since_unix_time": 1,
            "limit": 10,
        },
    )
    data = assert_ok_report(
        report,
        operation="git.distributions",
        repository_root=str(tmp_path),
        since_unix_time=1,
        limit=10,
    )
    assert data["weeks"]
    assert data["unknown_category_count"] == 1


def test_research_tool_reports_global_git_cochange(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/a.py", "a = 1\n")
    write_python(tmp_path, "pkg/b.py", "b = 1\n")
    git_repository(tmp_path, "pkg")
    git_commit(tmp_path, "initial pair")
    write_python(tmp_path, "pkg/a.py", "a = 2\n")
    write_python(tmp_path, "pkg/b.py", "b = 2\n")
    git_commit(tmp_path, "adjust pair", "pkg/a.py", "pkg/b.py")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "git.cochange",
            "since_unix_time": 1,
            "limit": 10,
        },
    )
    data = assert_ok_report(
        report,
        operation="git.cochange",
        repository_root=str(tmp_path),
        since_unix_time=1,
        limit=10,
    )
    assert data["eligible_commit_count"] == 2
    assert data["pairs"][0]["left_path"] == "pkg/a.py"
    assert data["pairs"][0]["right_path"] == "pkg/b.py"
    assert data["pairs"][0]["score"] == 2.0
    assert data["pairs"][0]["commit_count"] == 2


def test_research_tool_reports_focus_file_cochange(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/a.py", "a = 1\n")
    write_python(tmp_path, "pkg/b.py", "b = 1\n")
    git_repository(tmp_path, "pkg")
    git_commit(tmp_path, "initial pair")
    write_python(tmp_path, "pkg/a.py", "a = 2\n")
    write_python(tmp_path, "pkg/b.py", "b = 2\n")
    git_commit(tmp_path, "adjust pair", "pkg/a.py", "pkg/b.py")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "git.cochange.file",
            "term": "pkg/a.py",
            "since_unix_time": 1,
            "limit": 10,
        },
    )
    data = assert_ok_report(
        report,
        operation="git.cochange.file",
        repository_root=str(tmp_path),
        term="pkg/a.py",
        since_unix_time=1,
        limit=10,
    )
    assert data["focus_path"] == "pkg/a.py"
    assert len(data["pairs"]) == 1
    assert data["pairs"][0]["right_path"] == "pkg/b.py"
    assert data["pairs"][0]["score"] == 2.0


def test_research_tool_reports_explicit_pair_cochange(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/a.py", "a = 1\n")
    write_python(tmp_path, "pkg/b.py", "b = 1\n")
    git_repository(tmp_path, "pkg")
    git_commit(tmp_path, "initial pair")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "git.cochange.pair",
            "left_path": "pkg/a.py",
            "right_path": "pkg/b.py",
            "since_unix_time": 1,
            "limit": 10,
        },
    )
    data = assert_ok_report(
        report,
        operation="git.cochange.pair",
        repository_root=str(tmp_path),
        since_unix_time=1,
        limit=10,
        left_path="pkg/a.py",
        right_path="pkg/b.py",
    )
    assert report["query"]["left_path"] == "pkg/a.py"
    assert report["query"]["right_path"] == "pkg/b.py"
    assert data["pair"]["score"] == 1.0


def test_research_tool_rejects_pair_without_both_paths() -> None:
    server = create_server()

    rejection = research(
        server,
        {
            "repository_root": "/repo",
            "operation": "git.cochange.pair",
            "left_path": "pkg/a.py",
            "since_unix_time": 1,
            "limit": 10,
        },
    )

    assert rejection["error"]["code"] == "invalid_query"


def test_research_tool_rejects_focus_file_cochange_without_term() -> None:
    server = create_server()

    rejection = research(
        server,
        {
            "repository_root": "/repo",
            "operation": "git.cochange.file",
            "since_unix_time": 1,
            "limit": 10,
        },
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "A focus file term is required for git.cochange.file.",
    }


def test_research_tool_rejects_non_relative_focus_file() -> None:
    server = create_server()

    rejection = research(
        server,
        {
            "repository_root": "/repo",
            "operation": "git.cochange.file",
            "term": "/pkg/a.py",
            "since_unix_time": 1,
            "limit": 10,
        },
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "focus_path must be repository-relative.",
    }


def test_research_tool_rejects_git_cochange_without_bounds() -> None:
    server = create_server()

    rejection = research(
        server,
        {"repository_root": "/repo", "operation": "git.cochange"},
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "A positive since_unix_time is required for git.cochange.",
    }


def test_research_tool_rejects_git_hotspots_without_bounds() -> None:
    server = create_server()

    rejection = research(
        server,
        {"repository_root": "/repo", "operation": "git.hotspots"},
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "A positive since_unix_time is required for git.hotspots.",
    }


def test_research_tool_rejects_git_history_without_explicit_since_boundary() -> None:
    server = create_server()

    rejection = research(
        server,
        {"repository_root": "/repo", "operation": "git.history", "limit": 10},
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "A positive since_unix_time is required for git.history.",
    }


def test_research_tool_rejects_git_history_without_explicit_limit() -> None:
    server = create_server()

    rejection = research(
        server,
        {"repository_root": "/repo", "operation": "git.history", "since_unix_time": 1},
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "A positive limit is required for git.history.",
    }


def test_research_tool_reports_git_history_failure_evidence(tmp_path: Path) -> None:
    server = create_server()

    rejection = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "git.history",
            "since_unix_time": 1,
            "limit": 10,
        },
    )

    assert rejection["status"] == "rejected"
    assert rejection["error"]["code"] == "repository_access_failed"
    assert rejection["error"]["returncode"] != 0
    assert rejection["error"]["command"][:2] == ["git", "-C"]


def test_research_tool_reports_python_complexity(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "pkg/logic.py",
        (
            "class Service:\n"
            "    def decide(self, value: int) -> int:\n"
            "        if value > 10:\n"
            "            return value\n"
            "        for item in range(value):\n"
            "            if item % 2 == 0 and item > 3:\n"
            "                return item\n"
            "        return 0\n"
            "\n"
            "def outer(flag: bool) -> int:\n"
            "    def inner(sample: int) -> int:\n"
            "        return sample\n"
            "    if flag:\n"
            "        return inner(1)\n"
            "    return inner(0)\n"
        ),
    )
    git_repository(tmp_path, "pkg")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {"repository_root": str(tmp_path), "operation": "python.complexity"},
        )
    )
    data = assert_ok_report(
        report,
        operation="python.complexity",
        repository_root=str(tmp_path),
    )

    assert data["language"] == "python"
    assert data["warnings"] == []
    assert data["functions"] == [
        {
            "path": "pkg/logic.py",
            "qualified_name": "Service.decide",
            "kind": "method",
            "line": 2,
            "column": 4,
            "end_line": 8,
            "max_nesting_depth": 2,
            "branch_count": 3,
            "line_count": 7,
            "cyclomatic_count": 5,
        },
        {
            "path": "pkg/logic.py",
            "qualified_name": "outer",
            "kind": "function",
            "line": 10,
            "column": 0,
            "end_line": 15,
            "max_nesting_depth": 1,
            "branch_count": 1,
            "line_count": 6,
            "cyclomatic_count": 2,
        },
        {
            "path": "pkg/logic.py",
            "qualified_name": "outer.inner",
            "kind": "function",
            "line": 11,
            "column": 4,
            "end_line": 12,
            "max_nesting_depth": 0,
            "branch_count": 0,
            "line_count": 2,
            "cyclomatic_count": 1,
        },
    ]


def test_research_tool_reports_python_complexity_parse_warnings(tmp_path: Path) -> None:
    write_python(tmp_path, "broken.py", "def nope(:\n")
    write_bytes(tmp_path, "bad_encoding.py", b"\xff\n")
    git_repository(tmp_path, "broken.py", "bad_encoding.py")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {"repository_root": str(tmp_path), "operation": "python.complexity"},
        )
    )
    data = assert_ok_report(
        report,
        operation="python.complexity",
        repository_root=str(tmp_path),
    )

    assert data["language"] == "python"
    assert data["functions"] == []
    warnings = data["warnings"]
    assert_unreadable_file_warning(warnings[0], "bad_encoding.py")
    assert_invalid_python_warning(warnings[1], "broken.py")


def test_research_tool_calls_are_independent(tmp_path: Path) -> None:
    write_python(tmp_path, "alpha.py", "alpha = 1\n")
    other = tmp_path / "other"
    write_python(other, "beta.py", "beta = 1\n")
    git_repository(tmp_path, "alpha.py", "other")
    git_repository(other, "beta.py")

    server = create_server()

    first = research(
        server,
        {"repository_root": str(tmp_path), "operation": "python.inventory"},
    )
    second = research(
        server,
        {"repository_root": str(other), "operation": "python.inventory"},
    )

    assert [item["path"] for item in first["data"]["files"]] == [
        "alpha.py",
        "other/beta.py",
    ]
    assert [item["path"] for item in second["data"]["files"]] == ["beta.py"]


def test_research_tool_admits_python_inventory(tmp_path) -> None:
    (tmp_path / "module.py").write_text("answer = 42\n")
    git_repository(tmp_path, "module.py")
    server = create_server()

    report = research(
        server,
        {"repository_root": str(tmp_path), "operation": "python.inventory"},
    )

    assert report["status"] == "ok"
    assert report["operation"] == "python.inventory"
    assert report["data"]["files"][0]["path"] == "module.py"


def test_research_tool_reports_python_name_occurrences(tmp_path: Path) -> None:
    write_python(tmp_path, "orders.py", "class OrderBook:\n    pass\n")
    git_repository(tmp_path, "orders.py")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "python.names",
            "term": "order",
        },
    )

    assert report["status"] == "ok"
    assert report["query"]["term"] == "order"
    assert report["data"]["occurrences"][0] == {
        "path": "orders.py",
        "line": 1,
        "column": 0,
        "name": "OrderBook",
        "kind": "class",
    }


def test_research_tool_reports_structural_import_target_edges(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "service.py",
        "from app.models import Payment\n\ndef quote():\n    return Payment()\n",
    )
    git_repository(tmp_path, "service.py")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.structural",
                "term": "Payment",
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="python.neighborhood.structural",
        repository_root=str(tmp_path),
        term="Payment",
    )
    assert {
        "seed": "Payment",
        "neighbor": "app.models",
        "weight": 1,
        "reason": "import target",
    } in data["edges"]


def test_research_tool_preserves_structural_edge_provenance(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "service.py",
        "def payment(amount, total):\n    amount = total\n    return amount + total\n",
    )
    git_repository(tmp_path, "service.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.structural",
                "term": "amount",
            },
        )
    )
    data = assert_ok_report(
        report,
        operation="python.neighborhood.structural",
        repository_root=str(tmp_path),
        term="amount",
    )

    assert {
        "seed": "amount",
        "neighbor": "total",
        "weight": 3,
        "reason": "repeated co-occurrence",
    } in data["edges"]
    assert {
        "seed": "amount",
        "neighbor": "total",
        "weight": 1,
        "reason": "shared scope",
    } in data["edges"]


def test_behavioral_tool_discovers_the_git_root_from_a_subdirectory(tmp_path: Path) -> None:
    write_python(tmp_path, "service.py", "amount.validate()\n")
    write_python(tmp_path, "nested/other.py", "ignored = 0\n")
    git_repository(tmp_path, "service.py", "nested")

    async def call_behavioral():
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "python_neighborhood_behavioral",
                    {"repository_root": str(tmp_path / "nested"), "seed": "amount"},
                )
            ).data

    data = assert_ok_report(
        asyncio.run(call_behavioral()),
        operation="python.neighborhood.behavioral",
        repository_root=str(tmp_path / "nested"),
        term="amount",
    )

    assert data["files_scanned"] == 2
    assert {edge["locations"][0]["path"] for edge in data["edges"]} == {"service.py"}


@pytest.mark.parametrize(
    ("directory", "seed", "error_code"),
    [
        ("missing", "amount", "not_a_repository"),
        ("ordinary", "amount", "not_a_repository"),
        ("repo", "not an identifier", "invalid_query"),
    ],
)
def test_behavioral_request_distinguishes_repository_and_seed_errors(
    tmp_path: Path, directory: str, seed: str, error_code: str
) -> None:
    (tmp_path / "ordinary").mkdir()
    repo = tmp_path / "repo"
    write_python(repo, "service.py", "amount.validate()\n")
    git_repository(repo, "service.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path / directory),
                "operation": "python.neighborhood.behavioral",
                "term": seed,
            },
        )
    )

    assert report["status"] == "rejected"
    assert report["error"]["code"] == error_code


def test_research_tool_preserves_behavioral_field_roles_and_locations(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "service.py",
        "def update(order):\n    order.total = 1\n    del order.total\n    return order.total\n",
    )
    git_repository(tmp_path, "service.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.behavioral",
                "term": "order",
            },
        )
    )
    data = assert_ok_report(
        report,
        operation="python.neighborhood.behavioral",
        repository_root=str(tmp_path),
        term="order",
    )

    assert {
        "seed": "order",
        "neighbor": "total",
        "reason": "field access",
        "weight": 3,
        "locations": [
            {"path": "service.py", "line": 2, "column": 4, "access": "write"},
            {"path": "service.py", "line": 3, "column": 8, "access": "delete"},
            {"path": "service.py", "line": 4, "column": 11, "access": "read"},
        ],
    } in data["edges"]


def test_research_tool_preserves_behavioral_argument_evidence(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "service.py",
        "def update(order, amount):\n    validate(order, amount)\n    persist(value=order)\n",
    )
    git_repository(tmp_path, "service.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.behavioral",
                "term": "order",
            },
        )
    )
    data = assert_ok_report(
        report,
        operation="python.neighborhood.behavioral",
        repository_root=str(tmp_path),
        term="order",
    )

    assert {
        "seed": "order",
        "neighbor": "validate",
        "reason": "passed as argument",
        "weight": 1,
        "locations": [{"path": "service.py", "line": 2, "column": 4, "argument_index": 0}],
    } in data["edges"]
    assert {
        "seed": "order",
        "neighbor": "persist",
        "reason": "passed as argument",
        "weight": 1,
        "locations": [{"path": "service.py", "line": 3, "column": 4, "argument": "value"}],
    } in data["edges"]


def test_research_tool_preserves_comparison_operator_evidence(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "service.py",
        "def compare(amount, limit):\n    return amount < limit\n",
    )
    git_repository(tmp_path, "service.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.behavioral",
                "term": "amount",
            },
        )
    )
    data = assert_ok_report(
        report,
        operation="python.neighborhood.behavioral",
        repository_root=str(tmp_path),
        term="amount",
    )

    assert {
        "seed": "amount",
        "neighbor": "limit",
        "reason": "type/enum comparison",
        "weight": 1,
        "locations": [{"path": "service.py", "line": 2, "column": 20, "operator": "lt"}],
    } in data["edges"]


def test_research_tool_bounds_chained_comparison_evidence(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "service.py",
        "def compare(amount, limit, maximum):\n    return amount < limit < maximum\n",
    )
    git_repository(tmp_path, "service.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.behavioral",
                "term": "amount",
            },
        )
    )
    data = assert_ok_report(
        report,
        operation="python.neighborhood.behavioral",
        repository_root=str(tmp_path),
        term="amount",
    )

    assert {
        "seed": "amount",
        "neighbor": "limit",
        "reason": "type/enum comparison",
        "weight": 1,
        "locations": [{"path": "service.py", "line": 2, "column": 20, "operator": "lt"}],
    } in data["edges"]
    assert not any(edge["neighbor"] == "maximum" for edge in data["edges"])


def test_research_tool_reports_behavioral_parse_failures_without_losing_valid_edges(
    tmp_path: Path,
) -> None:
    write_python(tmp_path, "valid.py", "def compare(amount, limit):\n    return amount < limit\n")
    write_python(tmp_path, "broken.py", "def compare(:\n")
    git_repository(tmp_path, "valid.py", "broken.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.behavioral",
                "term": "amount",
            },
        )
    )
    data = assert_ok_report(
        report,
        operation="python.neighborhood.behavioral",
        repository_root=str(tmp_path),
        term="amount",
    )

    assert any(edge["neighbor"] == "limit" for edge in data["edges"])
    assert any(
        failure["path"] == "broken.py" and failure["message"] for failure in data["parse_failures"]
    )


def test_research_tool_reports_plain_import_alias_target_edges(tmp_path: Path) -> None:
    write_python(tmp_path, "service.py", "import app.models as Payment\nPayment.quote()\n")
    git_repository(tmp_path, "service.py")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.structural",
                "term": "Payment",
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="python.neighborhood.structural",
        repository_root=str(tmp_path),
        term="Payment",
    )
    assert {
        "seed": "Payment",
        "neighbor": "app.models",
        "weight": 1,
        "reason": "import target",
    } in data["edges"]


def test_research_tool_reports_relative_import_target_edges(tmp_path: Path) -> None:
    write_python(tmp_path, "pkg/service.py", "from .models import Payment\nPayment()\n")
    git_repository(tmp_path, "pkg/service.py")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.structural",
                "term": "Payment",
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="python.neighborhood.structural",
        repository_root=str(tmp_path),
        term="Payment",
    )
    assert {
        "seed": "Payment",
        "neighbor": "pkg.models",
        "weight": 1,
        "reason": "import target",
    } in data["edges"]


def test_research_tool_reports_python_import_edges(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "pkg/service.py",
        "import os\nfrom pkg.helpers import helper\n",
    )
    write_python(tmp_path, "pkg/helpers.py", "def helper():\n    return 1\n")
    git_repository(tmp_path, "pkg")
    server = create_server()

    report = research(
        server,
        {"repository_root": str(tmp_path), "operation": "python.imports"},
    )
    data = assert_ok_report(
        report,
        operation="python.imports",
        repository_root=str(tmp_path),
    )

    assert data["language"] == "python"
    assert data["warnings"] == []
    assert data["edges"] == [
        {
            "path": "pkg/service.py",
            "source_module": "pkg.service",
            "target_module": "os",
            "imported_names": [],
            "relative_level": 0,
            "line": 1,
        },
        {
            "path": "pkg/service.py",
            "source_module": "pkg.service",
            "target_module": "pkg.helpers",
            "imported_names": ["helper"],
            "relative_level": 0,
            "line": 2,
        },
    ]


def test_research_tool_rejects_python_names_without_term() -> None:
    server = create_server()

    rejection = research(
        server,
        {"repository_root": "/repo", "operation": "python.names"},
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "A term is required for python.names.",
    }


def test_research_tool_reports_git_failure_evidence(tmp_path: Path) -> None:
    server = create_server()

    rejection = research(
        server,
        {"repository_root": str(tmp_path), "operation": "python.inventory"},
    )

    assert rejection["status"] == "rejected"
    assert rejection["error"]["code"] == "repository_access_failed"
    assert rejection["error"]["returncode"] != 0
    assert rejection["error"]["command"][:2] == ["git", "-C"]


def test_research_tool_rejects_missing_repository_root() -> None:
    server = create_server()

    rejection = research(
        server,
        {
            "repository_root": "/repo/missing",
            "operation": "python.imports",
            "term": "Widget",
            "since_unix_time": 123,
            "limit": 7,
            "left_path": "left.py",
            "right_path": "right.py",
        },
    )

    assert rejection == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.imports",
        "query": {
            "repository_root": "/repo/missing",
            "term": "Widget",
            "since_unix_time": 123,
            "limit": 7,
            "left_path": "left.py",
            "right_path": "right.py",
        },
        "error": {
            "code": "not_a_repository",
            "message": "Repository is not a directory: /repo/missing",
        },
    }


def test_research_tool_reports_repeated_python_literals(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "app.py",
        'def first():\n    return "retry", 42\n\ndef second():\n    return "retry", 42\n',
    )
    git_repository(tmp_path, "app.py")
    server = create_server()

    report = research(
        server,
        {"repository_root": str(tmp_path), "operation": "python.literals"},
    )

    assert report["status"] == "ok"
    assert report["operation"] == "python.literals"
    assert [
        (item["kind"], item["value"], item["count"]) for item in report["data"]["literals"]
    ] == [
        ("integer", "42", 2),
        ("string", "retry", 2),
    ]


def test_research_tool_reports_duplicate_python_helpers(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "pkg/helpers.py",
        (
            "def first(item, limit):\n"
            "    if item > limit:\n"
            "        return item - limit\n"
            "    return limit - item\n\n"
            "def second(value, cap):\n"
            "    if value > cap:\n"
            "        return value - cap\n"
            "    return cap - value\n"
        ),
    )
    git_repository(tmp_path, "pkg")
    server = create_server()

    report = research(
        server,
        {"repository_root": str(tmp_path), "operation": "python.duplicates"},
    )

    assert report["status"] == "ok"
    assert report["operation"] == "python.duplicates"
    assert [item["qualified_name"] for item in report["data"]["groups"][0]["occurrences"]] == [
        "first",
        "second",
    ]
    assert [
        (
            item["left"]["qualified_name"],
            item["right"]["qualified_name"],
        )
        for item in report["data"]["pairs"]
    ] == [("first", "second")]
    assert report["data"]["groups"][0]["fingerprint_digest"].startswith("sha256:")
    assert (
        report["data"]["groups"][0]["fingerprint_digest"]
        == report["data"]["pairs"][0]["fingerprint_digest"]
    )
    assert report["data"]["groups"][0]["shape"]["kind"] == "function"
    assert report["data"]["groups"][0]["shape"] == report["data"]["pairs"][0]["shape"]


def test_research_tool_reports_compact_duplicate_helpers_and_rejects_other_details(
    tmp_path: Path,
) -> None:
    write_python(
        tmp_path,
        "pkg/helpers.py",
        (
            "def first(item, limit):\n"
            "    if item > limit:\n"
            "        return item - limit\n"
            "    return limit - item\n\n"
            "def second(value, cap):\n"
            "    if value > cap:\n"
            "        return value - cap\n"
            "    return cap - value\n"
        ),
    )
    git_repository(tmp_path, "pkg")
    server = create_server()

    compact = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "python.duplicates.compact",
                "detail": "compact",
            },
        )
    )
    assert compact["status"] == "ok"
    assert compact["query"]["detail"] == "compact"
    assert "fingerprint" not in compact["data"]["groups"][0]
    assert compact["data"]["groups"][0]["fingerprint_digest"].startswith("sha256:")
    assert compact["data"]["groups"][0]["occurrences"][0]["qualified_name"] == "first"
    assert "pairs" not in compact["data"]

    rejected = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "python.duplicates.compact",
                "detail": "full",
            },
        )
    )
    assert rejected == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.duplicates.compact",
        "query": {"repository_root": str(tmp_path), "detail": "full"},
        "error": {
            "code": "invalid_query",
            "message": "detail must be 'compact' for python.duplicates.compact.",
        },
    }


def test_research_tool_reports_python_type_discriminations(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "pkg/service.py",
        (
            "from enum import Enum\n\n"
            "class Status(Enum):\n"
            '    OPEN = "open"\n'
            '    CLOSED = "closed"\n\n'
            'LABELS = {Status.OPEN: "Open", Status.CLOSED: "Closed"}\n\n'
            "def describe(status):\n"
            "    if status is Status.OPEN:\n"
            "        return LABELS[Status.OPEN]\n"
            "    if Status.CLOSED == status:\n"
            "        return LABELS[Status.CLOSED]\n"
            "    return LABELS[status]\n"
        ),
    )
    git_repository(tmp_path, "pkg")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "python.discriminations",
            "term": "Status",
        },
    )

    assert report["status"] == "ok"
    assert report["operation"] == "python.discriminations"
    assert report["query"]["term"] == "Status"
    assert [item["member"] for item in report["data"]["comparisons"]] == ["OPEN", "CLOSED"]


def test_research_tool_reports_python_test_candidates_for_selected_symbol(tmp_path: Path) -> None:
    source = (
        "from app.service import collect_payment, collect_payment as pay\n\n"
        "def test_collect_payment_path():\n"
        "    collect_payment()\n"
    )
    write_python(
        tmp_path,
        "tests/test_service.py",
        source,
    )
    git_repository(tmp_path, "tests")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "python.tests",
            "term": "collect_payment",
        },
    )

    assert report["status"] == "ok"
    assert report["operation"] == "python.tests"
    assert report["query"]["term"] == "collect_payment"
    assert [item["qualified_name"] for item in report["data"]["candidates"]] == [
        "test_collect_payment_path"
    ]
    assert [
        {
            key: item[key]
            for key in (
                "path",
                "module",
                "relative_level",
                "imported_name",
                "local_name",
            )
        }
        for item in report["data"]["matching_imports"]
    ] == [
        {
            "path": "tests/test_service.py",
            "module": "app.service",
            "relative_level": 0,
            "imported_name": "collect_payment",
            "local_name": "collect_payment",
        },
        {
            "path": "tests/test_service.py",
            "module": "app.service",
            "relative_level": 0,
            "imported_name": "collect_payment",
            "local_name": "pay",
        },
    ]
    source_line = source.splitlines()[0]
    for item in report["data"]["matching_imports"]:
        assert source_line[item["column"] :].startswith(item["imported_name"])


def test_research_tool_reports_bounded_historical_neighborhood(tmp_path: Path) -> None:
    write_python(tmp_path, "a.py", "def payment():\n    return 1\n")
    write_python(tmp_path, "b.py", "def helper():\n    return 1\n")
    git_repository(tmp_path, "a.py", "b.py")
    git_commit(tmp_path, "initial", "a.py", "b.py")
    write_python(tmp_path, "a.py", "def payment():\n    return 2\n")
    write_python(tmp_path, "b.py", "def helper():\n    return 2\n")
    git_commit(tmp_path, "co-change", "a.py", "b.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.neighborhood.historical",
                "term": "payment",
                "since_unix_time": 1,
                "limit": 5,
            },
        )
    )
    data = assert_ok_report(
        report,
        operation="python.neighborhood.historical",
        repository_root=str(tmp_path),
        term="payment",
        since_unix_time=1,
        limit=5,
    )

    assert data["seed_paths"] == ["a.py"]
    assert any(
        edge["seed_path"] == "a.py" and edge["neighbor_path"] == "b.py" for edge in data["edges"]
    )
    assert data["source_file_filter"]["tracked_by"] == "git"
    assert data["since_unix_time"] == 1
    assert data["limit"] == 5


def test_research_tool_preserves_seed_evidence_sections(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "service.py",
        "def advance(order):\n    if order.status == 'open':\n        order.close()\n",
    )
    git_repository(tmp_path, "service.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.seed_evidence",
                "term": "order",
            },
        )
    )
    data = assert_ok_report(
        report,
        operation="python.seed_evidence",
        repository_root=str(tmp_path),
        term="order",
    )

    assert data["seed"] == "order"
    assert data["source"] == "python.neighborhood"
    assert data["counts"]["files_scanned"] == 1
    assert data["provenance"]["operation"] == "python.neighborhood"
    assert data["provenance"]["parse_failures"] == []
    assert data["carrier_guards"]["carrier"] == "order"
    assert data["object_lifecycle"] is not None


def test_research_tool_reports_python_carrier_guards(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "pkg/service.py",
        (
            "def advance(order):\n"
            "    if order.status != 'open':\n"
            "        return\n"
            "    order.closed = True\n"
        ),
    )
    git_repository(tmp_path, "pkg")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "python.carrier_guards",
                "term": "order",
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="python.carrier_guards",
        repository_root=str(tmp_path),
        term="order",
    )
    assert data["carrier"] == "order"
    assert [item["control_shape"] for item in data["occurrences"]] == ["early_exit"]
    assert data["occurrences"][0]["exit_kind"] == "return"


def test_seed_evidence_composite_includes_carrier_guards_for_identifier(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "pkg/service.py",
        "def advance(order):\n    if order.status == 'open':\n        order.close()\n",
    )
    git_repository(tmp_path, "pkg")
    server = create_server()

    report = asyncio.run(
        call_research(
            server,
            {
                "repository_root": str(tmp_path),
                "operation": "python.seed_evidence",
                "term": "order",
            },
        )
    )

    data = assert_ok_report(
        report,
        operation="python.seed_evidence",
        repository_root=str(tmp_path),
        term="order",
    )
    assert data["carrier_guards"]["carrier"] == "order"
    assert data["carrier_guards"]["occurrences"][0]["path"] == "pkg/service.py"


def test_research_tool_rejects_python_discriminations_without_term() -> None:
    server = create_server()

    rejection = research(
        server,
        {"repository_root": "/repo", "operation": "python.discriminations"},
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "A term is required for python.discriminations.",
    }


def test_research_tool_rejects_python_carrier_guards_without_term() -> None:
    server = create_server()

    rejection = asyncio.run(
        call_research(
            server,
            {"repository_root": "/repo", "operation": "python.carrier_guards"},
        )
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "A carrier name is required for python.carrier_guards.",
    }


def test_research_tool_rejects_unsafe_carrier_guards_path() -> None:
    server = create_server()

    rejection = asyncio.run(
        call_research(
            server,
            {
                "repository_root": "/repo",
                "operation": "python.carrier_guards",
                "term": "order",
                "path": "../secret.py",
            },
        )
    )

    assert rejection["status"] == "rejected"
    assert rejection["error"]["code"] == "invalid_query"


def test_research_tool_rejects_python_tests_without_term() -> None:
    server = create_server()

    rejection = research(
        server,
        {"repository_root": "/repo", "operation": "python.tests"},
    )

    assert rejection["error"] == {
        "code": "invalid_query",
        "message": "A term is required for python.tests.",
    }


def test_research_tool_reports_line_origins(tmp_path: Path) -> None:
    write_python(tmp_path, "service.py", "value = 1\n")
    git_repository(tmp_path, "service.py")
    git_commit(tmp_path, "initial", "service.py")
    server = create_server()

    report = research(
        server,
        {
            "repository_root": str(tmp_path),
            "operation": "git.line_origins",
            "term": "HEAD",
            "path": "service.py",
            "lines": [1],
        },
    )
    assert report["status"] == "ok"
    assert report["data"]["origins"][0]["text"] == "value = 1"


def test_review_packet_characterizes_composite_sources(tmp_path: Path) -> None:
    write_python(tmp_path, "service.py", "def collect():\n    return 1\n")
    git_repository(tmp_path, "service.py")
    git_commit(tmp_path, "initial", "service.py")
    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "git.review_packet",
                "since_unix_time": 1,
                "limit": 1,
            },
        )
    )

    assert report["status"] == "ok"
    assert report["data"]["scope"]["limit"] == 1
    assert "files" in report["data"]["history"]
    assert set(report["data"]["inventory"]) == {
        "hotspots",
        "duplicates",
        "repeated_groups",
        "distributions",
        "branch_growth",
        "ownership",
    }
    assert {"names", "dependencies", "tests"} <= set(report["data"])
    data = report["data"]
    names = data["names"]
    dependencies = data["dependencies"]
    tests = data["tests"]
    assert [name["name"] for name in names] == ["collect"]
    assert dependencies["edges"] == []
    assert [mapping["symbol"] for mapping in tests] == ["collect"]


def test_review_packet_file_scopes_history_and_python_context(tmp_path: Path) -> None:
    write_python(tmp_path, "service.py", "def collect():\n    return 1\n")
    write_python(tmp_path, "other.py", "def ignore():\n    return 2\n")
    git_repository(tmp_path, "service.py", "other.py")
    git_commit(tmp_path, "initial", "service.py", "other.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "git.review_packet.file",
                "term": "service.py",
                "since_unix_time": 1,
                "limit": 1,
            },
        )
    )

    assert report["status"] == "ok"
    assert report["data"]["scope"]["path"] == "service.py"
    assert "status" not in report["data"]["inventory"]
    assert [item["path"] for item in report["data"]["inventory"]["hotspots"]["files"]] == [
        "service.py"
    ]
    assert report["data"]["dependencies"]["edges"] == []
    assert report["data"]["dependencies"]["edge_count"] == 0
    assert report["data"]["dependencies"]["edges_truncated"] is False
    assert [item["path"] for item in report["data"]["history"]["files"]] == ["service.py"]
    assert [item["name"] for item in report["data"]["names"]] == ["collect"]


def test_review_packet_revision_walks_from_explicit_tip(tmp_path: Path) -> None:
    write_python(tmp_path, "service.py", "def collect():\n    return 1\n")
    git_repository(tmp_path, "service.py")
    first = git_commit(tmp_path, "first", "service.py")
    write_python(tmp_path, "service.py", "def collect():\n    return 2\n")
    git_commit(tmp_path, "second", "service.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "git.review_packet.revision",
                "term": first,
                "since_unix_time": 1,
                "limit": 1,
            },
        )
    )

    assert report["status"] == "ok"
    assert report["data"]["scope"]["tip_sha"] == first
    assert report["data"]["scope"]["source_evidence"] == "unavailable_at_revision"
    assert report["data"]["names"] == []
    assert report["data"]["tests"] == []
    assert report["data"]["inventory"]["status"] == "unavailable_at_revision"
    assert report["data"]["history"]["files"][0]["recent_commits"] == [first]


@pytest.mark.parametrize(
    ("bounds", "field"),
    [
        ({}, "since_unix_time"),
        ({"limit": 2}, "since_unix_time"),
        ({"since_unix_time": 1}, "limit"),
        ({"since_unix_time": 0, "limit": 2}, "since_unix_time"),
        ({"since_unix_time": 1, "limit": 0}, "limit"),
        ({"since_unix_time": -1, "limit": -2}, "since_unix_time"),
    ],
)
def test_review_packet_files_rejects_invalid_bounds_before_repository_access(bounds, field):
    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": "/missing-repository",
                "operation": "git.review_packet.files",
                "paths": ["service.py"],
                **bounds,
            },
        )
    )

    assert report == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.review_packet.files",
        "query": {"repository_root": "/missing-repository", **bounds},
        "error": {
            "code": "invalid_query",
            "message": f"A positive {field} is required for git.review_packet.files.",
        },
    }


def test_review_packet_files_scopes_to_multiple_paths(tmp_path: Path) -> None:
    write_python(tmp_path, "service.py", "def collect():\n    return 1\n")
    write_python(tmp_path, "other.py", "def ignore():\n    return 2\n")
    git_repository(tmp_path, "service.py", "other.py")
    git_commit(tmp_path, "initial", "service.py", "other.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "git.review_packet.files",
                "paths": ["service.py", "other.py"],
                "since_unix_time": 1,
                "limit": 2,
            },
        )
    )

    assert report["status"] == "ok"
    assert report["data"]["scope"]["paths"] == ["service.py", "other.py"]
    assert [item["path"] for item in report["data"]["names"]] == [
        "other.py",
        "service.py",
    ]


def test_variable_cluster_rejects_without_an_exact_name() -> None:
    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": "/repo",
                "operation": "python.variable_cluster",
            },
        )
    )

    assert report["status"] == "rejected"
    assert report["error"] == {
        "code": "not_implemented",
        "message": "Variable-cluster evidence has not been admitted yet.",
    }


def test_variable_cluster_admits_two_explicit_names(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "sample.py",
        "def adjust(count, limit):\n"
        "    if count < limit:\n"
        "        count += 1\n"
        "        limit -= 1\n",
    )
    git_repository(tmp_path, "sample.py")
    git_commit(tmp_path, "initial", "sample.py")

    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": str(tmp_path),
                "operation": "python.variable_cluster",
                "terms": ["count", "limit"],
                "since_unix_time": 1,
                "limit": 5,
            },
        )
    )

    assert report["status"] == "ok"
    assert report["query"]["terms"] == ["count", "limit"]
    assert report["data"]["names"] == ["count", "limit"]
    assert report["data"]["shared_scopes"] == [{"path": "sample.py", "scope": "adjust"}]
    assert report["data"]["shared_guards"][0]["expression"] == "count < limit"
    assert {item["name"] for item in report["data"]["occurrences"]} == {"count", "limit"}


def test_variable_cluster_rejects_more_than_eight_names() -> None:
    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": "/repo",
                "operation": "python.variable_cluster",
                "terms": [
                    "one",
                    "two",
                    "three",
                    "four",
                    "five",
                    "six",
                    "seven",
                    "eight",
                    "nine",
                ],
            },
        )
    )

    assert report["status"] == "rejected"
    assert report["error"]["code"] == "invalid_query"


def test_variable_cluster_rejects_term_and_terms_together_with_specific_message() -> None:
    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": "/repo",
                "operation": "python.variable_cluster",
                "term": "one",
                "terms": ["one", "two"],
            },
        )
    )

    assert report["status"] == "rejected"
    assert report["error"] == {
        "code": "invalid_query",
        "message": "term and terms are mutually exclusive.",
    }


def test_variable_cluster_preserves_terms_on_repository_error() -> None:
    report = asyncio.run(
        call_research(
            create_server(),
            {
                "repository_root": "/repo/missing",
                "operation": "python.variable_cluster",
                "terms": ["count", "limit"],
            },
        )
    )

    assert report["status"] == "rejected"
    assert report["query"]["terms"] == ["count", "limit"]


def test_research_tool_rejects_object_lifecycle_without_term() -> None:
    report = asyncio.run(
        call_research(
            create_server(),
            {"repository_root": "/repo", "operation": "python.object_lifecycle"},
        )
    )

    assert report["status"] == "rejected"
    assert report["error"] == {
        "code": "invalid_query",
        "message": "A carrier name is required for python.object_lifecycle.",
    }
