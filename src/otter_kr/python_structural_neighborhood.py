"""Structural Python neighborhood evidence around a seed identifier."""

from __future__ import annotations

import ast
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

from otter_kr.git_files import TrackedFileSource
from otter_kr.python_identity import identifier_words, module_name
from otter_kr.python_imports import resolve_relative_target
from otter_kr.python_neighborhood import node_name
from otter_kr.python_source import PythonSource
from otter_kr.python_sources import tracked_python_files


@dataclass(frozen=True, slots=True)
class StructuralEdge:
    seed: str
    neighbor: str
    weight: int
    reason: str

    def to_dict(self) -> dict[str, object]:
        return {
            "seed": self.seed,
            "neighbor": self.neighbor,
            "weight": self.weight,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class StructuralNeighbor:
    name: str
    occurrence_count: int
    reason_weights: tuple[tuple[str, int], ...]

    def node(self) -> dict[str, object]:
        return {"name": self.name, "occurrence_count": self.occurrence_count}

    def edges_from(self, seed: str) -> tuple[StructuralEdge, ...]:
        return tuple(
            StructuralEdge(seed, self.name, weight, reason)
            for reason, weight in self.reason_weights
        )


@dataclass(frozen=True, slots=True)
class PythonStructuralNeighborhoodReport:
    seed: str
    files_scanned: int
    neighbors: tuple[StructuralNeighbor, ...]
    parse_failures: tuple[dict[str, object], ...]

    @property
    def nodes(self) -> tuple[dict[str, object], ...]:
        return tuple(neighbor.node() for neighbor in self.neighbors)

    @property
    def edges(self) -> tuple[StructuralEdge, ...]:
        return tuple(edge for neighbor in self.neighbors for edge in neighbor.edges_from(self.seed))

    def to_dict(self) -> dict[str, object]:
        return {
            "language": "python",
            "seed": self.seed,
            "files_scanned": self.files_scanned,
            "nodes": list(self.nodes),
            "edges": [edge.to_dict() for edge in self.edges],
            "parse_failures": [dict(failure) for failure in self.parse_failures],
        }


class StructuralNeighborhoodBuilder:
    """Accumulate occurrences separately from reason-qualified relationship weights."""

    def __init__(self, seed: str) -> None:
        self._seed = seed
        self._occurrences: Counter[str] = Counter()
        self._relationships: defaultdict[str, Counter[str]] = defaultdict(Counter)

    def _relate(self, neighbor: str, reason: str, weight: int = 1) -> None:
        self._relationships[neighbor][reason] += weight

    def _import_target(self, module: str) -> None:
        self._relate(module, "import target")
        self._occurrences[module] += 1

    def observe_source(self, tree: ast.Module, relative_path: Path) -> None:
        names = [name for node in ast.walk(tree) if (name := node_name(node))]
        name_counts = Counter(names)
        self._occurrences.update(names)
        source_module = module_name(relative_path)
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and any(
                alias.name == self._seed for alias in node.names
            ):
                target_module, unresolved = resolve_relative_target(
                    source_module,
                    node.level,
                    node.module,
                    source_is_package=relative_path.name == "__init__.py",
                )
                if not unresolved and target_module:
                    self._import_target(target_module)
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname == self._seed:
                        self._import_target(alias.name)
        if self._seed not in names:
            return
        for name in set(names):
            if name != self._seed:
                self._relate(name, "shared file")
                if name_counts[self._seed] > 1 and name_counts[name] > 1:
                    self._relate(
                        name,
                        "repeated co-occurrence",
                        min(name_counts[self._seed], name_counts[name]),
                    )
        for parent in ast.walk(tree):
            child_names = [
                name for node in ast.iter_child_nodes(parent) if (name := node_name(node))
            ]
            if self._seed in child_names:
                for name in child_names:
                    if name != self._seed:
                        self._relate(name, "AST adjacency")
        for scope in ast.walk(tree):
            if not isinstance(
                scope, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Lambda
            ):
                continue
            scope_names = {name for node in ast.walk(scope) if (name := node_name(node))}
            if self._seed in scope_names:
                for name in scope_names - {self._seed}:
                    self._relate(name, "shared scope")

    def build(
        self, files_scanned: int, parse_failures: tuple[dict[str, object], ...] = ()
    ) -> PythonStructuralNeighborhoodReport:
        neighbors = tuple(
            StructuralNeighbor(name, self._occurrences[name], tuple(sorted(reasons.items())))
            for name, reasons in sorted(self._relationships.items())
        )
        return PythonStructuralNeighborhoodReport(
            self._seed, files_scanned, neighbors, parse_failures
        )


def find_structural_neighborhood(
    repository: Path, seed: str, file_source: TrackedFileSource | None = None
) -> PythonStructuralNeighborhoodReport:
    repository = repository.resolve()
    if not repository.is_dir():
        raise ValueError(f"Repository is not a directory: {repository}")
    if not identifier_words(seed):
        raise ValueError("Seed must contain at least one letter or number")
    files = tracked_python_files(repository, file_source)
    neighborhood = StructuralNeighborhoodBuilder(seed)
    failures: list[dict[str, object]] = []
    for path in files:
        relative_path = path.relative_to(repository)
        relative = relative_path.as_posix()
        try:
            tree = PythonSource.read(path, relative_path=relative).parsed().tree
        except (SyntaxError, UnicodeError) as error:
            failures.append({"path": relative, "message": str(error)})
            continue
        neighborhood.observe_source(tree, relative_path)
    return neighborhood.build(len(files), tuple(failures))
