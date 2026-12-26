from functools import partial

import pytest

from otter_kr.git_files import GitRepository
from otter_kr.python_behavioral_neighborhood import find_behavioral_neighborhood
from otter_kr.python_carrier_guards import find_carrier_guards
from otter_kr.python_duplicates import find_duplicate_helpers
from otter_kr.python_external_field_rules import find_external_field_rules
from otter_kr.python_groups import find_repeated_groups
from otter_kr.python_inventory import inventory_python
from otter_kr.python_names import find_names
from otter_kr.python_neighborhood import find_python_neighborhood
from otter_kr.python_object_lifecycle import find_object_lifecycle
from otter_kr.python_review_context import collect_python_review_context
from otter_kr.python_structural_neighborhood import find_structural_neighborhood
from otter_kr.python_variable_cluster import find_variable_occurrences
from tests.support import git_repository, write_bytes, write_python

_DECODE_MESSAGE = "'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"
_NATIVE_FAILURES = [
    {"path": "bad_encoding.py", "message": _DECODE_MESSAGE},
    {"path": "broken.py", "message": "invalid syntax (broken.py, line 1)"},
]
_NAMED_FAILURES = [
    {**_NATIVE_FAILURES[0], "line": None},
    {**_NATIVE_FAILURES[1], "line": 1},
]
_WARNINGS = [
    {
        "code": "unreadable_file",
        "path": "bad_encoding.py",
        "message": "File could not be decoded as UTF-8.",
    },
    {
        "code": "invalid_python",
        "path": "broken.py",
        "message": "Syntax error at line 1, column 10: invalid syntax",
    },
]


def behavioral_report(repository):
    return find_behavioral_neighborhood(GitRepository(repository), "order")


@pytest.mark.parametrize(
    "analyze,field,expected",
    [
        pytest.param(find_repeated_groups, "warnings", _WARNINGS, id="groups"),
        pytest.param(find_duplicate_helpers, "warnings", _WARNINGS, id="duplicates"),
        pytest.param(
            partial(find_external_field_rules, carrier="Order"),
            "warnings",
            _WARNINGS,
            id="external-fields",
        ),
        pytest.param(
            partial(find_carrier_guards, carrier="order"), "warnings", _WARNINGS, id="guards"
        ),
        pytest.param(
            partial(find_names, query="order"), "parse_failures", _NAMED_FAILURES, id="names"
        ),
        pytest.param(
            partial(find_python_neighborhood, seed="order"),
            "parse_failures",
            _NATIVE_FAILURES,
            id="lexical-neighborhood",
        ),
        pytest.param(
            partial(find_structural_neighborhood, seed="order"),
            "parse_failures",
            _NATIVE_FAILURES,
            id="structural-neighborhood",
        ),
        pytest.param(
            behavioral_report, "parse_failures", _NATIVE_FAILURES, id="behavioral-neighborhood"
        ),
        pytest.param(
            partial(find_object_lifecycle, carrier="order"),
            "parse_failures",
            _NATIVE_FAILURES,
            id="lifecycle",
        ),
        pytest.param(
            partial(find_variable_occurrences, name="order"),
            "warnings",
            _NATIVE_FAILURES,
            id="variable-occurrences",
        ),
    ],
)
def test_preserves_each_consumers_source_failure_contract(tmp_path, analyze, field, expected):
    write_python(
        tmp_path,
        "valid.py",
        "class Order:\n    status: str\n\norder = Order()\norder.status = 'open'\n",
    )
    write_bytes(tmp_path, "bad_encoding.py", b"\xff")
    write_python(tmp_path, "broken.py", "def nope(:\n")
    git_repository(tmp_path, "valid.py", "bad_encoding.py", "broken.py")

    report = analyze(tmp_path).to_dict()

    assert report[field] == expected
    if "files_scanned" in report:
        assert report["files_scanned"] == 3


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"], ids=["lf", "crlf", "cr"])
@pytest.mark.parametrize(
    "analyze,field,value_key",
    [
        pytest.param(
            partial(find_object_lifecycle, carrier="order"),
            "constructions",
            "expression",
            id="lifecycle",
        ),
        pytest.param(
            partial(find_variable_occurrences, name="order"),
            "construction_sites",
            "value",
            id="variables",
        ),
    ],
)
def test_preserves_normalized_multiline_source_evidence(
    tmp_path, newline, analyze, field, value_key
):
    write_bytes(tmp_path, "app.py", newline.join([b"order = Order(", b"    total=42", b")", b""]))
    git_repository(tmp_path, "app.py")

    report = analyze(tmp_path).to_dict()

    assert len(report[field]) == 1
    assert report[field][0][value_key] == "Order(\n    total=42\n)"
    assert (report[field][0]["line"], report[field][0]["column"]) == (1, 0)


