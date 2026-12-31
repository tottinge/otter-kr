"""Compose existing Python measurements for an exact tracked function."""

import ast
from collections import defaultdict
from collections.abc import Callable, Iterator, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from otter_kr.python_behavioral_neighborhood import _comparison_operator
from otter_kr.python_complexity import _function_metrics
from otter_kr.python_primitive_density import _measure_annotations, _parameter_annotations
from otter_kr.python_source import PythonSource
from otter_kr.python_sources import (
    CollectedFunction,
    FunctionCollector,
    collect_tracked_functions,
    is_repository_python_path,
)
from otter_kr.python_structural_complexity import (
    COMPREHENSION_NODES,
    UnsupportedStructuralSyntax,
    count_operands,
    count_operations,
    count_paths,
)

FUNCTION_PROFILE_CONTRACT_VERSION = "1"

_DECISION_SITE_LIMIT = 16
_ATTRIBUTE_SITE_LIMIT = 16
_COMPREHENSION_SITE_LIMIT = 16
_CALL_SITE_LIMIT = 16
_RETURN_SITE_LIMIT = 16
_ANNOTATION_SITE_LIMIT = 16
_ASSIGNMENT_SITE_LIMIT = 16
_ANNOTATED_ASSIGNMENT_SITE_LIMIT = 16
_ASSIGNMENT_TARGET_LIMIT = 16
_CALL_ARGUMENT_LIMIT = 16
_EXPRESSION_CHARACTER_LIMIT = 256


@dataclass(frozen=True, slots=True)
class FunctionTarget:
    path: str
    qualified_name: str

    def __post_init__(self) -> None:
        if not is_repository_python_path(self.path):
            raise ValueError("path must be a repository-relative Python file.")
        if not all(part.isidentifier() for part in self.qualified_name.split(".")):
            raise ValueError("qualified_name must be a dot-separated Python identifier.")


def _structural_measure(counter: Callable[[], int]) -> dict[str, object]:
    try:
        return {"count": counter()}
    except UnsupportedStructuralSyntax as error:
        return {"diagnostic": str(error)}


def profile_python_function(repository: Path, target: FunctionTarget) -> dict[str, object]:
    """Return metrics for the one definition matching the file and qualified name."""
    return _profiles_for_targets(repository, (target,))[0]


def profile_python_source(source: PythonSource, qualified_name: str) -> dict[str, object]:
    """Profile one exact name using the same captured bytes as the source identity."""
    return profile_python_source_functions(source, (qualified_name,))[0]


def profile_python_source_functions(
    source: PythonSource, qualified_names: Sequence[str]
) -> list[dict[str, object]]:
    """Parse captured bytes once and retain one profile per requested name."""
    warnings: list[dict[str, str]] = []
    tree = source.parse(warnings)
    collector = FunctionCollector(source.path)
    if tree is not None:
        collector.visit(tree)
    return [
        _profile_matches(
            [item for item in collector.definitions if item.qualified_name == name], warnings
        )
        for name in qualified_names
    ]


def profile_python_functions(
    repository: Path, targets: Sequence[FunctionTarget]
) -> dict[str, object]:
    """Return one profile per requested target in request order."""
    return {
        "profiles": [
            {"target": asdict(target), **profile}
            for target, profile in zip(
                targets, _profiles_for_targets(repository, targets), strict=True
            )
        ]
    }


def _profiles_for_targets(
    repository: Path, targets: Sequence[FunctionTarget]
) -> list[dict[str, object]]:
    selected = {(target.path, target.qualified_name): target for target in targets}
    definitions: dict[FunctionTarget, list[CollectedFunction]] = defaultdict(list)
    warnings: list[dict[str, str]] = []
    for definition in collect_tracked_functions(
        repository, None, warnings, target_paths={target.path for target in targets}
    ):
        target = selected.get((definition.path, definition.qualified_name))
        if target is not None:
            definitions[target].append(definition)

    warnings_by_path: dict[str, list[dict[str, str]]] = defaultdict(list)
    for warning in warnings:
        warnings_by_path[warning["path"]].append(warning)
    profiles = {
        target: _profile_matches(definitions[target], warnings_by_path[target.path])
        for target in selected.values()
    }
    return [profiles[target] for target in targets]


