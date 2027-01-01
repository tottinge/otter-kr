import asyncio
from hashlib import sha256
from pathlib import Path

import pytest
from fastmcp import Client

from otter_kr.python_imported_call_sites import (
    CallCandidate,
    ImportedCallQuery,
    UnparsedFileCallEvidence,
    find_imported_call_sites,
)
from otter_kr.python_source import SourceIdentity
from otter_kr.server import create_server
from tests.support import git_repository, write_python


def invoke(arguments, tool="python_imported_call_sites"):
    async def call():
        async with Client(create_server()) as client:
            return await client.call_tool(tool, arguments, raise_on_error=False)

    return asyncio.run(call())


def analyze(root, *, paths=("caller.py",)):
    return find_imported_call_sites(root, ImportedCallQuery("billing.rules", "price", tuple(paths)))


def query_for(root, **changes):
    return {
        "repository_root": str(root),
        "module": "billing.rules",
        "name": "price",
        "paths": ["caller.py"],
        **changes,
    }


def test_incoming_call_wire_contract_preserves_parsed_and_unavailable_rows(tmp_path):
    content = b"from billing.rules import price\nprice(1)\n"
    (tmp_path / "caller.py").write_bytes(content)
    git_repository(tmp_path, "caller.py")
    query = query_for(tmp_path, paths=["missing.py", "caller.py"])

    response = invoke(query).data

    assert response == {
        "schema_version": "1",
        "status": "ok",
        "operation": "python.imported_call_sites",
        "query": query,
        "data": {
            "report_version": "1",
            "language": "python",
            "limitations": [
                "absolute_module_body_from_imports_only",
                "direct_name_calls_only",
                "signatures_lambdas_comprehensions_not_analyzed",
                "syntactic_enclosures_not_resolved_namespaces",
                "no_name_lookup_or_runtime_target_resolution",
                "absence_is_not_proof_of_no_callers",
            ],
            "coverage": {"requested_files": 2, "parsed_files": 1},
            "files": [
                {"path": "missing.py", "status": "not_parsed"},
                {
                    "path": "caller.py",
                    "status": "parsed",
                    "source": {
                        "path": "caller.py",
                        "byte_count": len(content),
                        "content_sha256": sha256(content).hexdigest(),
                    },
                    "matching_imports": {
                        "site_count": 1,
                        "truncated": False,
                        "sites": [{"local_name": "price", "line": 1, "column": 26}],
                    },
                    "call_candidates": {
                        "site_count": 1,
                        "truncated": False,
                        "sites": [
                            {
                                "local_name": "price",
                                "line": 2,
                                "column": 0,
                                "enclosing_definition": None,
                            }
                        ],
                    },
                    "binding_sites": {"site_count": 0, "truncated": False, "sites": []},
                    "scope_gaps": {"site_count": 0, "truncated": False, "sites": []},
                },
            ],
            "warnings": [],
        },
    }


