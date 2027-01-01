"""Bounded syntax joining explicit import aliases to direct-name call candidates."""

from __future__ import annotations

import ast
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from types import MappingProxyType
from typing import ClassVar

from otter_kr.python_source import SourceIdentity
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


@dataclass(frozen=True, slots=True)
class MatchingImportSite:
    local_name: str
    line: int
    column: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class CallCandidate:
    local_name: str
    line: int
    column: int
    enclosing_definition: _DefinitionSite | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ModuleImportOrigin:
    module: str


@dataclass(frozen=True, slots=True)
class FromImportOrigin:
    module: str | None
    relative_level: int
    imported_name: str


@dataclass(frozen=True, slots=True)
class BindingSite:
    kind: str
    local_name: str
    line: int
    column: int
    enclosing_definition: _DefinitionSite | None
    import_origin: ModuleImportOrigin | FromImportOrigin | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "local_name": self.local_name,
            "line": self.line,
            "column": self.column,
            "enclosing_definition": (
                asdict(self.enclosing_definition) if self.enclosing_definition else None
            ),
            **(asdict(self.import_origin) if self.import_origin else {}),
        }


@dataclass(frozen=True, slots=True)
class ScopeGap:
    kind: str
    reason: str
    line: int
    column: int
    enclosing_definition: _DefinitionSite | None

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ObservationSites[Site: MatchingImportSite | CallCandidate | BindingSite | ScopeGap]:
    site_count: int
    sites: tuple[Site, ...]

    @classmethod
    def bounded(cls, sites: list[Site]) -> ObservationSites[Site]:
        ordered = sorted(sites, key=lambda site: (site.line, site.column))
        return cls(len(ordered), tuple(ordered[:_SITE_LIMIT]))

    @property
    def truncated(self) -> bool:
        return self.site_count > len(self.sites)

    def to_dict(self) -> dict[str, object]:
        return {
            "site_count": self.site_count,
            "truncated": self.truncated,
            "sites": [site.to_dict() for site in self.sites],
        }


@dataclass(frozen=True, slots=True)
class ParsedFileCallEvidence:
    source_identity: SourceIdentity
    matching_imports: ObservationSites[MatchingImportSite]
    call_candidates: ObservationSites[CallCandidate]
    binding_sites: ObservationSites[BindingSite]
    scope_gaps: ObservationSites[ScopeGap]

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.source_identity.path,
            "status": "parsed",
            "source": self.source_identity.to_dict(),
            "matching_imports": self.matching_imports.to_dict(),
            "call_candidates": self.call_candidates.to_dict(),
            "binding_sites": self.binding_sites.to_dict(),
            "scope_gaps": self.scope_gaps.to_dict(),
        }


@dataclass(frozen=True, slots=True)
class UnparsedFileCallEvidence:
    path: str

    def to_dict(self) -> dict[str, object]:
        return {"path": self.path, "status": "not_parsed"}


@dataclass(frozen=True, slots=True)
class ImportedCallReport:
    files: Mapping[str, ParsedFileCallEvidence | UnparsedFileCallEvidence]
    warnings: tuple[dict[str, str], ...]
    limitations: ClassVar[tuple[str, ...]] = (
        "absolute_module_body_from_imports_only",
        "direct_name_calls_only",
        "signatures_lambdas_comprehensions_not_analyzed",
        "syntactic_enclosures_not_resolved_namespaces",
        "no_name_lookup_or_runtime_target_resolution",
        "absence_is_not_proof_of_no_callers",
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "files", MappingProxyType(dict(self.files)))

    @property
    def requested_files(self) -> int:
        return len(self.files)

    @property
    def parsed_files(self) -> int:
        return sum(isinstance(evidence, ParsedFileCallEvidence) for evidence in self.files.values())

    def to_dict(self) -> dict[str, object]:
        return {
            "report_version": "1",
            "language": "python",
            "limitations": list(self.limitations),
            "coverage": {
                "requested_files": self.requested_files,
                "parsed_files": self.parsed_files,
            },
            "files": [evidence.to_dict() for evidence in self.files.values()],
            "warnings": list(self.warnings),
        }


class _CandidateCollector(ast.NodeVisitor):
    def __init__(self, aliases: set[str], selected_imports: set[ast.alias]) -> None:
        self.aliases = aliases
        self.selected_imports = selected_imports
        self.definitions: list[_DefinitionSite] = []
        self.calls: list[CallCandidate] = []
        self.bindings: list[BindingSite] = []
        self.gaps: list[ScopeGap] = []

    def _enclosing_definition(self) -> _DefinitionSite | None:
        return self.definitions[-1] if self.definitions else None

    def _gap(self, node: ast.AST, reason: str = "body_scope_not_analyzed") -> None:
        if any(isinstance(item, ast.Name) and item.id in self.aliases for item in ast.walk(node)):
            self.gaps.append(
                ScopeGap(
                    type(node).__name__,
                    reason,
                    node.lineno,
                    node.col_offset,
                    self._enclosing_definition(),
                )
            )

    visit_Lambda = _gap
    visit_ListComp = _gap
    visit_SetComp = _gap
    visit_DictComp = _gap
    visit_GeneratorExp = _gap

    def _binding(
        self,
        kind: str,
        node: ast.AST,
        name: str | None,
        import_origin: ModuleImportOrigin | FromImportOrigin | None = None,
    ) -> None:
        if name in self.aliases:
            self.bindings.append(
                BindingSite(
                    kind,
                    name,
                    node.lineno,
                    node.col_offset,
                    self._enclosing_definition(),
                    import_origin,
                )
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
                    FromImportOrigin(node.module, node.level, alias.name),
                )

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._binding(
                "import",
                alias,
                alias.asname or alias.name.split(".")[0],
                ModuleImportOrigin(alias.name),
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
                CallCandidate(
                    node.func.id, node.lineno, node.col_offset, self._enclosing_definition()
                )
            )
        self.generic_visit(node)


def _file_evidence(
    tree: ast.Module, query: ImportedCallQuery, source_identity: SourceIdentity
) -> ParsedFileCallEvidence:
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
        MatchingImportSite(alias.asname or alias.name, alias.lineno, alias.col_offset)
        for alias in selected_imports
    ]
    collector = _CandidateCollector({site.local_name for site in imports}, set(selected_imports))
    collector.visit(tree)
    return ParsedFileCallEvidence(
        source_identity,
        ObservationSites.bounded(imports),
        ObservationSites.bounded(collector.calls),
        ObservationSites.bounded(collector.bindings),
        ObservationSites.bounded(collector.gaps),
    )


def find_imported_call_sites(repository: Path, query: ImportedCallQuery) -> ImportedCallReport:
    warnings: list[dict[str, str]] = []
    parsed = {
        source.path: _file_evidence(tree, query, source.identity())
        for source in collect_tracked_python_sources(
            repository, None, warnings, target_paths=set(query.paths)
        )
        if (tree := source.parse(warnings)) is not None
    }
    return ImportedCallReport(
        {path: parsed.get(path, UnparsedFileCallEvidence(path)) for path in query.paths},
        tuple(sorted(warnings, key=lambda warning: (warning["path"], warning["code"]))),
    )
