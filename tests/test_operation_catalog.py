import asyncio
from dataclasses import replace

import pytest
from fastmcp import Client

from otter_kr import operation_catalog, server


@pytest.fixture
def inventory_definition():
    return server.OPERATION_REGISTRY.find("python.inventory")


@pytest.fixture
def install_catalog(monkeypatch):
    def install(definitions):
        monkeypatch.setattr(server, "OPERATION_CATALOG", definitions)
        monkeypatch.setattr(
            server,
            "OPERATION_REGISTRY",
            server.OperationRegistry(
                {item.operation: item for item in definitions if item.compatibility}
            ),
        )

    return install


def test_a_catalog_entry_is_registered_without_a_separate_registration_list(
    monkeypatch, inventory_definition
):
    definition = replace(
        inventory_definition,
        operation="python.example",
        title="Example collector",
        description="Collect example evidence.",
        typed_invocation=lambda definition, research, **arguments: arguments,
        compatibility=False,
    )
    monkeypatch.setattr(server, "OPERATION_CATALOG", (*server.OPERATION_CATALOG, definition))

    async def discover_and_call():
        async with Client(server.create_server()) as client:
            tools = await client.list_tools()
            result = await client.call_tool("python_example", {"repository_root": "/repo"})
        return tools, result

    tools, result = asyncio.run(discover_and_call())

    assert tools[-1].name == "python_example"
    assert tools[-1].title == "Example collector"
    assert tools[-1].description == "Collect example evidence."
    assert result.data == {"repository_root": "/repo"}


@pytest.mark.parametrize("compatibility", [True, False])
def test_catalog_rejects_duplicate_operation_ids(compatibility, inventory_definition):
    definition = inventory_definition
    duplicate = replace(definition, compatibility=compatibility)

    with pytest.raises(ValueError, match="Duplicate operation: python.inventory"):
        operation_catalog.validate_operation_catalog((definition, duplicate))


def test_catalog_rejects_distinct_operations_with_the_same_tool_name(inventory_definition):
    definition = inventory_definition
    collision = replace(definition, operation="python_inventory", compatibility=False)

    with pytest.raises(ValueError, match="Duplicate tool name: python_inventory"):
        operation_catalog.validate_operation_catalog((definition, collision))


def test_catalog_rejects_a_tool_name_reserved_for_the_compatibility_router(inventory_definition):
    definition = replace(inventory_definition, operation="research")

    with pytest.raises(ValueError, match="Duplicate tool name: research"):
        operation_catalog.validate_operation_catalog((definition,))


def test_catalog_accepts_distinct_operations_without_a_sorting_requirement(inventory_definition):
    definitions = (
        replace(inventory_definition, operation="python.second", compatibility=False),
        replace(inventory_definition, operation="python.first"),
    )

    assert operation_catalog.validate_operation_catalog(definitions) is None


def test_router_help_tracks_catalog_documentation_and_compatibility_parameters(
    install_catalog, inventory_definition
):
    definition = replace(
        inventory_definition,
        description="Inspect a selected seed.",
        parameters=(
            operation_catalog.OperationParameter("repository_root", str),
            operation_catalog.OperationParameter("seed", str, compatibility_name="term"),
            operation_catalog.OperationParameter("detail", str, default="compact"),
            operation_catalog.OperationParameter("limit", int | None, default=None, typed=False),
        ),
    )
    definitions = tuple(
        definition if item.operation == definition.operation else item
        for item in server.OPERATION_CATALOG
    )
    install_catalog(definitions)

    async def discover_help():
        async with Client(server.create_server()) as client:
            tools = await client.list_tools()
        return tools[0].description

    description = asyncio.run(discover_help())

    assert (
        "python.inventory(repository_root, term (seed), detail='compact', limit=None): "
        "Inspect a selected seed."
    ) in description
    assert "python.structural_complexity(" not in description
    assert "python.function_profile(" not in description