@pytest.mark.parametrize(
    "statement,kind,column,origin",
    [
        ("import other as quote", "import", 7, {"module": "other"}),
        (
            "from other import f as quote",
            "import_from",
            18,
            {"module": "other", "relative_level": 0, "imported_name": "f"},
        ),
        (
            "from . import f as quote",
            "import_from",
            14,
            {"module": None, "relative_level": 1, "imported_name": "f"},
        ),
    ],
)
def test_binding_wire_contract_retains_import_origin_without_optional_placeholder_fields(
    tmp_path, statement, kind, column, origin
):
    write_python(
        tmp_path, "caller.py", "from billing.rules import price as quote\n" + statement + "\n"
    )
    git_repository(tmp_path, "caller.py")

    bindings = analyze(tmp_path).files["caller.py"].binding_sites.to_dict()

    assert bindings == {
        "site_count": 1,
        "truncated": False,
        "sites": [
            {
                "kind": kind,
                "local_name": "quote",
                "line": 2,
                "column": column,
                "enclosing_definition": None,
                **origin,
            }
        ],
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

    report = analyze(tmp_path)

    file_evidence = report.files["caller.py"]
    assert file_evidence.source_identity == SourceIdentity(
        "caller.py", len(before), sha256(before).hexdigest()
    )
    assert file_evidence.call_candidates.sites == (CallCandidate("price", 2, 0, None),)
    assert reads == [before]
    assert read_bytes(caller) == after


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"], ids=["lf", "crlf", "cr"])
def test_call_source_identity_uses_raw_utf8_bytes_before_parser_normalization(tmp_path, newline):
    content = newline.join([b"# caf\xc3\xa9", b"from billing.rules import price", b"price(1)", b""])
    (tmp_path / "caller.py").write_bytes(content)
    git_repository(tmp_path, "caller.py")

    file_evidence = analyze(tmp_path).files["caller.py"]

    assert file_evidence.source_identity == SourceIdentity(
        "caller.py", len(content), sha256(content).hexdigest()
    )
    assert file_evidence.call_candidates.sites[0].line == 3


def test_call_source_identity_is_repeatable_and_detects_byte_edits_without_syntax_changes(tmp_path):
    content = b"from billing.rules import price\nprice(1)\n"
    caller = tmp_path / "caller.py"
    caller.write_bytes(content)
    git_repository(tmp_path, "caller.py")

    first = analyze(tmp_path)
    repeated = analyze(tmp_path)
    edited = content + b"# changed bytes only\n"
    caller.write_bytes(edited)
    changed = analyze(tmp_path)

    assert repeated == first
    original_evidence, edited_evidence = first.files["caller.py"], changed.files["caller.py"]
    assert original_evidence.matching_imports == edited_evidence.matching_imports
    assert original_evidence.call_candidates == edited_evidence.call_candidates
    assert original_evidence.binding_sites == edited_evidence.binding_sites
    assert original_evidence.scope_gaps == edited_evidence.scope_gaps
    assert edited_evidence.source_identity == SourceIdentity(
        "caller.py", len(edited), sha256(edited).hexdigest()
    )
    assert (
        original_evidence.source_identity.content_sha256
        != edited_evidence.source_identity.content_sha256
    )


def test_empty_parsed_file_has_identity_even_without_imports_or_candidates(tmp_path):
    (tmp_path / "caller.py").write_bytes(b"")
    git_repository(tmp_path, "caller.py")

    file_evidence = analyze(tmp_path).files["caller.py"]

    assert file_evidence.source_identity == SourceIdentity("caller.py", 0, sha256(b"").hexdigest())
    assert file_evidence.call_candidates.to_dict() == {
        "site_count": 0,
        "truncated": False,
        "sites": [],
    }


def test_unreadable_tracked_file_does_not_get_an_invented_source_identity(tmp_path):
    write_python(tmp_path, "caller.py", "pass\n")
    git_repository(tmp_path, "caller.py")
    (tmp_path / "caller.py").unlink()

    report = analyze(tmp_path)

    assert report.files == {"caller.py": UnparsedFileCallEvidence("caller.py")}
    assert report.requested_files == 1
    assert report.parsed_files == 0
    assert report.warnings[0]["code"] == "unreadable_file"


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
    report = analyze(tmp_path)

    assert report.requested_files == 1
    assert report.parsed_files == 1
    file_evidence = report.files["caller.py"]
    assert file_evidence.source_identity.path == "caller.py"
    assert file_evidence.matching_imports.to_dict() == {
        "site_count": 1,
        "truncated": False,
        "sites": [{"local_name": local_name, "line": 1, "column": 26}],
    }
    assert file_evidence.call_candidates.to_dict() == {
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
    assert file_evidence.binding_sites.to_dict() == {
        "site_count": 0,
        "truncated": False,
        "sites": [],
    }
    assert report.warnings == ()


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

    report = analyze(tmp_path)

    file_evidence = report.files["caller.py"]
    assert file_evidence.call_candidates.site_count == 1
    (binding,) = file_evidence.binding_sites.sites
    assert binding.kind == kind
    assert binding.local_name == "quote"
    enclosing = binding.enclosing_definition
    assert (enclosing.qualified_name if enclosing else None) == scope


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

    report = analyze(tmp_path)

    file_evidence = report.files["caller.py"]
    assert file_evidence.call_candidates.site_count == 0
    assert file_evidence.scope_gaps.site_count == 1
    (gap,) = file_evidence.scope_gaps.sites
    assert gap.kind == kind
    assert gap.reason == reason
    assert gap.enclosing_definition.qualified_name == enclosing


@pytest.mark.parametrize("count,shown,truncated", [(0, 0, False), (16, 16, False), (17, 16, True)])
def test_each_stream_has_its_own_total_and_source_ordered_limit(tmp_path, count, shown, truncated):
    source = "".join(f"from billing.rules import price as quote_{i}\n" for i in range(count))
    source += "".join(
        f"quote_{i}(1)\nquote_{i} = replacement\ncallback = lambda: quote_{i}(1)\n"
        for i in range(count)
    )
    write_python(tmp_path, "caller.py", source)
    git_repository(tmp_path, "caller.py")

    file_evidence = analyze(tmp_path).files["caller.py"]

    for stream in (
        file_evidence.matching_imports,
        file_evidence.call_candidates,
        file_evidence.binding_sites,
        file_evidence.scope_gaps,
    ):
        assert stream.site_count == count
        assert stream.truncated is truncated
        assert len(stream.sites) == shown
        locations = [(site.line, site.column) for site in stream.sites]
        assert locations == sorted(locations)


def test_import_display_limit_does_not_limit_alias_selection(tmp_path):
    source = "".join(f"from billing.rules import price as quote_{i}\n" for i in range(17))
    write_python(tmp_path, "caller.py", source + "quote_16()\n")
    git_repository(tmp_path, "caller.py")

    file_evidence = analyze(tmp_path).files["caller.py"]

    assert file_evidence.matching_imports.truncated is True
    assert file_evidence.call_candidates.site_count == 1
    assert file_evidence.call_candidates.sites[0].local_name == "quote_16"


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

    file_evidence = analyze(tmp_path).files["caller.py"]

    enclosing = file_evidence.call_candidates.sites[0].enclosing_definition
    assert (enclosing.kind, enclosing.qualified_name, enclosing.line, enclosing.column) == (
        "function",
        "Preview.outer.inner",
        5,
        8,
    )
    assert [
        (site.kind, site.enclosing_definition.qualified_name)
        for site in file_evidence.binding_sites.sites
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

    report = analyze(tmp_path)

    assert report.files["caller.py"].call_candidates.site_count == 0
    assert "absence_is_not_proof_of_no_callers" in report.limitations


def test_unavailable_sources_keep_rows_and_do_not_invent_zero_counts(tmp_path):
    write_python(tmp_path, "caller.py", "from billing.rules import price\nprice(1)\n")
    write_python(tmp_path, "broken.py", "def nope(:\n")
    write_python(tmp_path, "untracked.py", "price(1)\n")
    git_repository(tmp_path, "caller.py", "broken.py")
    paths = ["untracked.py", "broken.py", "caller.py", "missing.py"]

    report = analyze(tmp_path, paths=paths)

    assert report.requested_files == 4
    assert report.parsed_files == 1
    assert list(report.files) == paths
    for path, file_evidence in report.files.items():
        if path != "caller.py":
            assert file_evidence == UnparsedFileCallEvidence(path)
    assert [(item["path"], item["code"]) for item in report.warnings] == [
        ("broken.py", "invalid_python")
    ]


def test_maximum_file_scope_is_preserved_in_request_order(tmp_path):
    paths = [f"caller_{index}.py" for index in reversed(range(16))]
    for path in paths:
        write_python(tmp_path, path, "pass\n")
    git_repository(tmp_path, *paths)

    report = analyze(tmp_path, paths=paths)

    assert report.requested_files == 16
    assert report.parsed_files == 16
    assert list(report.files) == paths
    assert [file_evidence.source_identity for file_evidence in report.files.values()] == [
        SourceIdentity(path, 5, sha256(b"pass\n").hexdigest()) for path in paths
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

    report = analyze(tmp_path)

    assert report.requested_files == 1
    assert report.parsed_files == 1
    assert report.warnings == ()


@pytest.mark.parametrize("kind", ["undecodable", "symlink"])
def test_non_regular_or_undecodable_sources_remain_unavailable(tmp_path, kind):
    if kind == "undecodable":
        (tmp_path / "caller.py").write_bytes(b"\xff")
    else:
        write_python(tmp_path, "target.py", "pass\n")
        (tmp_path / "caller.py").symlink_to(tmp_path / "target.py")
    git_repository(tmp_path, "caller.py")

    report = analyze(tmp_path)

    assert report.requested_files == 1
    assert report.parsed_files == 0
    assert report.files == {"caller.py": UnparsedFileCallEvidence("caller.py")}
    assert report.warnings[0]["code"] == "unreadable_file"
