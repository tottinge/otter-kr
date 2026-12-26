"""Deterministic Python file inventory and parse-health evidence."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

from otter_kr.git_files import TrackedFileSource
from otter_kr.python_identity import module_name
from otter_kr.python_source import PythonSource
from otter_kr.python_sources import tracked_python_files


@dataclass(frozen=True, slots=True)
class PythonFileEvidence:
    path: str
    module: str
    module_kind: str
    bytes: int
    lines: int
    parse_status: str
    syntax_error: dict[str, int | str] | None = None

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        if self.syntax_error is None:
            del data["syntax_error"]
        return data


@dataclass(frozen=True, slots=True)
class PythonInventoryReport:
    language: str
    files: tuple[PythonFileEvidence, ...]
    warnings: tuple[dict[str, str], ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "language": self.language,
            "files": [file_evidence.to_dict() for file_evidence in self.files],
            "warnings": list(self.warnings),
        }


def _module_kind(relative_path: Path) -> str:
    if relative_path.name == "__init__.py":
        return "package"
    if relative_path.name.startswith("test_") or "tests" in relative_path.parts:
        return "test"
    return "module"


def _line_count(content: bytes) -> int:
    if not content:
        return 0
    return content.count(b"\n") + int(not content.endswith(b"\n"))


def _file_evidence(
    relative: Path,
    content: bytes,
    parse_status: str,
    syntax_error: dict[str, int | str] | None = None,
    *,
    readable: bool = True,
) -> PythonFileEvidence:
    return PythonFileEvidence(
        path=relative.as_posix(),
        module=module_name(relative),
        module_kind=_module_kind(relative),
        bytes=len(content) if readable else 0,
        lines=_line_count(content) if readable else 0,
        parse_status=parse_status,
        syntax_error=syntax_error,
    )


def inventory_python(
    repository: Path, file_source: TrackedFileSource | None = None
) -> PythonInventoryReport:
    """Inventory Python files without importing or executing repository code."""
    repository = repository.resolve()
    if not repository.is_dir():
        raise ValueError(f"Repository is not a directory: {repository}")

    files: list[PythonFileEvidence] = []
    warnings: list[dict[str, str]] = []
    candidates = tracked_python_files(repository, file_source)
    for path in candidates:
        relative = path.relative_to(repository)
        relative_path = relative.as_posix()
        try:
            captured = PythonSource.read(path, relative_path=relative_path)
            content = captured.content
        except OSError as error:
            files.append(_file_evidence(relative, b"", "unreadable", readable=False))
            warnings.append(
                {"code": "unreadable_file", "path": relative_path, "message": str(error)}
            )
            continue

        try:
            captured.parsed()
        except UnicodeError as error:
            files.append(_file_evidence(relative, content, "unreadable"))
            warnings.append(captured.warning(error))
            continue
        except SyntaxError as error:
            syntax_error = {
                "line": error.lineno or 0,
                "column": error.offset or 0,
                "message": error.msg,
            }
            files.append(_file_evidence(relative, content, "syntax_error", syntax_error))
            warnings.append(captured.warning(error))
            continue

        files.append(_file_evidence(relative, content, "ok"))

    return PythonInventoryReport(language="python", files=tuple(files), warnings=tuple(warnings))