@pytest.mark.parametrize(
    "newline,line_count", [(b"\n", 2), (b"\r\n", 2), (b"\r", 1)], ids=["lf", "crlf", "cr"]
)
def test_inventory_keeps_byte_based_line_counts(tmp_path, newline, line_count):
    content = newline.join([b"first = 1", b"second = 2", b""])
    write_bytes(tmp_path, "app.py", content)
    git_repository(tmp_path, "app.py")

    report = inventory_python(tmp_path)

    assert report.files[0].bytes == len(content)
    assert report.files[0].lines == line_count
    assert report.files[0].parse_status == "ok"


def test_inventory_retains_failed_files_and_native_read_errors(tmp_path):
    write_python(tmp_path, "good.py", "value = 42\n")
    write_bytes(tmp_path, "bad_encoding.py", b"\xff")
    write_python(tmp_path, "broken.py", "def nope(:\n")

    class Files:
        def python_files(self, repository):
            return [
                repository / name
                for name in ("good.py", "bad_encoding.py", "broken.py", "missing.py")
            ]

    report = inventory_python(tmp_path, Files())

    assert [(item.path, item.parse_status, item.bytes, item.lines) for item in report.files] == [
        ("good.py", "ok", 11, 1),
        ("bad_encoding.py", "unreadable", 1, 1),
        ("broken.py", "syntax_error", 11, 1),
        ("missing.py", "unreadable", 0, 0),
    ]
    assert report.files[2].syntax_error == {"line": 1, "column": 10, "message": "invalid syntax"}
    assert list(report.warnings[:2]) == _WARNINGS
    assert report.warnings[2]["code"] == "unreadable_file"
    assert report.warnings[2]["path"] == "missing.py"
    assert str(tmp_path / "missing.py") in report.warnings[2]["message"]


@pytest.mark.parametrize(
    "analyze",
    [
        pytest.param(find_repeated_groups, id="groups"),
        pytest.param(partial(find_names, query="order"), id="names"),
        pytest.param(behavioral_report, id="behavioral-neighborhood"),
        pytest.param(partial(find_object_lifecycle, carrier="order"), id="lifecycle"),
    ],
)
def test_source_read_errors_still_propagate(tmp_path, analyze):
    write_python(tmp_path, "missing.py", "order = 42\n")
    git_repository(tmp_path, "missing.py")
    (tmp_path / "missing.py").unlink()

    with pytest.raises(FileNotFoundError) as failure:
        analyze(tmp_path)

    assert failure.value.filename == str(tmp_path / "missing.py")


def test_guard_path_filter_skips_unselected_files_and_preserves_symlink_reads(tmp_path):
    write_python(tmp_path, "real.py", "if order.status == 'open':\n    order.total = 42\n")
    (tmp_path / "alias.py").symlink_to(tmp_path / "real.py")

    class Files:
        def python_files(self, repository):
            return [repository / "missing.py", repository / "alias.py"]

    report = find_carrier_guards(tmp_path, "order", Files(), paths=("alias.py",))

    assert report.warnings == ()
    assert len(report.occurrences) == 1
    assert report.occurrences[0].path == "alias.py"


def test_review_context_skips_failed_names_but_keeps_dependency_warnings(tmp_path):
    write_python(tmp_path, "valid.py", "class Order:\n    pass\n")
    write_bytes(tmp_path, "bad_encoding.py", b"\xff")
    write_python(tmp_path, "broken.py", "def nope(:\n")
    git_repository(tmp_path, "valid.py", "bad_encoding.py", "broken.py")

    report = collect_python_review_context(tmp_path, limit=10)

    assert report.names == (
        {"path": "valid.py", "line": 1, "column": 0, "name": "Order", "kind": "class"},
    )
    assert report.dependencies["warnings"] == _WARNINGS
