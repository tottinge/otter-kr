"""Deterministic function-level complexity evidence for tracked Python files."""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path

from otter_kr.git_files import TrackedFileSource
from otter_kr.python_sources import collect_tracked_functions


@dataclass(frozen=True, slots=True)
class FunctionComplexity:
    path: str
    qualified_name: str
    kind: str
    line: int
    column: int
    end_line: int
    max_nesting_depth: int
    branch_count: int
    line_count: int
    cyclomatic_count: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ComplexityReport:
    language: str
    functions: tuple[FunctionComplexity, ...]
    warnings: tuple[dict[str, str], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "language": self.language,
            "functions": [function.to_dict() for function in self.functions],
            "warnings": list(self.warnings),
        }


def _function_metrics(node: ast.FunctionDef | ast.AsyncFunctionDef) -> tuple[int, int, int]:
    branches = 0
    cyclomatic = 1
    max_nesting = 0

    def visit(current: ast.AST, nesting: int) -> None:
        nonlocal branches, cyclomatic, max_nesting
        if isinstance(current, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            return
        if isinstance(current, ast.If | ast.For | ast.AsyncFor | ast.While | ast.Try | ast.IfExp):
            branches += 1
            cyclomatic += 1
            nesting += 1
            max_nesting = max(max_nesting, nesting)
        elif isinstance(current, ast.BoolOp):
            cyclomatic += len(current.values) - 1
        elif isinstance(current, ast.comprehension):
            branches += 1
            cyclomatic += 1
        for child in ast.iter_child_nodes(current):
            visit(child, nesting)

    for child in ast.iter_child_nodes(node):
        visit(child, 0)
    return branches, cyclomatic, max_nesting


def analyze_python_complexity(
    repository: Path, file_source: TrackedFileSource | None = None
) -> ComplexityReport:
    """Report deterministic AST complexity measurements for tracked Python files."""
    warnings: list[dict[str, str]] = []
    functions: list[FunctionComplexity] = []
    for definition in collect_tracked_functions(repository, file_source, warnings):
        branches, cyclomatic, max_nesting = _function_metrics(definition.node)
        functions.append(
            FunctionComplexity(
                path=definition.path,
                qualified_name=definition.qualified_name,
                kind=definition.kind,
                line=definition.line,
                column=definition.column,
                end_line=definition.end_line,
                max_nesting_depth=max_nesting,
                branch_count=branches,
                line_count=definition.end_line - definition.line + 1,
                cyclomatic_count=cyclomatic,
            )
        )

    return ComplexityReport(
        language="python",
        functions=tuple(
            sorted(
                functions, key=lambda item: (item.path, item.line, item.column, item.qualified_name)
            )
        ),
        warnings=tuple(sorted(warnings, key=lambda item: (item["path"], item["code"]))),
    )