def _body_nodes(
    node: ast.AST,
    parent: ast.AST,
) -> Iterator[tuple[ast.AST, ast.AST]]:
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Lambda):
        return
    yield node, parent
    for child in ast.iter_child_nodes(node):
        yield from _body_nodes(child, node)


def _function_evidence(node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, object]:
    """Gather the function's evidence streams through the shared lexical body walker."""
    guards: list[ast.expr] = []
    comparisons: list[ast.expr] = []
    accesses: list[tuple[int, int, str, list[str]]] = []
    comprehensions: list[ast.expr] = []
    calls: list[ast.Call] = []
    returns: list[ast.Return] = []
    assignments: list[ast.Assign] = []
    annotated_assignments: list[ast.AnnAssign] = []
    for statement in node.body:
        for candidate, parent in _body_nodes(statement, node):
            if isinstance(candidate, ast.If):
                guards.append(candidate.test)
            elif isinstance(candidate, ast.Compare):
                comparisons.append(candidate)
            elif isinstance(candidate, ast.Attribute):
                operations = _attribute_operations(candidate, parent)
                if operations:
                    accesses.append(
                        (candidate.lineno, candidate.col_offset, candidate.attr, operations)
                    )
            elif isinstance(candidate, COMPREHENSION_NODES):
                comprehensions.append(candidate)
            elif isinstance(candidate, ast.Call):
                calls.append(candidate)
            elif isinstance(candidate, ast.Return):
                returns.append(candidate)
            elif isinstance(candidate, ast.Assign):
                assignments.append(candidate)
            elif isinstance(candidate, ast.AnnAssign):
                annotated_assignments.append(candidate)
    return {
        "if_guards": _bounded_decision_sites(guards),
        "comparisons": _bounded_decision_sites(comparisons, include_operators=True),
        "attribute_accesses": _bounded_attribute_sites(accesses),
        "comprehensions": _bounded_comprehension_sites(comprehensions),
        "call_sites": _bounded_call_sites(calls),
        "return_sites": _bounded_return_sites(returns),
        "assignment_sites": _bounded_assignment_sites(assignments),
        "annotated_assignment_sites": _bounded_annotated_assignment_sites(annotated_assignments),
    }


def _source_span(node: ast.expr | ast.stmt) -> dict[str, object]:
    return {
        "line": node.lineno,
        "column": node.col_offset,
        "end_line": node.end_lineno,
        "end_column": node.end_col_offset,
    }


def _expression_evidence(expression: ast.expr) -> dict[str, object]:
    text = ast.unparse(expression)
    return {
        "expression": text[:_EXPRESSION_CHARACTER_LIMIT],
        "expression_truncated": len(text) > _EXPRESSION_CHARACTER_LIMIT,
    }


def _optional_expression_evidence(expression: ast.expr | None) -> dict[str, object] | None:
    return _expression_evidence(expression) if expression is not None else None


def _bounded_annotation_sites(node: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, object]:
    annotations: list[tuple[ast.expr, dict[str, str]]] = []
    for parameter_kind, arguments in (
        ("positional_only", node.args.posonlyargs),
        ("positional_or_keyword", node.args.args),
        ("var_positional", [node.args.vararg] if node.args.vararg is not None else []),
        ("keyword_only", node.args.kwonlyargs),
        ("var_keyword", [node.args.kwarg] if node.args.kwarg is not None else []),
    ):
        for argument in arguments:
            if argument.annotation is not None:
                annotations.append(
                    (
                        argument.annotation,
                        {
                            "kind": "parameter",
                            "name": argument.arg,
                            "parameter_kind": parameter_kind,
                        },
                    )
                )
    if node.returns is not None:
        annotations.append((node.returns, {"kind": "return"}))
    annotations.sort(key=lambda item: (item[0].lineno, item[0].col_offset))
    return {
        "site_count": len(annotations),
        "truncated": len(annotations) > _ANNOTATION_SITE_LIMIT,
        "sites": [
            {**metadata, **_source_span(annotation), **_expression_evidence(annotation)}
            for annotation, metadata in annotations[:_ANNOTATION_SITE_LIMIT]
        ],
    }


