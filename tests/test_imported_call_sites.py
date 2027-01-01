import asyncio
from hashlib import sha256
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.server import create_server
from tests.support import git_repository, write_python


def invoke(arguments, tool="python_imported_call_sites"):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def query_for(root, **changes):
    return {
        "repository_root": str(root),
        "module": "billing.rules",
        "name": "price",
        "paths": ["caller.py"],
        **changes,
    }


def test_call_evidence_identity_and_observations_use_one_capture_even_if_the_file_changes(
    tmp_path, monkeypatch
):
    before = b"from billing.rules import price\nprice(1)\n"
    after = b"from other.rules import price\nprice(2)\n"
    caller = tmp_path / "caller.py"
    caller.write_bytes(before)
    git_repository(tmp_path, "caller.py")
    read_bytes = Path.read_bytes
    reads = []

    def read_then_edit(path):
        content = read_bytes(path)
        if path == caller:
            reads.append(content)
            caller.write_bytes(after)
        return content

    monkeypatch.setattr(Path, "read_bytes", read_then_edit)

    report = invoke(query_for(tmp_path)).data

    assert report["status"] == "ok", report
    selected = report["data"]["files"][0]
    assert selected["source"] == {
        "path": "caller.py",
        "byte_count": len(before),
        "content_sha256": sha256(before).hexdigest(),
    }
    assert selected["call_candidates"]["sites"] == [
        {
            "local_name": "price",
            "line": 2,
            "column": 0,
            "enclosing_definition": None,
        }
    ]
    assert reads == [before]
    assert read_bytes(caller) == after


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"], ids=["lf", "crlf", "cr"])
def test_call_source_identity_uses_raw_utf8_bytes_before_parser_normalization(tmp_path, newline):
    content = newline.join([b"# caf\xc3\xa9", b"from billing.rules import price", b"price(1)", b""])
    (tmp_path / "caller.py").write_bytes(content)
    git_repository(tmp_path, "caller.py")

    selected = invoke(query_for(tmp_path)).data["data"]["files"][0]

    assert selected["source"] == {
        "path": "caller.py",
        "byte_count": len(content),
        "content_sha256": sha256(content).hexdigest(),
    }
    assert selected["call_candidates"]["sites"][0]["line"] == 3


def test_call_source_identity_is_repeatable_and_detects_byte_edits_without_syntax_changes(tmp_path):
    content = b"from billing.rules import price\nprice(1)\n"
    caller = tmp_path / "caller.py"
    caller.write_bytes(content)
    git_repository(tmp_path, "caller.py")

    first = invoke(query_for(tmp_path)).data
    repeated = invoke(query_for(tmp_path)).data
    edited = content + b"# changed bytes only\n"
    caller.write_bytes(edited)
    changed = invoke(query_for(tmp_path)).data

    assert repeated == first
    old_row, new_row = first["data"]["files"][0], changed["data"]["files"][0]
    for key in ("matching_imports", "call_candidates", "binding_sites", "scope_gaps"):
        assert old_row[key] == new_row[key]
    assert new_row["source"] == {
        "path": "caller.py",
        "byte_count": len(edited),
        "content_sha256": sha256(edited).hexdigest(),
    }
    assert old_row["source"]["content_sha256"] != new_row["source"]["content_sha256"]


def test_empty_parsed_file_has_identity_even_without_imports_or_candidates(tmp_path):
    (tmp_path / "caller.py").write_bytes(b"")
    git_repository(tmp_path, "caller.py")

    selected = invoke(query_for(tmp_path)).data["data"]["files"][0]

    assert selected["status"] == "parsed"
    assert selected["source"] == {
        "path": "caller.py",
        "byte_count": 0,
        "content_sha256": sha256(b"").hexdigest(),
    }
    assert selected["call_candidates"] == {"site_count": 0, "truncated": False, "sites": []}


def test_unreadable_tracked_file_does_not_get_an_invented_source_identity(tmp_path):
    write_python(tmp_path, "caller.py", "pass\n")
    git_repository(tmp_path, "caller.py")
    (tmp_path / "caller.py").unlink()

    data = invoke(query_for(tmp_path)).data["data"]

    assert data["files"] == [{"path": "caller.py", "status": "not_parsed"}]
    assert data["coverage"] == {"requested_files": 1, "parsed_files": 0}
    assert data["warnings"][0]["code"] == "unreadable_file"


