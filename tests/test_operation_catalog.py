import asyncio
from dataclasses import replace

import pytest
from fastmcp import Client

from otter_kr import operation_catalog, server


@pytest.fixture
def inventory_definition():
    return server.OPERATION_REGISTRY.find("python.inventory")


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
