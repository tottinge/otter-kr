"""Build a deterministic import-backed graph for Python repositories."""

from __future__ import annotations

from pathlib import Path

from otter_kr.evidence_graph import EvidenceEdge, EvidenceGraph, build_evidence_graph
from otter_kr.python_identity import module_name
from otter_kr.python_imports import import_python
from otter_kr.python_sources import tracked_python_files


def build_python_import_graph(repository: Path) -> EvidenceGraph:
    report = import_python(repository)
    tracked = {
        module_name(path.relative_to(repository.resolve()))
        for path in tracked_python_files(repository.resolve())
    }
    import_targets = {module: module for module in tracked}
    for module in tracked:
        if module.startswith("src."):
            import_targets.setdefault(module.removeprefix("src."), module)
    edges = tuple(
        EvidenceEdge(
            source=edge.source_module,
            target=import_targets.get(edge.target_module, f"module:{edge.target_module}"),
            weight=1.0,
            provenance="python.import",
        )
        for edge in report.edges
    )
    return build_evidence_graph(
        edges,
        parameters={"tracked_by": "git", "language": "python", "pathspec": "*.py"},
        nodes=tuple(sorted(tracked)),
    )
