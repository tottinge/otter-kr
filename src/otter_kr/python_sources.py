"""Shared tracked Python source parsing and qualified function discovery."""

from __future__ import annotations

import ast
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from otter_kr.git_files import GitCliFileSource, TrackedFileSource
from otter_kr.python_source import PythonSource


@dataclass(frozen=True, slots=True)
class CollectedFunction:
    node: ast.FunctionDef | ast.AsyncFunctionDef
    path: str
    qualified_name: str
    kind: str
    line: int
    column: int
    end_line: int


def is_repository_python_path(value: str) -> bool:
    """Recognize normalized repository-relative Python file selectors without reading them."""
    path = Path(value)
    return (
        not path.is_absolute()
        and path.suffix == ".py"
        and path.as_posix() == value
        and ".." not in path.parts
        and "\\" not in value
    )


def tracked_python_files(
    repository: Path, file_source: TrackedFileSource | None = None
) -> list[Path]:
    """Enumerate tracked sources in provider order; callers retain root admission."""
    return (file_source or GitCliFileSource()).python_files(repository)


def collect_tracked_python_sources(
    repository: Path,
    file_source: TrackedFileSource | None,
    warnings: list[dict[str, str]],
    *,
    target_paths: set[str] | None = None,
) -> Iterator[PythonSource]:
    """Capture tracked bytes with the existing selection and read-error policy."""
    repository = repository.resolve()
    if not repository.is_dir():
        raise ValueError(f"Repository is not a directory: {repository}")
    for path in tracked_python_files(repository, file_source):
        relative = path.relative_to(repository).as_posix()
        if target_paths is not None and relative not in target_paths:
            continue
        try:
            if target_paths is not None and (path.resolve() != path or not path.is_file()):
                raise OSError("Expected a regular tracked file.")
            source = PythonSource.read(path, relative_path=relative)
        except OSError:
            if target_paths is None:
                raise
            warnings.append(
                {
                    "code": "unreadable_file",
                    "path": relative,
                    "message": "Could not read tracked file.",
                }
            )
            continue
        yield source


def collect_tracked_python_trees(
    repository: Path,
    file_source: TrackedFileSource | None,
    warnings: list[dict[str, str]],
    *,
    target_paths: set[str] | None = None,
) -> Iterator[tuple[str, ast.Module]]:
    for source in collect_tracked_python_sources(
        repository, file_source, warnings, target_paths=target_paths
    ):
        tree = source.parse(warnings)
        if tree is not None:
            yield source.path, tree


def collect_tracked_functions(
    repository: Path,
    file_source: TrackedFileSource | None,
    warnings: list[dict[str, str]],
    *,
    target_paths: set[str] | None = None,
) -> Iterator[CollectedFunction]:
    for relative, tree in collect_tracked_python_trees(
        repository, file_source, warnings, target_paths=target_paths
    ):
        collector = FunctionCollector(relative)
        collector.visit(tree)
        yield from collector.definitions


@dataclass(frozen=True, slots=True)
class _DefinitionContext:
    name: str
    kind: Literal["class", "function"]

    @property
    def child_function_kind(self) -> Literal["method", "function"]:
        return "method" if self.kind == "class" else "function"


class FunctionCollector(ast.NodeVisitor):
    def __init__(self, relative_path: str) -> None:
        self.relative_path = relative_path
        self.stack: list[_DefinitionContext] = []
        self.definitions: list[CollectedFunction] = []

    def qualified_name(self, name: str) -> str:
        components = [context.name for context in self.stack]
        return ".".join([*components, name])

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        qualname = self.qualified_name(node.name)
        kind = self.stack[-1].child_function_kind if self.stack else "function"
        definition = CollectedFunction(
            node=node,
            path=self.relative_path,
            qualified_name=qualname,
            kind=kind,
            line=node.lineno,
            column=node.col_offset,
            end_line=node.end_lineno or node.lineno,
        )
        self.definitions.append(definition)
        self.stack.append(_DefinitionContext(name=node.name, kind="function"))
        self.generic_visit(node)
        self.stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.stack.append(_DefinitionContext(name=node.name, kind="class"))
        self.generic_visit(node)
        self.stack.pop()