@pytest.mark.parametrize("local_name,alias", [("quote", " as quote"), ("price", "")])
def test_imported_alias_call_has_its_import_and_enclosing_definition(tmp_path, local_name, alias):
    write_python(
        tmp_path,
        "caller.py",
        f"from billing.rules import price{alias}\n"
        "def preview(amount):\n"
        f"    return {local_name}(amount)\n",
    )
    git_repository(tmp_path, "caller.py")
    query = {
        "repository_root": str(tmp_path),
        "module": "billing.rules",
        "name": "price",
        "paths": ["caller.py"],
    }

    result = invoke(query)

    assert not result.is_error, result.content
    response = result.data
    assert response["status"] == "ok"
    assert response["operation"] == "python.imported_call_sites"
    assert response["query"] == query
    data = response["data"]
    assert data["report_version"] == "1"
    assert data["coverage"] == {"requested_files": 1, "parsed_files": 1}
    selected = data["files"][0]
    assert selected["path"] == "caller.py"
    assert selected["status"] == "parsed"
    assert selected["matching_imports"] == {
        "site_count": 1,
        "truncated": False,
        "sites": [{"local_name": local_name, "line": 1, "column": 26}],
    }
    assert selected["call_candidates"] == {
        "site_count": 1,
        "truncated": False,
        "sites": [
            {
                "local_name": local_name,
                "line": 3,
                "column": 11,
                "enclosing_definition": {
                    "kind": "function",
                    "qualified_name": "preview",
                    "line": 2,
                    "column": 0,
                },
            },
        ],
    }
    assert selected["binding_sites"] == {"site_count": 0, "truncated": False, "sites": []}
    assert data["warnings"] == []


@pytest.mark.parametrize(
    "body,kind,scope",
    [
        ("def preview(quote): return quote(1)\n", "parameter", "preview"),
        ("quote = replacement\nquote(1)\n", "store", None),
        ("del quote\nquote(1)\n", "delete", None),
        ("from other import f as quote\nquote(1)\n", "import_from", None),
        ("import other as quote\nquote(1)\n", "import", None),
        ("def quote(): pass\nquote(1)\n", "function_definition", None),
        ("class quote: pass\nquote(1)\n", "class_definition", None),
        ("def preview():\n    global quote\n    return quote(1)\n", "global", "preview"),
        ("try: pass\nexcept Exception as quote: quote(1)\n", "exception_target", None),
        ("match value:\n    case quote: quote(1)\n", "pattern_target", None),
        ("match value:\n    case [*quote]: quote(1)\n", "pattern_target", None),
        ("match value:\n    case {**quote}: quote(1)\n", "pattern_target", None),
    ],
)
def test_candidate_spelling_keeps_binding_observations_instead_of_resolving_calls(
    tmp_path, body, kind, scope
):
    write_python(tmp_path, "caller.py", "from billing.rules import price as quote\n" + body)
    git_repository(tmp_path, "caller.py")

    response = invoke(
        {
            "repository_root": str(tmp_path),
            "module": "billing.rules",
            "name": "price",
            "paths": ["caller.py"],
        }
    ).data

    assert response["status"] == "ok"
    selected = response["data"]["files"][0]
    assert selected["call_candidates"]["site_count"] == 1
    bindings = selected["binding_sites"]["sites"]
    assert len(bindings) == 1
    assert bindings[0]["kind"] == kind
    assert bindings[0]["local_name"] == "quote"
    enclosing = bindings[0]["enclosing_definition"]
    assert (enclosing["qualified_name"] if enclosing else None) == scope


@pytest.mark.parametrize(
    "body,kind,reason,enclosing",
    [
        (
            "def preview(rows): return lambda: quote(1)\n",
            "Lambda",
            "body_scope_not_analyzed",
            "preview",
        ),
        (
            "def preview(rows): return [quote(x) for x in rows]\n",
            "ListComp",
            "body_scope_not_analyzed",
            "preview",
        ),
        (
            "def preview(rows): return {quote(x) for x in rows}\n",
            "SetComp",
            "body_scope_not_analyzed",
            "preview",
        ),
        (
            "def preview(rows): return {x: quote(x) for x in rows}\n",
            "DictComp",
            "body_scope_not_analyzed",
            "preview",
        ),
        (
            "def preview(rows): return (quote(x) for x in rows)\n",
            "GeneratorExp",
            "body_scope_not_analyzed",
            "preview",
        ),
        ("def preview(value=quote(1)): pass\n", "Call", "signature_not_analyzed", "preview"),
        ("class Preview(quote()): pass\n", "Call", "class_header_not_analyzed", "Preview"),
    ],
)
def test_unsupported_contexts_are_gaps_instead_of_direct_call_candidates(
    tmp_path, body, kind, reason, enclosing
):
    write_python(tmp_path, "caller.py", "from billing.rules import price as quote\n" + body)
    git_repository(tmp_path, "caller.py")

    response = invoke(
        {
            "repository_root": str(tmp_path),
            "module": "billing.rules",
            "name": "price",
            "paths": ["caller.py"],
        }
    ).data

    selected = response["data"]["files"][0]
    assert selected["call_candidates"]["site_count"] == 0
    assert selected["scope_gaps"]["site_count"] == 1
    gap = selected["scope_gaps"]["sites"][0]
    assert gap["kind"] == kind
    assert gap["reason"] == reason
    assert gap["enclosing_definition"]["qualified_name"] == enclosing


