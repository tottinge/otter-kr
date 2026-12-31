from pathlib import Path

import pytest

from otter_kr.python_names import find_names
from tests.support import git_repository, write_python


@pytest.mark.parametrize(
    "source,kind,column",
    [
        ("neighborhood.observe_source(tree, path)\n", "attribute_reference", 0),
        ("callback = neighborhood.observe_source\n", "attribute_reference", 11),
        ("neighborhood.observe_source = callback\n", "attribute_assignment", 0),
        ("del neighborhood.observe_source\n", "attribute_delete", 4),
    ],
    ids=["method-call", "read", "write", "delete"],
)
def test_reports_attribute_use_with_its_syntactic_role(
    tmp_path: Path, source, kind, column
) -> None:
    write_python(tmp_path, "service.py", source)
    git_repository(tmp_path, "service.py")

    report = find_names(tmp_path, "observe_source")

    assert report.to_dict()["occurrences"] == [
        {
            "path": "service.py",
            "line": 1,
            "column": column,
            "name": "observe_source",
            "kind": kind,
        },
    ]


def test_attribute_search_retains_definitions_and_distinct_receivers(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "service.py",
        "def observe_source():\n    pass\n"
        "left.observe_source()\nright.observe_source()\nright.build()\n",
    )
    git_repository(tmp_path, "service.py")

    report = find_names(tmp_path, "observe_source")

    assert [(item.line, item.name, item.kind) for item in report.occurrences] == [
        (1, "observe_source", "function"),
        (3, "observe_source", "attribute_reference"),
        (4, "observe_source", "attribute_reference"),
    ]


def test_chained_attributes_retain_receiver_names_and_lexical_matches(tmp_path: Path) -> None:
    write_python(tmp_path, "service.py", "payment.payment_total.value\n")
    git_repository(tmp_path, "service.py")

    report = find_names(tmp_path, "payment")

    assert [(item.name, item.kind) for item in report.occurrences] == [
        ("payment_total", "attribute_reference"),
        ("payment", "reference"),
    ]


def test_returns_no_occurrences_when_no_identifier_or_attribute_matches(tmp_path: Path) -> None:
    write_python(tmp_path, "service.py", "neighborhood.build()\n")
    git_repository(tmp_path, "service.py")

    report = find_names(tmp_path, "observe_source")

    assert report.occurrences == ()


def test_finds_exact_definition_and_reference(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "payments/service.py",
        "def collect_payment(payment):\n    return payment\n",
    )
    git_repository(tmp_path, "payments")

    report = find_names(tmp_path, "collect_payment")

    assert report.files_scanned == 1
    assert [(item.path, item.line, item.name, item.kind) for item in report.occurrences] == [
        ("payments/service.py", 1, "collect_payment", "function"),
    ]


def test_finds_lexical_family_across_identifier_styles(tmp_path: Path) -> None:
    write_python(
        tmp_path,
        "payments.py",
        "class PaymentProcessor:\n    pass\n\npayment_processor = PaymentProcessor()\n",
    )
    git_repository(tmp_path, "payments.py")

    report = find_names(tmp_path, "payment")

    assert {(item.name, item.kind) for item in report.occurrences} == {
        ("PaymentProcessor", "class"),
        ("PaymentProcessor", "reference"),
        ("payment_processor", "assignment"),
    }


def test_reports_syntax_failures_without_losing_valid_evidence(tmp_path: Path) -> None:
    write_python(tmp_path, "valid.py", "customer_id = 1\n")
    write_python(tmp_path, "broken.py", "def nope(:\n")
    git_repository(tmp_path, "valid.py", "broken.py")

    report = find_names(tmp_path, "customer")

    assert [item.name for item in report.occurrences] == ["customer_id"]
    assert len(report.parse_failures) == 1
    assert report.parse_failures[0].path == "broken.py"
    assert report.parse_failures[0].line == 1


def test_ignores_hidden_and_environment_directories(tmp_path: Path) -> None:
    write_python(tmp_path, "app.py", "visible_name = 1\n")
    write_python(tmp_path, ".hidden/secret.py", "visible_name = 2\n")
    write_python(tmp_path, ".venv/library.py", "visible_name = 3\n")
    git_repository(tmp_path, "app.py")

    report = find_names(tmp_path, "visible")

    assert report.files_scanned == 1
    assert [item.path for item in report.occurrences] == ["app.py"]
