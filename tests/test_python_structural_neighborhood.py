import ast
from pathlib import Path

from otter_kr.python_structural_neighborhood import (
    StructuralNeighborhoodBuilder,
    find_structural_neighborhood,
)


class FakeFiles:
    def __init__(self, paths: list[Path]) -> None:
        self.paths = paths

    def python_files(self, repository: Path) -> list[Path]:
        return self.paths


def test_reports_each_neighbor_once_across_relationship_reasons(tmp_path: Path) -> None:
    first = tmp_path / "first.py"
    second = tmp_path / "second.py"
    for source in (first, second):
        source.write_text("def payment(amount):\n    total = amount\n    return total\n")

    report = find_structural_neighborhood(tmp_path, "payment", FakeFiles([second, first]))

    assert report.to_dict() == {
        "language": "python",
        "seed": "payment",
        "files_scanned": 2,
        "nodes": [
            {"name": "amount", "occurrence_count": 4},
            {"name": "total", "occurrence_count": 4},
        ],
        "edges": [
            {"seed": "payment", "neighbor": "amount", "weight": 2, "reason": "shared file"},
            {"seed": "payment", "neighbor": "amount", "weight": 2, "reason": "shared scope"},
            {"seed": "payment", "neighbor": "total", "weight": 2, "reason": "shared file"},
            {"seed": "payment", "neighbor": "total", "weight": 2, "reason": "shared scope"},
        ],
        "parse_failures": [],
    }


def test_serialized_nodes_do_not_mutate_completed_evidence(tmp_path: Path) -> None:
    source = tmp_path / "service.py"
    source.write_text("def payment(amount):\n    total = amount\n    return total\n")
    report = find_structural_neighborhood(tmp_path, "payment", FakeFiles([source]))

    serialized = report.to_dict()
    serialized["nodes"][0]["occurrence_count"] = 999

    assert report.to_dict()["nodes"] == [
        {"name": "amount", "occurrence_count": 2},
        {"name": "total", "occurrence_count": 2},
    ]


def test_reports_shared_file_and_ast_adjacency_as_separate_evidence(tmp_path: Path) -> None:
    source = tmp_path / "service.py"
    source.write_text(
        "def payment(amount):\n    total = amount\n    return total\n",
        encoding="utf-8",
    )
    report = find_structural_neighborhood(tmp_path, "payment", FakeFiles([source]))

    assert {
        "seed": "payment",
        "neighbor": "amount",
        "weight": 1,
        "reason": "shared file",
    } in report.to_dict()["edges"]
    assert {
        "seed": "payment",
        "neighbor": "total",
        "weight": 1,
        "reason": "shared file",
    } in report.to_dict()["edges"]
    assert {
        "seed": "payment",
        "neighbor": "amount",
        "weight": 1,
        "reason": "shared scope",
    } in report.to_dict()["edges"]
    assert {
        "seed": "payment",
        "neighbor": "total",
        "weight": 1,
        "reason": "shared scope",
    } in report.to_dict()["edges"]


def test_reports_non_import_names_repeated_in_one_scope(tmp_path: Path) -> None:
    source = tmp_path / "service.py"
    source.write_text(
        "def payment(amount):\n    total = amount\n    return total + amount\n",
        encoding="utf-8",
    )

    report = find_structural_neighborhood(tmp_path, "amount", FakeFiles([source]))

    assert {
        "seed": "amount",
        "neighbor": "total",
        "weight": 1,
        "reason": "shared scope",
    } in report.to_dict()["edges"]


def test_reports_repeated_non_import_cooccurrence_as_distinct_evidence(tmp_path: Path) -> None:
    source = tmp_path / "service.py"
    source.write_text(
        "def payment(amount, total):\n    amount = total\n    return amount + total\n",
        encoding="utf-8",
    )

    report = find_structural_neighborhood(tmp_path, "amount", FakeFiles([source]))

    assert {
        "seed": "amount",
        "neighbor": "total",
        "weight": 3,
        "reason": "repeated co-occurrence",
    } in report.to_dict()["edges"]


def test_reports_direct_from_import_target_for_seed(tmp_path: Path) -> None:
    source = tmp_path / "service.py"
    source.write_text(
        "from app.models import Payment\n\ndef quote():\n    return Payment()\n",
        encoding="utf-8",
    )

    report = find_structural_neighborhood(tmp_path, "Payment", FakeFiles([source]))

    assert {
        "seed": "Payment",
        "neighbor": "app.models",
        "weight": 1,
        "reason": "import target",
    } in report.to_dict()["edges"]