@pytest.mark.parametrize("count,shown,truncated", [(0, 0, False), (16, 16, False), (17, 16, True)])
def test_each_stream_has_its_own_total_and_source_ordered_limit(tmp_path, count, shown, truncated):
    source = "".join(f"from billing.rules import price as quote_{i}\n" for i in range(count))
    source += "".join(
        f"quote_{i}(1)\nquote_{i} = replacement\ncallback = lambda: quote_{i}(1)\n"
        for i in range(count)
    )
    write_python(tmp_path, "caller.py", source)
    git_repository(tmp_path, "caller.py")

    selected = invoke(query_for(tmp_path)).data["data"]["files"][0]

    for name in ("matching_imports", "call_candidates", "binding_sites", "scope_gaps"):
        stream = selected[name]
        assert stream["site_count"] == count
        assert stream["truncated"] is truncated
        assert len(stream["sites"]) == shown
        locations = [(site["line"], site["column"]) for site in stream["sites"]]
        assert locations == sorted(locations)


def test_import_display_limit_does_not_limit_alias_selection(tmp_path):
    source = "".join(f"from billing.rules import price as quote_{i}\n" for i in range(17))
    write_python(tmp_path, "caller.py", source + "quote_16()\n")
    git_repository(tmp_path, "caller.py")

    selected = invoke(query_for(tmp_path)).data["data"]["files"][0]

    assert selected["matching_imports"]["truncated"] is True
    assert selected["call_candidates"]["site_count"] == 1
    assert selected["call_candidates"]["sites"][0]["local_name"] == "quote_16"


def test_lexical_definitions_and_nonlocal_declarations_keep_their_source_provenance(tmp_path):
    write_python(
        tmp_path,
        "caller.py",
        "from billing.rules import price as quote\n"
        "class Preview:\n"
        "    def outer(self):\n"
        "        quote = replacement\n"
        "        async def inner():\n"
        "            nonlocal quote\n"
        "            return quote(1)\n",
    )
    git_repository(tmp_path, "caller.py")

    selected = invoke(query_for(tmp_path)).data["data"]["files"][0]

    assert selected["call_candidates"]["sites"][0]["enclosing_definition"] == {
        "kind": "function",
        "qualified_name": "Preview.outer.inner",
        "line": 5,
        "column": 8,
    }
    assert [
        (site["kind"], site["enclosing_definition"]["qualified_name"])
        for site in selected["binding_sites"]["sites"]
    ] == [
        ("store", "Preview.outer"),
        ("nonlocal", "Preview.outer.inner"),
    ]


@pytest.mark.parametrize(
    "source",
    [
        "from other.rules import price as quote\nquote(1)\n",
        "from .rules import price as quote\nquote(1)\n",
        "import billing.rules as quote\nquote.price(1)\n",
        "from billing.rules import price as quote\nobject.quote(1)\n",
        "if ready:\n    from billing.rules import price as quote\nquote(1)\n",
    ],
)
def test_unsupported_import_or_call_shapes_do_not_become_selected_candidates(tmp_path, source):
    write_python(tmp_path, "caller.py", source)
    git_repository(tmp_path, "caller.py")

    response = invoke(query_for(tmp_path)).data

    assert response["data"]["files"][0]["call_candidates"]["site_count"] == 0
    assert "absence_is_not_proof_of_no_callers" in response["data"]["limitations"]


def test_unavailable_sources_keep_rows_and_do_not_invent_zero_counts(tmp_path):
    write_python(tmp_path, "caller.py", "from billing.rules import price\nprice(1)\n")
    write_python(tmp_path, "broken.py", "def nope(:\n")
    write_python(tmp_path, "untracked.py", "price(1)\n")
    git_repository(tmp_path, "caller.py", "broken.py")
    paths = ["untracked.py", "broken.py", "caller.py", "missing.py"]

    data = invoke(query_for(tmp_path, paths=paths)).data["data"]

    assert data["coverage"] == {"requested_files": 4, "parsed_files": 1}
    assert [row["path"] for row in data["files"]] == paths
    for row in data["files"]:
        if row["path"] != "caller.py":
            assert row == {"path": row["path"], "status": "not_parsed"}
    assert [(item["path"], item["code"]) for item in data["warnings"]] == [
        ("broken.py", "invalid_python")
    ]


