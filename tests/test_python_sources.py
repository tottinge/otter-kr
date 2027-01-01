"""Behavioral protection for lexical function discovery, independent of stack representation."""

import ast
from pathlib import Path

import pytest

from otter_kr.python_sources import (
    FunctionCollector,
    collect_tracked_python_sources,
    collect_tracked_python_trees,
)
from tests.support import git_repository


def test_source_capture_retains_raw_bytes_while_tree_projection_keeps_parse_warning_policy(
    tmp_path,
):
    content = b"def nope(:\n"
    (tmp_path / "broken.py").write_bytes(content)
    git_repository(tmp_path, "broken.py")
    capture_warnings = []

    captures = list(collect_tracked_python_sources(tmp_path, None, capture_warnings))

    assert [(source.path, source.content) for source in captures] == [("broken.py", content)]
    assert capture_warnings == []
    parse_warnings = []
    assert list(collect_tracked_python_trees(tmp_path, None, parse_warnings)) == []
    assert parse_warnings == [
        {
            "code": "invalid_python",
            "path": "broken.py",
            "message": "Syntax error at line 1, column 10: invalid syntax",
        }
    ]


@pytest.mark.parametrize("collect", [collect_tracked_python_sources, collect_tracked_python_trees])
@pytest.mark.parametrize("bounded", [False, True])
def test_capture_and_tree_views_preserve_bounded_and_unbounded_read_failure_policy(
    tmp_path, monkeypatch, collect, bounded
):
    target = tmp_path / "source.py"
    target.write_bytes(b"pass\n")
    git_repository(tmp_path, "source.py")
    read_bytes = Path.read_bytes

    def unreadable(path):
        if path == target:
            raise OSError("test-owned read failure")
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", unreadable)
    warnings = []
    target_paths = {"source.py"} if bounded else None

    if bounded:
        assert list(collect(tmp_path, None, warnings, target_paths=target_paths)) == []
        assert warnings == [
            {
                "code": "unreadable_file",
                "path": "source.py",
                "message": "Could not read tracked file.",
            }
        ]
    else:
        with pytest.raises(OSError, match="test-owned read failure"):
            list(collect(tmp_path, None, warnings, target_paths=target_paths))
        assert warnings == []


def test_empty_module_has_no_definitions():
    collector = FunctionCollector("empty.py")

    collector.visit(ast.parse(""))

    assert collector.definitions == []
    assert collector.qualified_name("next") == "next"


@pytest.mark.parametrize("prefix", ["", "async "])
def test_nested_function_and_class_contexts_restore_the_enclosing_definition(prefix):
    tree = ast.parse(
        f"{prefix}def outer():\n"
        "    class Local:\n"
        f"        {prefix}def method(self):\n"
        f"            {prefix}def inner(): pass\n"
        f"    {prefix}def sibling(): pass\n"
        f"{prefix}def module_sibling(): pass\n"
    )
    collector = FunctionCollector("nested.py")

    collector.visit(tree)

    assert [(item.qualified_name, item.kind) for item in collector.definitions] == [
        ("outer", "function"),
        ("outer.Local.method", "method"),
        ("outer.Local.method.inner", "function"),
        ("outer.sibling", "function"),
        ("module_sibling", "function"),
    ]
    assert collector.qualified_name("next") == "next"


def test_nested_and_conditional_class_members_keep_their_lexical_kind_and_source_order():
    collector = FunctionCollector("classes.py")

    collector.visit(
        ast.parse(
            "class Outer:\n"
            "    class Inner:\n"
            "        def one(self): pass\n"
            "    async def two(self): pass\n"
            "    if enabled:\n"
            "        def three(self): pass\n"
            "def tail(): pass\n"
        )
    )

    assert [(item.qualified_name, item.kind) for item in collector.definitions] == [
        ("Outer.Inner.one", "method"),
        ("Outer.two", "method"),
        ("Outer.three", "method"),
        ("tail", "function"),
    ]


def test_duplicate_declarations_are_retained_without_leaking_context_between_visits():
    collector = FunctionCollector("duplicate.py")

    collector.visit(ast.parse("class Same:\n    def same(self): pass\n"))
    collector.visit(ast.parse("def same(): pass\ndef same(): pass\n"))

    assert [(item.qualified_name, item.kind) for item in collector.definitions] == [
        ("Same.same", "method"),
        ("same", "function"),
        ("same", "function"),
    ]


def test_discovery_preserves_original_source_nodes_path_and_spans():
    tree = ast.parse(
        "@decorator\n"
        "async def function():\n"
        "    pass\n"
        "class Holder:\n"
        "    def method(self):\n"
        "        pass\n"
    )
    collector = FunctionCollector("pkg/source.py")

    collector.visit(tree)

    assert [
        (item.qualified_name, item.kind, item.path, item.line, item.column, item.end_line)
        for item in collector.definitions
    ] == [
        ("function", "function", "pkg/source.py", 2, 0, 3),
        ("Holder.method", "method", "pkg/source.py", 5, 4, 6),
    ]
    assert collector.definitions[0].node is tree.body[0]
    assert collector.definitions[1].node is tree.body[1].body[0]