def test_aggregates_repeated_direct_import_targets(tmp_path: Path) -> None:
    first = tmp_path / "first.py"
    second = tmp_path / "second.py"
    first.write_text("from app.models import Payment\nPayment()\n", encoding="utf-8")
    second.write_text("from app.models import Payment\nPayment()\n", encoding="utf-8")

    report = find_structural_neighborhood(tmp_path, "Payment", FakeFiles([first, second]))

    assert {
        "seed": "Payment",
        "neighbor": "app.models",
        "weight": 2,
        "reason": "import target",
    } in report.to_dict()["edges"]
    assert {"name": "app.models", "occurrence_count": 2} in report.to_dict()["nodes"]


def test_reports_plain_import_alias_target_for_seed(tmp_path: Path) -> None:
    source = tmp_path / "service.py"
    source.write_text("import app.models as Payment\nPayment.quote()\n", encoding="utf-8")

    report = find_structural_neighborhood(tmp_path, "Payment", FakeFiles([source]))

    assert {
        "seed": "Payment",
        "neighbor": "app.models",
        "weight": 1,
        "reason": "import target",
    } in report.to_dict()["edges"]


def test_rejects_unaliased_plain_import_as_seed_target(tmp_path: Path) -> None:
    source = tmp_path / "service.py"
    source.write_text("import app.models\nPayment()\n", encoding="utf-8")

    report = find_structural_neighborhood(tmp_path, "Payment", FakeFiles([source]))

    assert not any(edge["reason"] == "import target" for edge in report.to_dict()["edges"])


def test_resolves_relative_from_import_target_for_seed(tmp_path: Path) -> None:
    source = tmp_path / "pkg" / "service.py"
    source.parent.mkdir()
    source.write_text("from .models import Payment\nPayment()\n", encoding="utf-8")

    report = find_structural_neighborhood(tmp_path, "Payment", FakeFiles([source]))

    assert {
        "seed": "Payment",
        "neighbor": "pkg.models",
        "weight": 1,
        "reason": "import target",
    } in report.to_dict()["edges"]


def test_resolves_relative_target_from_package_initializer(tmp_path: Path) -> None:
    source = tmp_path / "pkg" / "__init__.py"
    source.parent.mkdir()
    source.write_text("from .models import Payment\n", encoding="utf-8")

    report = find_structural_neighborhood(tmp_path, "Payment", FakeFiles([source]))

    assert any(edge["neighbor"] == "pkg.models" for edge in report.to_dict()["edges"])


def test_resolves_parent_relative_from_import_target(tmp_path: Path) -> None:
    source = tmp_path / "pkg" / "sub" / "service.py"
    source.parent.mkdir(parents=True)
    source.write_text("from ..models import Payment\nPayment()\n", encoding="utf-8")

    report = find_structural_neighborhood(tmp_path, "Payment", FakeFiles([source]))

    assert any(edge["neighbor"] == "pkg.models" for edge in report.to_dict()["edges"])


def test_rejects_relative_import_that_escapes_package_boundary(tmp_path: Path) -> None:
    source = tmp_path / "pkg" / "service.py"
    source.parent.mkdir()
    source.write_text("from ..models import Payment\nPayment()\n", encoding="utf-8")

    report = find_structural_neighborhood(tmp_path, "Payment", FakeFiles([source]))

    assert not any(edge["reason"] == "import target" for edge in report.to_dict()["edges"])


def test_later_sources_do_not_change_built_neighborhood() -> None:
    tree = ast.parse("def payment(amount): return amount")
    neighborhood = StructuralNeighborhoodBuilder("payment")
    neighborhood.observe_source(tree, Path("first.py"))
    first = neighborhood.build(files_scanned=1)

    neighborhood.observe_source(tree, Path("second.py"))
    second = neighborhood.build(files_scanned=2)

    assert first.nodes == ({"name": "amount", "occurrence_count": 2},)
    assert second.nodes == ({"name": "amount", "occurrence_count": 4},)
    assert [(edge.reason, edge.weight) for edge in first.edges] == [
        ("shared file", 1),
        ("shared scope", 1),
    ]
    assert [(edge.reason, edge.weight) for edge in second.edges] == [
        ("shared file", 2),
        ("shared scope", 2),
    ]
