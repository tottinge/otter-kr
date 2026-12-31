"""Class profile defaults and native limits remain separate from target admission."""

import asyncio

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def invoke(arguments):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool("python_class_profile", arguments, raise_on_error=False)

    return asyncio.run(call())


def profile_source(tmp_path, source, *, limit=8):
    write_python(tmp_path, "example.py", source)
    git_repository(tmp_path, "example.py")
    response = invoke(
        {
            "repository_root": str(tmp_path),
            "path": "example.py",
            "qualified_name": "Example",
            "limit": limit,
        }
    ).data
    assert response["status"] == "ok", response
    return response["data"]


@pytest.mark.parametrize("qualified_name", ["Outer.Inner", "factory.Local", "Outer.make.Local"])
def test_class_selection_keeps_nested_lexical_names_and_direct_method_kind(
    tmp_path, qualified_name
):
    write_python(
        tmp_path,
        "nested.py",
        (
            "class Outer:\n"
            "    class Inner:\n"
            "        async def run(self): pass\n"
            "    def make(self):\n"
            "        class Local:\n"
            "            async def run(self): pass\n"
            "def factory():\n"
            "    class Local:\n"
            "        async def run(self): pass\n"
        ),
    )
    git_repository(tmp_path, "nested.py")

    response = invoke(
        {
            "repository_root": str(tmp_path),
            "path": "nested.py",
            "qualified_name": qualified_name,
        }
    ).data

    assert response["status"] == "ok", response
    profile = response["data"]
    assert profile["match_status"] == "found"
    assert profile["class"]["qualified_name"] == qualified_name
    assert profile["method_count"] == 1
    assert [
        (method["function"]["qualified_name"], method["function"]["kind"])
        for method in profile["methods"]
    ] == [(qualified_name + ".run", "method")]


@pytest.mark.parametrize(
    "statement,column,operations",
    [
        ("return receiver.total", 15, ["read"]),
        ("receiver.total = amount", 8, ["write"]),
        ("receiver.total += amount", 8, ["read", "write"]),
        ("del receiver.total", 12, ["delete"]),
    ],
    ids=["read", "write", "augmented-write", "delete"],
)
def test_class_profile_reports_unannotated_receiver_attribute_syntax(
    tmp_path, statement, column, operations
):
    profile = profile_source(
        tmp_path, f"class Example:\n    def apply(receiver, amount):\n        {statement}\n"
    )

    method = profile["methods"][0]
    assert method["receiver_attribute_accesses"] == {
        "site_count": 1,
        "truncated": False,
        "sites": [{"attribute": "total", "line": 3, "column": column, "operations": operations}],
    }
    assert method["field_accesses"] == {"site_count": 0, "truncated": False, "sites": []}
    assert profile["field_density"] == {
        "primitive_count": 0,
        "specialized_count": 0,
        "total_count": 0,
        "primitive_ratio": None,
    }


@pytest.mark.parametrize("extra,total,truncated", [(0, 1, False), (15, 16, False), (16, 17, True)])
def test_receiver_limit_does_not_hide_declared_field_evidence(tmp_path, extra, total, truncated):
    source = (
        "class Example:\n    count: int\n    def inspect(self):\n"
        + "".join(f"        self.extra_{index}\n" for index in range(extra))
        + "        return self.count\n"
    )

    method = profile_source(tmp_path, source)["methods"][0]

    raw = method["receiver_attribute_accesses"]
    assert raw["site_count"] == total
    assert raw["truncated"] is truncated
    assert len(raw["sites"]) == min(total, 16)
    assert method["field_accesses"] == {
        "site_count": 1,
        "truncated": False,
        "sites": [{"field": "count", "line": extra + 4, "column": 15, "operations": ["read"]}],
    }


def test_class_profile_has_no_receiver_sites_when_the_method_has_no_accesses(tmp_path):
    method = profile_source(tmp_path, "class Example:\n    def unused(self): pass\n")["methods"][0]

    assert method["receiver_attribute_accesses"] == {
        "site_count": 0,
        "truncated": False,
        "sites": [],
    }


def test_receiver_sites_exclude_other_objects_aliases_and_nested_scopes(tmp_path):
    profile = profile_source(
        tmp_path,
        "class Example:\n"
        "    def inspect(receiver, other):\n"
        "        alias = receiver\n"
        "        def nested(): return receiver.hidden\n"
        "        class Nested: hidden = receiver.hidden\n"
        "        callback = lambda: receiver.hidden\n"
        "        other.hidden\n"
        "        alias.hidden\n"
        "        receiver.child.value\n"
        "        receiver.refresh()\n",
    )

    assert [
        (site["attribute"], site["operations"])
        for site in profile["methods"][0]["receiver_attribute_accesses"]["sites"]
    ] == [("child", ["read"]), ("refresh", ["read"])]


@pytest.mark.parametrize(
    "method,expected",
    [
        ("    @staticmethod\n    def inspect(receiver): receiver.hidden = 1\n", []),
        ("    @builtins.staticmethod\n    def inspect(receiver): receiver.hidden = 1\n", []),
        ("    def inspect(): foreign.hidden = 1\n", []),
        ("    def inspect(receiver, /): receiver.visible = 1\n", ["visible"]),
        ("    @classmethod\n    def inspect(cls): cls.cache = 1\n", ["cache"]),
    ],
    ids=["static", "qualified-static", "no-receiver", "positional-only", "class-receiver"],
)
def test_receiver_selection_reports_syntax_without_assuming_an_instance(tmp_path, method, expected):
    profile = profile_source(tmp_path, "class Example:\n" + method)

    assert [
        site["attribute"] for site in profile["methods"][0]["receiver_attribute_accesses"]["sites"]
    ] == expected


