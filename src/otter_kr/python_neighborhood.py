"""Exact and lexical identifier-neighborhood evidence for Python repositories."""

from __future__ import annotations

import ast
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from otter_kr.git_files import TrackedFileSource
from otter_kr.python_identity import identifier_words
from otter_kr.python_source import PythonSource
from otter_kr.python_sources import tracked_python_files


@dataclass(frozen=True, slots=True)
class NeighborhoodNode:
    name: str
    occurrence_count: int
    locations: tuple[dict[str, object], ...] = ()

    def to_dict(self) -> dict[str, object]:
        result = {"name": self.name, "occurrence_count": self.occurrence_count}
        if self.locations:
            result["locations"] = list(self.locations)
        return result


@dataclass(frozen=True, slots=True)
class NeighborhoodEdge:
    seed: str
    neighbor: str
    weight: int
    discovery_pass: str
    reason: str

    def to_dict(self) -> dict[str, object]:
        return {
            "seed": self.seed,
            "neighbor": self.neighbor,
            "weight": self.weight,
            "discovery_pass": self.discovery_pass,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class PythonNeighborhoodReport:
    seed: str
    files_scanned: int
    nodes: tuple[NeighborhoodNode, ...]
    edges: tuple[NeighborhoodEdge, ...]
    parse_failures: tuple[dict[str, object], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "language": "python",
            "seed": self.seed,
            "files_scanned": self.files_scanned,
            "nodes": [node.to_dict() for node in self.nodes],
            "edges": [edge.to_dict() for edge in self.edges],
            "parse_failures": list(self.parse_failures),
        }


def find_python_neighborhood(
    repository: Path, seed: str, file_source: TrackedFileSource | None = None
) -> PythonNeighborhoodReport:
    repository = repository.resolve()
    if not repository.is_dir():
        raise ValueError(f"Repository is not a directory: {repository}")
    seed_words = identifier_words(seed)
    if not seed_words:
        raise ValueError("Seed must contain at least one letter or number")

    files = tracked_python_files(repository, file_source)
    counts: Counter[str] = Counter()
    locations: dict[str, list[dict[str, object]]] = {}
    failures: list[dict[str, object]] = []
    for path in files:
        relative = path.relative_to(repository).as_posix()
        try:
            tree = PythonSource.read(path, relative_path=relative).parsed().tree
        except (SyntaxError, UnicodeError) as error:
            failures.append({"path": relative, "message": str(error)})
            continue
        for node in ast.walk(tree):
            name = node_name(node)
            if name is not None:
                counts[name] += 1
                locations.setdefault(name, []).append(
                    {"path": relative, "line": node.lineno, "column": node.col_offset}
                )

    exact = sorted(name for name in counts if name == seed)
    lexical = sorted(
        name
        for name in counts
        if name != seed and _shares_words(seed_words, identifier_words(name))
    )
    names = exact + lexical
    nodes = tuple(
        NeighborhoodNode(name, counts[name], tuple(locations.get(name, ()))) for name in names
    )
    edges = tuple(
        NeighborhoodEdge(
            seed=seed,
            neighbor=name,
            weight=counts[name],
            discovery_pass="exact" if name == seed else "lexical",
            reason="exact identifier match" if name == seed else "shared identifier word",
        )
        for name in names
    )
    return PythonNeighborhoodReport(seed, len(files), nodes, edges, tuple(failures))


def node_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
        return node.name
    if isinstance(node, ast.arg):
        return node.arg
    if isinstance(node, ast.Name):
        return node.id
    return None


def _shares_words(seed_words: tuple[str, ...], candidate_words: tuple[str, ...]) -> bool:
    return bool(seed_words) and bool(set(seed_words) & set(candidate_words))
