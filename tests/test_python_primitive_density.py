from pathlib import Path

import pytest

from otter_kr.python_primitive_density import analyze_primitive_density
from tests.support import (
    assert_invalid_python_warning,
    assert_unreadable_file_warning,
    git_repository,
    write_bytes,
    write_python,
)


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"], ids=["lf", "crlf", "cr"])
def test_reports_primitive_density_ratio_for_files_and_nodes(
    tmp_path: Path, newline: bytes
) -> None:
    write_bytes(
        tmp_path,
        "orders.py",
        newline.join(
            [
                b"class Customer:",
                b"    pass",
                b"",
                b"class Order:",
                b"    total: int",
                b"    currency: str",
                b"    owner: Customer",
                b"    metadata: dict",
                b"",
                b"    def approve(self, status: str, reviewer: Customer, count: int):",
                b"        pass",
                b"",
            ]
        ),
    )
    git_repository(tmp_path, "orders.py")

    report = analyze_primitive_density(tmp_path)

    file_evidence = report.files[0]
    assert [(item.name, item.line, item.column) for item in file_evidence.nodes] == [
        ("Order", 4, 0),
        ("Order.approve", 10, 4),
    ]
    assert file_evidence.path == "orders.py"
    assert file_evidence.primitive_count == 5
    assert file_evidence.specialized_count == 2
    assert file_evidence.primitive_ratio == 5 / 7
    assert [
        (item.name, item.primitive_count, item.specialized_count) for item in file_evidence.nodes
    ] == [
        ("Order", 3, 1),
        ("Order.approve", 2, 1),
    ]


def test_ignores_unannotated_values(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "plain.py",
        "class Plain:\n    value = 1\n\n    def update(self, value):\n        pass\n",
    )
    git_repository(tmp_path, "plain.py")

    report = analyze_primitive_density(tmp_path)

    assert report.files[0].nodes == ()
    assert report.files[0].primitive_count == 0
    assert report.files[0].specialized_count == 0
    assert report.files[0].primitive_ratio is None


def test_preserves_file_and_node_order_while_sorting_source_warnings(tmp_path: Path) -> None:
    write_python(tmp_path, "a.py", "class First:\n    field: int\n")
    write_python(
        tmp_path,
        "b.py",
        "def zeta(value: str):\n    pass\n\ndef alpha(item: Customer):\n    pass\n",
    )
    write_python(tmp_path, "broken.py", "def nope(:\n")
    write_bytes(tmp_path, "bad_encoding.py", b"\xff")

    class OrderedFileSource:
        def python_files(self, repository: Path) -> list[Path]:
            return [repository / name for name in ("b.py", "broken.py", "a.py", "bad_encoding.py")]

    report = analyze_primitive_density(tmp_path, file_source=OrderedFileSource())

    assert [item.path for item in report.files] == ["b.py", "a.py"]
    assert [[node.name for node in item.nodes] for item in report.files] == [
        ["zeta", "alpha"],
        ["First"],
    ]
    assert [(item.primitive_count, item.specialized_count) for item in report.files] == [
        (1, 1),
        (1, 0),
    ]
    assert len(report.warnings) == 2
    assert_unreadable_file_warning(report.warnings[0], "bad_encoding.py")
    assert_invalid_python_warning(report.warnings[1], "broken.py")


def test_propagates_missing_tracked_file_instead_of_returning_partial_density(
    tmp_path: Path,
) -> None:
    missing = tmp_path / "missing.py"

    class MissingFileSource:
        def python_files(self, repository: Path) -> list[Path]:
            return [missing]

    with pytest.raises(FileNotFoundError) as failure:
        analyze_primitive_density(tmp_path, file_source=MissingFileSource())

    assert failure.value.filename == str(missing)
