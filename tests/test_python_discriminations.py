from pathlib import Path

import pytest

from otter_kr.python_discriminations import find_type_discriminations
from tests.support import (
    assert_invalid_python_warning,
    assert_unreadable_file_warning,
    git_repository,
    write_bytes,
    write_python,
)


class ReversedFileSource:
    def python_files(self, repository: Path) -> list[Path]:
        return [repository / "pkg/b.py", repository / "pkg/a.py", repository / "broken.py"]


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"], ids=["lf", "crlf", "cr"])
def test_reports_enum_members_comparisons_and_lookups_for_selected_type(
    tmp_path: Path, newline: bytes
) -> None:
    write_bytes(
        tmp_path,
        "pkg/service.py",
        (
            b"from enum import Enum\n\n"
            b"class Status(Enum):\n"
            b'    OPEN = "open"\n'
            b'    CLOSED = "closed"\n\n'
            b'LABELS = {Status.OPEN: "Open", Status.CLOSED: "Closed"}\n\n'
            b"def describe(status):\n"
            b"    if status is Status.OPEN:\n"
            b"        return LABELS[Status.OPEN]\n"
            b"    if Status.CLOSED == status:\n"
            b"        return LABELS[Status.CLOSED]\n"
            b"    return LABELS[status]\n"
        ).replace(b"\n", newline),
    )
    git_repository(tmp_path, "pkg")

    report = find_type_discriminations(tmp_path, "Status")

    assert report.type_name == "Status"
    assert report.declarations[0].to_dict() == {
        "path": "pkg/service.py",
        "line": 3,
        "column": 0,
        "qualified_name": "Status",
        "kind": "enum",
        "members": ["OPEN", "CLOSED"],
    }
    assert [item.to_dict() for item in report.comparisons] == [
        {
            "path": "pkg/service.py",
            "line": 10,
            "column": 7,
            "operator": "is",
            "member": "OPEN",
            "expression": "status is Status.OPEN",
        },
        {
            "path": "pkg/service.py",
            "line": 12,
            "column": 7,
            "operator": "==",
            "member": "CLOSED",
            "expression": "Status.CLOSED == status",
        },
    ]
    assert [item.to_dict() for item in report.lookups] == [
        {
            "path": "pkg/service.py",
            "line": 7,
            "column": 10,
            "kind": "dict_key",
            "member": "OPEN",
            "expression": "Status.OPEN",
        },
        {
            "path": "pkg/service.py",
            "line": 7,
            "column": 31,
            "kind": "dict_key",
            "member": "CLOSED",
            "expression": "Status.CLOSED",
        },
        {
            "path": "pkg/service.py",
            "line": 11,
            "column": 15,
            "kind": "subscript",
            "member": "OPEN",
            "expression": "LABELS[Status.OPEN]",
        },
        {
            "path": "pkg/service.py",
            "line": 13,
            "column": 15,
            "kind": "subscript",
            "member": "CLOSED",
            "expression": "LABELS[Status.CLOSED]",
        },
    ]
    assert report.warnings == ()


def test_sorts_deterministically_and_reports_parse_warnings(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "pkg/a.py",
        (
            "from enum import Enum\n\n"
            "class Status(Enum):\n"
            '    OPEN = "open"\n'
            '    CLOSED = "closed"\n'
        ),
    )
    write_python(
        tmp_path,
        "pkg/b.py",
        (
            "def render(status, labels):\n"
            "    if status == Status.CLOSED:\n"
            "        return labels[Status.CLOSED]\n"
            "    return labels[status]\n"
        ),
    )
    write_python(tmp_path, "broken.py", "def nope(:\n")
    git_repository(tmp_path, "pkg", "broken.py")

    report = find_type_discriminations(tmp_path, "Status", file_source=ReversedFileSource())

    assert [item.path for item in report.declarations] == ["pkg/a.py"]
    assert [item.path for item in report.comparisons] == ["pkg/b.py"]
    assert [item.path for item in report.lookups] == ["pkg/b.py"]
    warnings = list(report.warnings)
    assert len(warnings) == 1
    assert_invalid_python_warning(warnings[0], "broken.py")


def test_reports_decode_warning_without_losing_selected_type_evidence(tmp_path: Path) -> None:
    write_python(tmp_path, "valid.py", "class Status:\n    OPEN = 42\n")
    write_bytes(tmp_path, "bad_encoding.py", b"\xff")
    git_repository(tmp_path, "valid.py", "bad_encoding.py")

    report = find_type_discriminations(tmp_path, "Status")

    assert [item.to_dict() for item in report.declarations] == [
        {
            "path": "valid.py",
            "line": 1,
            "column": 0,
            "qualified_name": "Status",
            "kind": "type",
            "members": ["OPEN"],
        }
    ]
    assert report.comparisons == ()
    assert report.lookups == ()
    assert len(report.warnings) == 1
    assert_unreadable_file_warning(report.warnings[0], "bad_encoding.py")


def test_propagates_missing_tracked_file_instead_of_returning_partial_discriminations(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing.py"

    class MissingFileSource:
        def python_files(self, repository: Path) -> list[Path]:
            return [missing]

    with pytest.raises(FileNotFoundError) as failure:
        find_type_discriminations(tmp_path, "Status", file_source=MissingFileSource())

    assert failure.value.filename == str(missing)
