"""Shared lexical scope and enclosing-guard context for Python evidence visitors."""

import ast
from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class GuardContext:
    path: str
    kind: str
    line: int
    column: int
    expression: str
    branch: str
    depth: int

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class GuardedScopeVisitor(ast.NodeVisitor):
    def __init__(self, path: str, source: str) -> None:
        self.path = path
        self.source = source
        self.scopes: list[str] = []
        self.guards: list[GuardContext] = []

    def _visit_scope(self, node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self.scopes.append(node.name)
        self.generic_visit(node)
        self.scopes.pop()

    visit_ClassDef = _visit_scope
    visit_FunctionDef = _visit_scope
    visit_AsyncFunctionDef = _visit_scope

    def visit_If(self, node: ast.If) -> None:
        self.visit(node.test)
        self._visit_guarded(node.test, node.body, "body", "if")
        self._visit_guarded(node.test, node.orelse, "else", "if")

    def visit_While(self, node: ast.While) -> None:
        self.visit(node.test)
        self._visit_guarded(node.test, node.body, "body", "while")
        self._visit_statements(node.orelse)

    def _visit_guarded(
        self, test: ast.AST, statements: list[ast.stmt], branch: str, kind: str
    ) -> None:
        guard = GuardContext(
            self.path,
            kind,
            test.lineno,
            test.col_offset,
            ast.get_source_segment(self.source, test) or "",
            branch,
            len(self.guards) + 1,
        )
        self.guards.append(guard)
        self._visit_statements(statements)
        self.guards.pop()

    def _visit_statements(self, statements: list[ast.stmt]) -> None:
        for statement in statements:
            self.visit(statement)
