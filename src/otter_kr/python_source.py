"""Captured Python bytes and their source identity and parse diagnostics."""

import ast
import hashlib
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PythonSource:
    path: str
    content: bytes

    def identity(self) -> dict[str, object]:
        return {
            "path": self.path,
            "byte_count": len(self.content),
            "content_sha256": hashlib.sha256(self.content).hexdigest(),
        }

    def parse(self, warnings: list[dict[str, str]]) -> ast.Module | None:
        try:
            return ast.parse(self.content.decode("utf-8"), filename=self.path)
        except UnicodeError:
            warnings.append(
                {
                    "code": "unreadable_file",
                    "path": self.path,
                    "message": "File could not be decoded as UTF-8.",
                }
            )
        except SyntaxError as error:
            warnings.append(
                {
                    "code": "invalid_python",
                    "path": self.path,
                    "message": (
                        f"Syntax error at line {error.lineno}, column {error.offset}: {error.msg}"
                    ),
                }
            )
        return None