def _call_argument(argument: ast.expr | ast.keyword) -> dict[str, object]:
    if isinstance(argument, ast.keyword):
        kind = "keyword" if argument.arg is not None else "keyword_unpack"
        result = {"kind": kind, **_expression_evidence(argument.value)}
        if argument.arg is not None:
            result["name"] = argument.arg
        return result
    if isinstance(argument, ast.Starred):
        return {"kind": "starred", **_expression_evidence(argument.value)}
    return {"kind": "positional", **_expression_evidence(argument)}


def _bounded_call_sites(calls: list[ast.Call]) -> dict[str, object]:
    calls.sort(key=lambda call: (call.lineno, call.col_offset))
    sites = []
    for call in calls[:_CALL_SITE_LIMIT]:
        arguments = sorted(
            [*call.args, *call.keywords],
            key=lambda argument: (argument.lineno, argument.col_offset),
        )
        sites.append(
            {
                **_source_span(call),
                "callee": _expression_evidence(call.func),
                "arguments": {
                    "argument_count": len(arguments),
                    "truncated": len(arguments) > _CALL_ARGUMENT_LIMIT,
                    "items": [
                        _call_argument(argument) for argument in arguments[:_CALL_ARGUMENT_LIMIT]
                    ],
                },
            }
        )
    return {"site_count": len(calls), "truncated": len(calls) > _CALL_SITE_LIMIT, "sites": sites}


def _bounded_assignment_sites(assignments: list[ast.Assign]) -> dict[str, object]:
    assignments.sort(key=lambda statement: (statement.lineno, statement.col_offset))
    return {
        "site_count": len(assignments),
        "truncated": len(assignments) > _ASSIGNMENT_SITE_LIMIT,
        "sites": [
            {
                **_source_span(statement),
                "targets": {
                    "target_count": len(statement.targets),
                    "truncated": len(statement.targets) > _ASSIGNMENT_TARGET_LIMIT,
                    "items": [
                        _expression_evidence(target)
                        for target in statement.targets[:_ASSIGNMENT_TARGET_LIMIT]
                    ],
                },
                "value": _expression_evidence(statement.value),
            }
            for statement in assignments[:_ASSIGNMENT_SITE_LIMIT]
        ],
    }


def _bounded_annotated_assignment_sites(assignments: list[ast.AnnAssign]) -> dict[str, object]:
    assignments.sort(key=lambda statement: (statement.lineno, statement.col_offset))
    return {
        "site_count": len(assignments),
        "truncated": len(assignments) > _ANNOTATED_ASSIGNMENT_SITE_LIMIT,
        "sites": [
            {
                **_source_span(statement),
                "simple_name": bool(statement.simple),
                "target": _expression_evidence(statement.target),
                "annotation": _expression_evidence(statement.annotation),
                "value": _optional_expression_evidence(statement.value),
            }
            for statement in assignments[:_ANNOTATED_ASSIGNMENT_SITE_LIMIT]
        ],
    }


def _bounded_return_sites(returns: list[ast.Return]) -> dict[str, object]:
    returns.sort(key=lambda statement: (statement.lineno, statement.col_offset))
    return {
        "site_count": len(returns),
        "truncated": len(returns) > _RETURN_SITE_LIMIT,
        "sites": [
            {
                **_source_span(statement),
                "value": _optional_expression_evidence(statement.value),
            }
            for statement in returns[:_RETURN_SITE_LIMIT]
        ],
    }


