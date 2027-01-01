"""Bounded syntax joining explicit import aliases to direct-name call candidates."""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path

from otter_kr.python_sources import collect_tracked_python_sources, is_repository_python_path

_SITE_LIMIT = 16


@dataclass(frozen=True, slots=True)
class ImportedCallQuery:
    module: str
    name: str
    paths: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "paths", tuple(self.paths))
        if not all(part.isidentifier() for part in self.module.split(".")):
            raise ValueError("module must be a dot-separated Python identifier.")
        if not self.name.isidentifier():
            raise ValueError("name must be a Python identifier.")
        if not 1 <= len(self.paths) <= 16 or len(set(self.paths)) != len(self.paths):
            raise ValueError("paths must contain 1 to 16 distinct Python files.")
        for value in self.paths:
            if not is_repository_python_path(value):
                raise ValueError("paths must contain normalized repository-relative Python files.")


def _position(node: ast.AST) -> dict[str, int]:
    return {"line": node.lineno, "column": node.col_offset}


def _bounded(sites: list[dict]) -> dict[str, object]:
    ordered = sorted(sites, key=lambda site: (site["line"], site["column"]))
    return {
        "site_count": len(ordered),
        "truncated": len(ordered) > _SITE_LIMIT,
        "sites": ordered[:_SITE_LIMIT],
    }


@dataclass(frozen=True, slots=True)
class _DefinitionSite:
    kind: str
    qualified_name: str
    line: int
    column: int

    @classmethod
    def within(
        cls,
        node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef,
        parent: _DefinitionSite | None,
    ) -> _DefinitionSite:
        name = f"{parent.qualified_name}.{node.name}" if parent else node.name
        return cls(
            "class" if isinstance(node, ast.ClassDef) else "function",
            name,
            node.lineno,
            node.col_offset,
        )

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class _CandidateCollector(ast.NodeVisitor):
    def __init__(self, aliases: set[str], selected_imports: set[ast.alias]) -> None:
        self.aliases = aliases
        self.selected_imports = selected_imports
        self.definitions: list[_DefinitionSite] = []
        self.calls: list[dict] = []
        self.bindings: list[dict] = []
        self.gaps: list[dict] = []

    def _enclosing_definition(self) -> dict[str, object] | None:
        return self.definitions[-1].to_dict() if self.definitions else None

    def _gap(self, node: ast.AST, reason: str = "body_scope_not_analyzed") -> None:
        if any(isinstance(item, ast.Name) and item.id in self.aliases for item in ast.walk(node)):
            self.gaps.append(
                {
                    "kind": type(node).__name__,
                    "reason": reason,
                    **_position(node),
                    "enclosing_definition": self._enclosing_definition(),
                }
            )

    visit_Lambda = _gap
    visit_ListComp = _gap
    visit_SetComp = _gap
    visit_DictComp = _gap
    visit_GeneratorExp = _gap

    def _binding(self, kind: str, node: ast.AST, name: str | None, **facts) -> None:
        if name in self.aliases:
            self.bindings.append(
                {
                    "kind": kind,
                    "local_name": name,
                    **_position(node),
                    "enclosing_definition": self._enclosing_definition(),
                    **facts,
                }
            )

    def visit_FunctionDef(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef
    ) -> None:
        definition = _DefinitionSite.within(
            node, self.definitions[-1] if self.definitions else None
        )
        self._binding(definition.kind + "_definition", node, node.name)
        self.definitions.append(definition)
        if not isinstance(node, ast.ClassDef):
            arguments = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
            arguments.extend(arg for arg in (node.args.vararg, node.args.kwarg) if arg is not None)
            for argument in arguments:
                self._binding("parameter", argument, argument.arg)
            headers = [
                *node.decorator_list,
                *node.args.defaults,
                *[value for value in node.args.kw_defaults if value is not None],
                *[argument.annotation for argument in arguments if argument.annotation is not None],
            ]
            if node.returns is not None:
                headers.append(node.returns)
            for header in headers:
                self._gap(header, "signature_not_analyzed")
        else:
            for header in [
                *node.decorator_list,
                *node.bases,
                *[item.value for item in node.keywords],
            ]:
                self._gap(header, "class_header_not_analyzed")
        for statement in node.body:
            self.visit(statement)
        self.definitions.pop()

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Store | ast.Del):
            self._binding("store" if isinstance(node.ctx, ast.Store) else "delete", node, node.id)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        for alias in node.names:
            if alias not in self.selected_imports:
                self._binding(
                    "import_from",
                    alias,
                    alias.asname or alias.name,
                    module=node.module,
                    relative_level=node.level,
                    imported_name=alias.name,
                )

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._binding(
                "import", alias, alias.asname or alias.name.split(".")[0], module=alias.name
            )

    def visit_Global(self, node: ast.Global | ast.Nonlocal) -> None:
        for name in node.names:
            self._binding("global" if isinstance(node, ast.Global) else "nonlocal", node, name)

    visit_Nonlocal = visit_Global

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self._binding("exception_target", node, node.name)
        self.generic_visit(node)

    def visit_MatchAs(self, node: ast.MatchAs | ast.MatchStar) -> None:
        self._binding("pattern_target", node, node.name)
        self.generic_visit(node)

    visit_MatchStar = visit_MatchAs

    def visit_MatchMapping(self, node: ast.MatchMapping) -> None:
        self._binding("pattern_target", node, node.rest)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name) and node.func.id in self.aliases:
            self.calls.append(
                {
                    "local_name": node.func.id,
                    **_position(node),
                    "enclosing_definition": self._enclosing_definition(),
                }
            )
        self.generic_visit(node)


def _file_evidence(tree: ast.Module, query: ImportedCallQuery) -> dict[str, object]:
    selected_imports = [
        alias
        for statement in tree.body
        if isinstance(statement, ast.ImportFrom)
        and statement.level == 0
        and statement.module == query.module
        for alias in statement.names
        if alias.name == query.name
    ]
    imports = [
        {"local_name": alias.asname or alias.name, **_position(alias)} for alias in selected_imports
    ]
    collector = _CandidateCollector({site["local_name"] for site in imports}, set(selected_imports))
    collector.visit(tree)
    return {
        "status": "parsed",
        "matching_imports": _bounded(imports),
        "call_candidates": _bounded(collector.calls),
        "binding_sites": _bounded(collector.bindings),
        "scope_gaps": _bounded(collector.gaps),
    }


def find_imported_call_sites(repository: Path, query: ImportedCallQuery) -> dict[str, object]:
    warnings: list[dict[str, str]] = []
    parsed = {
        source.path: {"source": source.identity(), **_file_evidence(tree, query)}
        for source in collect_tracked_python_sources(
            repository, None, warnings, target_paths=set(query.paths)
        )
        if (tree := source.parse(warnings)) is not None
    }
    return {
        "report_version": "1",
        "language": "python",
        "limitations": [
            "absolute_module_body_from_imports_only",
            "direct_name_calls_only",
            "signatures_lambdas_comprehensions_not_analyzed",
            "syntactic_enclosures_not_resolved_namespaces",
            "no_name_lookup_or_runtime_target_resolution",
            "absence_is_not_proof_of_no_callers",
        ],
        "coverage": {"requested_files": len(query.paths), "parsed_files": len(parsed)},
        "files": [
            {"path": path, **parsed.get(path, {"status": "not_parsed"})} for path in query.paths
        ],
        "warnings": sorted(warnings, key=lambda warning: (warning["path"], warning["code"])),
    }
