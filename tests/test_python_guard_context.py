from pathlib import Path

import pytest

from otter_kr.python_object_lifecycle import find_object_lifecycle
from otter_kr.python_variable_cluster import find_variable_occurrences
from tests.support import git_repository, write_python


@pytest.fixture(params=["lifecycle", "occurrences"])
def evidence(request, tmp_path: Path):
    def collect(source: str, *, reads: bool = False):
        target = "state.total" if request.param == "lifecycle" else "value"
        predicate = "state.ready" if request.param == "lifecycle" else "value"
        write_python(tmp_path, "sample.py", source.format(target=target, predicate=predicate))
        git_repository(tmp_path, "sample.py")
        if request.param == "lifecycle":
            report = find_object_lifecycle(tmp_path, "state")
            kind = "field_read" if reads else "field_write"
            return [item for item in report.operations if item.kind == kind]
        report = find_variable_occurrences(tmp_path, "value")
        role = "read" if reads else "write"
        return [item for item in report.occurrences if item.role == role]

    return collect


def contexts(items):
    return [
        [(guard.expression, guard.branch, guard.depth) for guard in item.guards] for item in items
    ]


def test_loop_else_and_following_statements_restore_enclosing_guards(evidence):
    items = evidence(
        "def run():\n"
        "    if ready:\n"
        "        while pending:\n"
        "            {target} = 1\n"
        "        else:\n"
        "            {target} = 2\n"
        "        {target} = 3\n"
        "    {target} = 4\n"
    )

    assert contexts(items) == [
        [("ready", "body", 1), ("pending", "body", 2)],
        [("ready", "body", 1)],
        [("ready", "body", 1)],
        [],
    ]
    assert [item.scope for item in items] == ["run"] * 4


def test_nested_async_functions_keep_qualified_scope_and_restore_module_scope(evidence):
    items = evidence(
        "class Owner:\n"
        "    async def outer(state):\n"
        "        async def inner(state):\n"
        "            {target} = 1\n"
        "{target} = 2\n"
    )

    assert [item.scope for item in items] == ["Owner.outer.inner", ""]
    assert contexts(items) == [[], []]


def test_predicates_are_visited_once_in_the_enclosing_context(evidence):
    items = evidence(
        "if outer:\n    if {predicate}:\n        {target} = 1\n",
        reads=True,
    )

    assert contexts(items) == [[("outer", "body", 1)]]