def test_router_help_keeps_special_usage_rules_in_the_operation_descriptions():
    async def discover_help():
        async with Client(server.create_server()) as client:
            return (await client.list_tools())[0].description

    description = asyncio.run(discover_help())

    assert "git.line_origins(repository_root, term (revision), path, lines):" in description
    assert "at least one line" in description
    assert "2–8 distinct Python identifiers in terms" in description
    assert "detail='compact' when supplied" in description
    assert "since_unix_time is a positive Unix timestamp" in description
    assert "limit is a positive result cap" in description


def test_a_record_parameter_reaches_both_transports_without_transport_field_edits(
    install_catalog, inventory_definition
):
    definition = replace(
        inventory_definition,
        parameters=(
            operation_catalog.OperationParameter("repository_root", str),
            operation_catalog.OperationParameter("selector", str, compatibility_name="focus"),
            operation_catalog.OperationParameter("depth", int | None, default=None),
        ),
        analyzer=lambda repository, selector, depth: {"selector": selector, "depth": depth},
    )
    definitions = tuple(
        definition if item.operation == definition.operation else item
        for item in server.OPERATION_CATALOG
    )
    install_catalog(definitions)

    async def discover_and_call():
        async with Client(server.create_server()) as client:
            tools = await client.list_tools()
            typed = await client.call_tool(
                "python_inventory",
                {"repository_root": "/repo", "selector": "count", "depth": "2"},
            )
            routed = await client.call_tool(
                "research",
                {
                    "repository_root": "/repo",
                    "operation": "python.inventory",
                    "focus": "count",
                    "depth": "2",
                },
            )
        return tools[0], typed.data, routed.data

    router, typed, routed = asyncio.run(discover_and_call())

    assert router.inputSchema["required"] == ["repository_root", "operation"]
    assert router.inputSchema["properties"]["focus"] == {
        "anyOf": [{"type": "string"}, {"type": "null"}],
        "default": None,
    }
    assert "selector" not in router.inputSchema["properties"]
    assert "measure" not in router.inputSchema["properties"]
    assert typed == routed
    assert routed["data"] == {"selector": "count", "depth": 2}
    assert routed["query"] == {"repository_root": "/repo", "focus": "count", "depth": 2}


@pytest.mark.parametrize("operation, default", [("python.first", 5), ("python.second", 9)])
@pytest.mark.parametrize(
    "supplied, override", [({}, None), ({"depth": None}, None), ({"depth": "2"}, 2)]
)
def test_each_record_owns_omitted_defaults_without_overriding_explicit_nulls(
    install_catalog, inventory_definition, operation, default, supplied, override
):
    definitions = tuple(
        replace(
            inventory_definition,
            operation=name,
            parameters=(
                operation_catalog.OperationParameter("repository_root", str),
                operation_catalog.OperationParameter("depth", int | None, default=value),
            ),
            analyzer=lambda repository, depth: {"depth": depth},
        )
        for name, value in (("python.first", 5), ("python.second", 9))
    )
    install_catalog(definitions)

    async def call_both():
        async with Client(server.create_server()) as client:
            typed = await client.call_tool(
                operation.replace(".", "_"), {"repository_root": "/repo", **supplied}
            )
            routed = await client.call_tool(
                "research", {"repository_root": "/repo", "operation": operation, **supplied}
            )
        return typed.data, routed.data

    typed, routed = asyncio.run(call_both())

    assert typed == routed
    assert routed["data"] == {"depth": override if supplied else default}


def test_a_compatibility_only_parameter_uses_its_record_default_on_both_transports(
    install_catalog, inventory_definition
):
    definition = replace(
        inventory_definition,
        parameters=(
            operation_catalog.OperationParameter("repository_root", str),
            operation_catalog.OperationParameter("depth", int, default=7, typed=False),
        ),
        analyzer=lambda repository, depth: {"depth": depth},
    )
    install_catalog((definition,))

    async def call_both():
        async with Client(server.create_server()) as client:
            typed = await client.call_tool("python_inventory", {"repository_root": "/repo"})
            routed = await client.call_tool(
                "research", {"repository_root": "/repo", "operation": "python.inventory"}
            )
        return typed.data, routed.data

    typed, routed = asyncio.run(call_both())

    assert typed == routed
    assert routed["data"] == {"depth": 7}
