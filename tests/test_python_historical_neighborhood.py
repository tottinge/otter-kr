from pathlib import Path
from types import SimpleNamespace

from otter_kr.git_ports import CommitFileChange
from otter_kr.python_historical_neighborhood import find_historical_neighborhood
from tests.support import git_repository, write_python


class FakeChanges:
    def commit_file_changes(self, repository: Path, query: object) -> list[CommitFileChange]:
        return [
            CommitFileChange("c2", 200, "src/a.py", 1, 0),
            CommitFileChange("c2", 200, "src/b.py", 1, 0),
        ]


def test_includes_a_seed_file_that_only_uses_an_attribute(tmp_path: Path) -> None:
    write_python(tmp_path, "src/a.py", "neighborhood.observe_source()\n")
    write_python(tmp_path, "src/b.py", "unrelated = 1\n")
    git_repository(tmp_path, "src")

    report = find_historical_neighborhood(
        tmp_path, "observe_source", since_unix_time=100, limit=4, changes=FakeChanges()
    )

    assert report.seed_paths == ("src/a.py",)
    assert [(edge.seed_path, edge.neighbor_path) for edge in report.edges] == [
        ("src/a.py", "src/b.py"),
    ]


def test_reports_bounded_history_provenance(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        "otter_kr.python_historical_neighborhood.find_names",
        lambda repository, seed: SimpleNamespace(
            occurrences=(SimpleNamespace(path="src/a.py"),),
            parse_failures=(),
        ),
    )

    report = find_historical_neighborhood(
        tmp_path,
        "Payment",
        since_unix_time=100,
        limit=4,
        changes=FakeChanges(),
    )

    data = report.to_dict()
    assert data["report_version"] == "1"
    assert data["since_unix_time"] == 100
    assert data["limit"] == 4
    assert data["source_file_filter"]["tracked_by"] == "git"
    assert data["edges"][0]["neighbor_path"] == "src/b.py"
