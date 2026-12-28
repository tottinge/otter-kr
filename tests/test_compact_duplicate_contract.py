"""Optional detail and error-policy contracts for compact duplicate migration."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def invoke(tool, arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def test_compact_discovery_retains_optional_detail_without_a_schema_enum():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                tool
                for tool in await client.list_tools()
                if tool.name == "python_duplicates_compact"
            )

    tool = asyncio.run(discover())
    assert tool.title == "Compact duplicate Python helpers"
    assert "compact duplicate-helper report" in tool.description
    assert "detail='compact' when supplied" in tool.description
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "detail": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
        },
        "required": ["repository_root"],
    }


@pytest.mark.parametrize("detail", [{}, {"detail": None}, {"detail": "compact"}])
@pytest.mark.parametrize("tool", ["python_duplicates_compact", "research"])
def test_compact_accepts_omitted_null_and_compact_details_without_forwarding_them_to_analysis(
    tmp_path, tool, detail
):
    write_python(tmp_path, "owner.py", "value = 1\n")
    git_repository(tmp_path, "owner.py")
    arguments = {"repository_root": str(tmp_path), **detail}
    if tool == "research":
        arguments.update(
            operation="python.duplicates.compact", term="unused", since_unix_time=1, limit=2
        )

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "ok",
        "operation": "python.duplicates.compact",
        "query": {
            "repository_root": str(tmp_path),
            **({"detail": "compact"} if detail.get("detail") else {}),
        },
        "data": {"language": "python", "groups": [], "warnings": []},
    }


@pytest.mark.parametrize("detail", ["", "full"])
@pytest.mark.parametrize("tool", ["python_duplicates_compact", "research"])
def test_compact_rejects_invalid_detail_before_repository_access_and_ignores_unused_fields(
    detail, tool, monkeypatch
):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid detail reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)
    arguments = {"repository_root": "/unused", "detail": detail}
    if tool == "research":
        arguments.update(
            operation="python.duplicates.compact",
            term="unused",
            since_unix_time=0,
            limit=-1,
            left_path="a.py",
            right_path="b.py",
            paths=["ignored.py"],
        )

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.duplicates.compact",
        "query": {"repository_root": "/unused", "detail": detail},
        "error": {
            "code": "invalid_query",
            "message": "detail must be 'compact' for python.duplicates.compact.",
        },
    }


@pytest.mark.parametrize("detail", [{}, {"detail": None}, {"detail": "compact"}])
@pytest.mark.parametrize("tool", ["python_duplicates_compact", "research"])
def test_compact_repository_rejection_does_not_echo_unrelated_compatibility_fields(
    tmp_path, tool, detail
):
    repository = str(tmp_path / "missing")
    arguments = {"repository_root": repository, **detail}
    if tool == "research":
        arguments.update(
            operation="python.duplicates.compact", term="unused", since_unix_time=1, limit=2
        )

    result = invoke(tool, arguments)

    assert not result.is_error
    assert result.data == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.duplicates.compact",
        "query": {
            "repository_root": repository,
            **({"detail": "compact"} if detail.get("detail") else {}),
        },
        "error": {
            "code": "not_a_repository",
            "message": f"Repository is not a directory: {repository}",
        },
    }


@pytest.mark.parametrize("detail", [1, []])
def test_compact_rejects_non_string_details_at_the_transport_boundary(detail, monkeypatch):
    def unexpected_execution(*args, **kwargs):
        pytest.fail("An invalid transport request reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected_execution)

    result = invoke("python_duplicates_compact", {"repository_root": "/unused", "detail": detail})

    assert result.is_error
    assert result.structured_content is None
    assert "type=string_type" in result.content[0].text
