from pathlib import Path

import pytest

from otter_kr.python_literals import find_repeated_literals
from tests.support import (
    assert_invalid_python_warning,
    assert_unreadable_file_warning,
    git_repository,
    write_bytes,
    write_python,
)


def test_reports_repeated_non_trivial_literals_with_locations(tmp_path: Path) -> None:
    source = (
        'MESSAGE = "retry later"\n\ndef run():\n'
        '    return "retry later", 42\n\ndef again():\n'
        '    return "retry later", 42\n'
    )
    write_python(tmp_path, "app.py", source)
    git_repository(tmp_path, "app.py")

    report = find_repeated_literals(tmp_path)

    assert [(literal.kind, literal.value, literal.count) for literal in report.literals] == [
        ("integer", "42", 2),
        ("string", "retry later", 3),
    ]
    lines = source.splitlines()
    for literal in report.literals:
        assert all(occurrence.path == "app.py" for occurrence in literal.occurrences)
        assert all(
            literal.value in lines[occurrence.line - 1] for occurrence in literal.occurrences
        )


def test_excludes_trivial_constants_and_untracked_files(tmp_path: Path) -> None:
    write_python(tmp_path, "tracked.py", 'def f():\n    return None, True, 0, 1, "", 42\n')
    write_python(tmp_path, "untracked.py", "value = 42\nvalue = 42\n")
    git_repository(tmp_path, "tracked.py")

    report = find_repeated_literals(tmp_path)

    assert report.literals == ()


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"], ids=["lf", "crlf", "cr"])
def test_preserves_repeated_multiline_literal_values_locations_and_source_warnings(
    tmp_path: Path, newline: bytes
) -> None:
    write_bytes(
        tmp_path,
        "app.py",
        newline.join([b'a = """retry', b'later"""', b'b = """retry', b'later"""', b""]),
    )
    write_bytes(tmp_path, "bad_encoding.py", b"\xff")
    write_python(tmp_path, "broken.py", "def nope(:\n")
    git_repository(tmp_path, "app.py", "bad_encoding.py", "broken.py")

    report = find_repeated_literals(tmp_path)

    assert [item.to_dict() for item in report.literals] == [
        {
            "kind": "string",
            "value": "retry\nlater",
            "count": 2,
            "occurrences": [
                {"path": "app.py", "line": 1, "column": 4},
                {"path": "app.py", "line": 3, "column": 4},
            ],
        }
    ]
    assert len(report.warnings) == 2
    assert_unreadable_file_warning(report.warnings[0], "bad_encoding.py")
    assert_invalid_python_warning(report.warnings[1], "broken.py")


def test_propagates_missing_tracked_file_instead_of_returning_partial_literals(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing.py"

    class MissingFileSource:
        def python_files(self, repository: Path) -> list[Path]:
            return [missing]

    with pytest.raises(FileNotFoundError) as failure:
        find_repeated_literals(tmp_path, file_source=MissingFileSource())

    assert failure.value.filename == str(missing)