def test_maximum_file_scope_is_preserved_in_request_order(tmp_path):
    paths = [f"caller_{index}.py" for index in reversed(range(16))]
    for path in paths:
        write_python(tmp_path, path, "pass\n")
    git_repository(tmp_path, *paths)

    data = invoke(query_for(tmp_path, paths=paths)).data["data"]

    assert data["coverage"] == {"requested_files": 16, "parsed_files": 16}
    assert [row["path"] for row in data["files"]] == paths
    assert [row["source"] for row in data["files"]] == [
        {"path": path, "byte_count": 5, "content_sha256": sha256(b"pass\n").hexdigest()}
        for path in paths
    ]


@pytest.mark.parametrize(
    "changes,message",
    [
        ({"module": ".billing"}, "module must be a dot-separated Python identifier."),
        ({"name": "bad name"}, "name must be a Python identifier."),
        (
            {"paths": ["caller.py", "caller.py"]},
            "paths must contain 1 to 16 distinct Python files.",
        ),
        *[
            ({"paths": [path]}, "paths must contain normalized repository-relative Python files.")
            for path in ("./a.py", "../a.py", "/a.py", "a.txt", "a\\b.py")
        ],
    ],
)
def test_invalid_selectors_reject_before_repository_execution(monkeypatch, changes, message):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid selectors reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)
    query = query_for("/unused", **changes)

    response = invoke(query).data

    assert response["status"] == "rejected"
    assert response["query"] == query
    assert response["error"] == {"code": "invalid_query", "message": message}


@pytest.mark.parametrize(
    "changes",
    [
        {"paths": []},
        {"paths": ["a.py"] * 17},
        {"module": None},
        {"name": 42},
        {"paths": [None]},
        {"extra": True},
    ],
)
def test_native_transport_errors_do_not_execute_repository_queries(monkeypatch, changes):
    def unexpected(*args, **kwargs):
        pytest.fail("Invalid transport input reached repository execution.")

    monkeypatch.setattr("otter_kr.repository_command._invoke", unexpected)

    result = invoke(query_for("/unused", **changes))

    assert result.is_error
    assert result.data is None


def test_tool_discovery_and_compatibility_boundary():
    async def discover():
        async with Client(create_server()) as client:
            return next(
                t for t in await client.list_tools() if t.name == "python_imported_call_sites"
            )

    tool = asyncio.run(discover())
    assert tool.inputSchema["required"] == ["repository_root", "module", "name", "paths"]
    assert tool.inputSchema["properties"]["paths"] == {
        "type": "array",
        "items": {"type": "string"},
        "minItems": 1,
        "maxItems": 16,
    }
    assert tool.annotations.readOnlyHint is True
    response = invoke(
        {"repository_root": "/unused", "operation": "python.imported_call_sites"}, "research"
    ).data
    assert response["error"]["code"] == "not_implemented"


def test_valid_query_preserves_repository_failure(tmp_path):
    query = query_for(tmp_path / "absent")

    response = invoke(query).data

    assert response["status"] == "rejected"
    assert response["query"] == query
    assert response["error"]["code"] == "not_a_repository"


def test_unselected_sources_are_not_read(tmp_path, monkeypatch):
    write_python(tmp_path, "caller.py", "pass\n")
    write_python(tmp_path, "other.py", "def nope(:\n")
    git_repository(tmp_path, "caller.py", "other.py")
    original = Path.read_bytes

    def bounded_read(path):
        assert path != tmp_path / "other.py", "Read an unselected source."
        return original(path)

    monkeypatch.setattr(Path, "read_bytes", bounded_read)

    data = invoke(query_for(tmp_path)).data["data"]

    assert data["coverage"] == {"requested_files": 1, "parsed_files": 1}
    assert data["warnings"] == []


@pytest.mark.parametrize("kind", ["undecodable", "symlink"])
def test_non_regular_or_undecodable_sources_remain_unavailable(tmp_path, kind):
    if kind == "undecodable":
        (tmp_path / "caller.py").write_bytes(b"\xff")
    else:
        write_python(tmp_path, "target.py", "pass\n")
        (tmp_path / "caller.py").symlink_to(tmp_path / "target.py")
    git_repository(tmp_path, "caller.py")

    data = invoke(query_for(tmp_path)).data["data"]

    assert data["coverage"] == {"requested_files": 1, "parsed_files": 0}
    assert data["files"] == [{"path": "caller.py", "status": "not_parsed"}]
    assert data["warnings"][0]["code"] == "unreadable_file"