def test_declared_field_deletes_keep_the_legacy_field_stream_unchanged(tmp_path):
    method = profile_source(
        tmp_path, "class Example:\n    count: int\n    def reset(self): del self.count\n"
    )["methods"][0]

    assert method["field_accesses"] == {"site_count": 0, "truncated": False, "sites": []}
    assert method["receiver_attribute_accesses"]["sites"] == [
        {"attribute": "count", "line": 3, "column": 25, "operations": ["delete"]},
    ]


def test_constructor_stores_and_later_reads_are_visible_without_class_annotations(tmp_path):
    profile = profile_source(
        tmp_path,
        "class Example:\n"
        "    def __init__(self, value):\n"
        "        self.value: int = value\n"
        "    def read(self): return self.value\n",
    )

    assert [
        [
            (site["attribute"], site["operations"])
            for site in method["receiver_attribute_accesses"]["sites"]
        ]
        for method in profile["methods"]
    ] == [[("value", ["write"])], [("value", ["read"])]]
    assert profile["field_density"]["total_count"] == 0


def test_class_profile_schema_preserves_default_and_native_limit_bounds():
    async def discover():
        async with Client(create_server()) as client:
            return next(t for t in await client.list_tools() if t.name == "python_class_profile")

    tool = asyncio.run(discover())
    assert tool.title == "Profile an exact Python class"
    assert tool.inputSchema == {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "repository_root": {"type": "string"},
            "path": {"type": "string"},
            "qualified_name": {"type": "string"},
            "limit": {"type": "integer", "default": 8, "minimum": 1, "maximum": 16},
        },
        "required": ["repository_root", "path", "qualified_name"],
    }


@pytest.mark.parametrize(
    "limit,expected", [({}, 8), ({"limit": 1}, 1), ({"limit": "2"}, 2), ({"limit": 16}, 16)]
)
def test_class_profile_default_coercion_and_method_bounds(tmp_path, limit, expected):
    source = "class Service:\n" + "".join(f"    def m{i}(self): pass\n" for i in range(10))
    write_python(tmp_path, "a.py", source)
    git_repository(tmp_path, "a.py")
    arguments = {
        "repository_root": str(tmp_path),
        "path": "a.py",
        "qualified_name": "Service",
        **limit,
    }
    response = invoke(arguments).data
    assert response["status"] == "ok"
    assert response["query"] == {
        "repository_root": str(tmp_path),
        "path": "a.py",
        "qualified_name": "Service",
        "limit": expected,
    }
    assert response["data"]["method_count"] == 10
    assert response["data"]["methods_truncated"] == (expected < 10)
    assert [m["function"]["qualified_name"] for m in response["data"]["methods"]] == [
        f"Service.m{i}" for i in range(min(10, expected))
    ]


@pytest.mark.parametrize("limit", [0, 17, None])
def test_class_profile_native_limit_validation_precedes_target_and_repository(limit, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid class profile input reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    result = invoke(
        {
            "repository_root": "/unused",
            "path": "/bad.txt",
            "qualified_name": "bad name",
            "limit": limit,
        }
    )
    assert result.is_error
    assert result.data is None


@pytest.mark.parametrize(
    "path,name,message",
    [
        ("/a.py", "", "path must be a repository-relative Python file."),
        ("a.py", "bad name", "qualified_name must be a dot-separated Python identifier."),
    ],
)
def test_class_profile_invalid_target_echoes_the_default_limit(path, name, message, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid class target reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    response = invoke({"repository_root": "/unused", "path": path, "qualified_name": name}).data
    assert response["status"] == "rejected"
    assert response["error"] == {"code": "invalid_query", "message": message}
    assert response["query"] == {
        "repository_root": "/unused",
        "path": path,
        "qualified_name": name,
        "limit": 8,
    }


def test_class_profile_valid_target_retains_repository_failure_query(tmp_path):
    root = str(tmp_path / "absent")
    response = invoke({"repository_root": root, "path": "a.py", "qualified_name": "Service"}).data
    assert response["query"] == {
        "repository_root": root,
        "path": "a.py",
        "qualified_name": "Service",
        "limit": 8,
    }
    assert response["error"] == {
        "code": "not_a_repository",
        "message": f"Repository is not a directory: {root}",
    }


@pytest.mark.parametrize("name,status", [("Missing", "not_found"), ("Service", "ambiguous")])
def test_class_profile_preserves_unresolved_identity(tmp_path, name, status):
    write_python(tmp_path, "a.py", "class Service: pass\nclass Service: pass\n")
    git_repository(tmp_path, "a.py")
    response = invoke(
        {"repository_root": str(tmp_path), "path": "a.py", "qualified_name": name}
    ).data
    assert response["status"] == "ok"
    assert response["data"]["match_status"] == status
    assert "class" not in response["data"]


def test_class_profile_remains_outside_the_compatibility_router():
    async def call():
        async with Client(create_server()) as client:
            return (
                await client.call_tool(
                    "research", {"repository_root": "/unused", "operation": "python.class_profile"}
                )
            ).data

    response = asyncio.run(call())
    assert response["error"]["code"] == "not_implemented"
    assert "python.class_profile" not in response["error"]["correction"]["valid_operations"]
