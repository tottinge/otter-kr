"""Bounded Python names, dependencies, and test mappings for review packets."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from otter_kr.python_imports import import_python
from otter_kr.python_source import PythonSource
from otter_kr.python_sources import tracked_python_files
from otter_kr.python_tests import find_tests_for_symbols


@dataclass(frozen=True, slots=True)
class PythonReviewContext:
    names: tuple[dict[str, object], ...]
    dependencies: dict[str, object]
    tests: tuple[dict[str, object], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "names": list(self.names),
            "dependencies": self.dependencies,
            "tests": list(self.tests),
        }


def collect_python_review_context(
    repository: Path,
    *,
    limit: int,
    path: str | None = None,
    paths: tuple[str, ...] | None = None,
) -> PythonReviewContext:
    resolved = repository.resolve()
    files = tracked_python_files(resolved)
    selected_paths = paths or ((path,) if path is not None else None)
    if selected_paths is not None:
        files = [
            candidate
            for candidate in files
            if candidate.relative_to(resolved).as_posix() in selected_paths
        ]
    names: list[dict[str, object]] = []
    for path in files:
        relative = path.relative_to(resolved).as_posix()
        try:
            tree = PythonSource.read(path, relative_path=relative).parsed().tree
        except (OSError, SyntaxError, UnicodeError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
                names.append(
                    {
                        "path": relative,
                        "line": node.lineno,
                        "column": node.col_offset,
                        "name": node.name,
                        "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                    }
                )
    names.sort(key=lambda item: (str(item["path"]), int(item["line"]), int(item["column"])))
    selected = tuple(names[:limit])
    symbols = tuple(str(item["name"]) for item in selected)
    mappings = find_tests_for_symbols(resolved, symbols)
    tests = tuple(mappings[symbol].to_dict() for symbol in symbols)
    dependencies = import_python(resolved).to_dict()
    if selected_paths is not None:
        dependencies["edges"] = [
            edge for edge in dependencies["edges"] if edge["path"] in selected_paths
        ]
        dependencies["warnings"] = [
            warning for warning in dependencies["warnings"] if warning["path"] in selected_paths
        ]
    edges = dependencies["edges"]
    dependencies["edge_count"] = len(edges)
    dependencies["edges"] = edges[:limit]
    dependencies["edges_truncated"] = len(edges) > limit
    return PythonReviewContext(selected, dependencies, tests)