def _bounded_decision_sites(
    expressions: list[ast.expr], *, include_operators: bool = False
) -> dict[str, object]:
    expressions.sort(key=lambda expression: (expression.lineno, expression.col_offset))
    sites = []
    for expression in expressions[:_DECISION_SITE_LIMIT]:
        site = _source_span(expression)
        if include_operators and isinstance(expression, ast.Compare):
            site["operators"] = [_comparison_operator(operator) for operator in expression.ops]
        sites.append(site)
    return {
        "site_count": len(expressions),
        "truncated": len(expressions) > _DECISION_SITE_LIMIT,
        "sites": sites,
    }


def _attribute_operations(access: ast.Attribute, parent: ast.AST) -> list[str]:
    if isinstance(access.ctx, ast.Load):
        return ["read"]
    if isinstance(access.ctx, ast.Store):
        if isinstance(parent, ast.AugAssign) and parent.target is access:
            return ["read", "write"]
        return ["write"]
    return []


def _bounded_attribute_sites(
    accesses: list[tuple[int, int, str, list[str]]],
) -> dict[str, object]:
    accesses.sort()
    return {
        "site_count": len(accesses),
        "truncated": len(accesses) > _ATTRIBUTE_SITE_LIMIT,
        "sites": [
            {"attribute": attribute, "line": line, "column": column, "operations": operations}
            for line, column, attribute, operations in accesses[:_ATTRIBUTE_SITE_LIMIT]
        ],
    }


def _contains_result_condition(node: ast.AST) -> bool:
    if isinstance(node, COMPREHENSION_NODES | ast.Lambda):
        return False
    return isinstance(node, ast.IfExp) or any(
        _contains_result_condition(child) for child in ast.iter_child_nodes(node)
    )


def _bounded_comprehension_sites(expressions: list[ast.expr]) -> dict[str, object]:
    expressions.sort(key=lambda expression: (expression.lineno, expression.col_offset))
    sites = []
    for expression in expressions[:_COMPREHENSION_SITE_LIMIT]:
        result = (
            (expression.key, expression.value)
            if isinstance(expression, ast.DictComp)
            else (expression.elt,)
        )
        sites.append(
            {
                **_source_span(expression),
                "generator_count": len(expression.generators),
                "filter_count": sum(len(generator.ifs) for generator in expression.generators),
                "conditional_result": any(_contains_result_condition(part) for part in result),
                "nested_comprehension": any(
                    isinstance(candidate, COMPREHENSION_NODES) and candidate is not expression
                    for candidate, _ in _body_nodes(expression, expression)
                ),
            }
        )
    return {
        "site_count": len(expressions),
        "truncated": len(expressions) > _COMPREHENSION_SITE_LIMIT,
        "sites": sites,
    }


def _profile_matches(
    matches: list[CollectedFunction], warnings: list[dict[str, str]]
) -> dict[str, object]:
    if not matches:
        return {"match_status": "unavailable" if warnings else "not_found", "warnings": warnings}
    if len(matches) > 1:
        return {
            "match_status": "ambiguous",
            "match_count": len(matches),
            "warnings": warnings,
        }

    definition = matches[0]
    node = definition.node
    branches, cyclomatic, nesting = _function_metrics(node)
    density = _measure_annotations(node, definition.qualified_name, _parameter_annotations(node))
    return {
        "match_status": "found",
        "function": {
            "path": definition.path,
            "qualified_name": definition.qualified_name,
            "kind": definition.kind,
            "line": definition.line,
            "column": definition.column,
            "end_line": definition.end_line,
        },
        "complexity": {
            "branch_count": branches,
            "cyclomatic_count": cyclomatic,
            "max_nesting_depth": nesting,
            "line_count": definition.end_line - definition.line + 1,
        },
        "primitive_density": {
            "primitive_count": density.primitive_count,
            "specialized_count": density.specialized_count,
            "total_count": density.total_count,
            "primitive_ratio": density.primitive_ratio,
        },
        **_function_evidence(node),
        "annotation_sites": _bounded_annotation_sites(node),
        "structural_complexity": {
            "operands": _structural_measure(lambda: count_operands(node)),
            "operations": _structural_measure(lambda: count_operations(node)),
            "paths": _structural_measure(lambda: count_paths(node)),
        },
        "warnings": warnings,
    }
