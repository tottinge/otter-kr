"""Captured Python bytes, normalized text, parsing and source diagnostics."""

from __future__ import annotations

import ast
import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class SourceIdentity:
    path: str
    byte_count: int
    content_sha256: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class PythonSource:
    path: str
    content: bytes

    @classmethod
    def read(cls, path: Path, *, relative_path: str) -> PythonSource:
        """Capture bytes without imposing a caller's file-admission or error policy."""
        return cls(relative_path, path.read_bytes())

    def identity(self) -> SourceIdentity:
        return SourceIdentity(
            self.path, len(self.content), hashlib.sha256(self.content).hexdigest()
        )

    def parsed(self) -> ParsedPythonSource:
        """Retain text and AST together, propagating native decode/syntax errors."""
        text = self.content.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        return ParsedPythonSource(self, text, ast.parse(text, filename=self.path))

    def warning(self, error: UnicodeError | SyntaxError) -> dict[str, str]:
        """Serialize the common source warning contract; native errors remain available."""
        if isinstance(error, UnicodeError):
            return {
                "code": "unreadable_file",
                "path": self.path,
                "message": "File could not be decoded as UTF-8.",
            }
        return {
            "code": "invalid_python",
            "path": self.path,
            "message": (f"Syntax error at line {error.lineno}, column {error.offset}: {error.msg}"),
        }

    def parse(self, warnings: list[dict[str, str]]) -> ast.Module | None:
        try:
            return self.parsed().tree
        except (UnicodeError, SyntaxError) as error:
            warnings.append(self.warning(error))
        return None


@dataclass(frozen=True, slots=True)
class ParsedPythonSource:
    source: PythonSource
    text: str
    tree: ast.Module
