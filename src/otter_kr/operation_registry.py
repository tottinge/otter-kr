"""Admission registry for directly dispatched evidence operations."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import InitVar, dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Protocol

from otter_kr.repository_command import RepositoryCommand, reject_repository_error


class InvalidOperationQuery(ValueError):
    """A query failed the admitted operation's shape or bounds contract."""


@dataclass(frozen=True, slots=True)
class HistoryBounds:
    """Admitted positive history bounds; operation supplies construction error context."""

    since_unix_time: int
    limit: int
    operation: InitVar[str]

    def __post_init__(self, operation: str) -> None:
        if self.since_unix_time is None or self.since_unix_time <= 0:
            raise InvalidOperationQuery(f"A positive since_unix_time is required for {operation}.")
        if self.limit is None or self.limit <= 0:
            raise InvalidOperationQuery(f"A positive limit is required for {operation}.")

    def arguments(self) -> dict[str, int]:
        return {"since_unix_time": self.since_unix_time, "limit": self.limit}


def _is_repository_relative_file_path(path: str) -> bool:
    """Apply request-file lexical admission without changing the supplied spelling."""
    return (
        bool(path) and not path.startswith("/") and "\\" not in path and ".." not in path.split("/")
    )


@dataclass(frozen=True, slots=True)
class ResearchRequest:
    """The complete, transport-independent input to one research operation."""

    repository_root: str
    operation: str
    term: str | None = None
    terms: tuple[str, ...] | None = None
    since_unix_time: int | None = None
    limit: int | None = None
    left_path: str | None = None
    right_path: str | None = None
    path: str | None = None
    lines: tuple[int, ...] | None = None
    paths: tuple[str, ...] | None = None
    detail: str | None = None

    @classmethod
    def create(
        cls,
        repository_root: str,
        operation: str,
        *,
        term: str | None = None,
        terms: list[str] | tuple[str, ...] | None = None,
        since_unix_time: int | None = None,
        limit: int | None = None,
        left_path: str | None = None,
        right_path: str | None = None,
        path: str | None = None,
        lines: list[int] | tuple[int, ...] | None = None,
        paths: list[str] | tuple[str, ...] | None = None,
        detail: str | None = None,
    ) -> ResearchRequest:
        """Normalize MCP tool arguments before operation-specific admission."""
        return cls(
            repository_root=repository_root,
            operation=operation,
            term=term,
            terms=tuple(terms) if terms is not None else None,
            since_unix_time=since_unix_time,
            limit=limit,
            left_path=left_path,
            right_path=right_path,
            path=path,
            lines=tuple(lines) if lines is not None else None,
            paths=tuple(paths) if paths is not None else None,
            detail=detail,
        )

    def validation_query(self) -> dict[str, object]:
        """Project compatibility fields retained on admission and validation failures."""
        return {
            name: value
            for name, value in (
                ("term", self.term),
                ("since_unix_time", self.since_unix_time),
                ("limit", self.limit),
                ("left_path", self.left_path),
                ("right_path", self.right_path),
                ("detail", self.detail),
            )
            if value is not None
        }


@dataclass(frozen=True, slots=True)
class OperationContext:
    """Shared execution services supplied to every admitted operation."""

    run: Callable[..., object]
    query_run: Callable[..., object]
    bounded: Callable[..., object]
    reject: Callable[..., object]
    unimplemented: Callable[..., object]


@dataclass(frozen=True, slots=True)
class BoundedPairQuery:
    left_path: str
    right_path: str
    bounds: HistoryBounds

    @classmethod
    def create(
        cls,
        left_path: str | None,
        right_path: str | None,
        since_unix_time: int | None,
        limit: int | None,
    ) -> BoundedPairQuery:
        if left_path is None or right_path is None:
            raise InvalidOperationQuery(
                "left_path and right_path are required for git.cochange.pair."
            )
        if left_path == right_path:
            raise InvalidOperationQuery("left_path and right_path must be different files.")
        if not all(_is_repository_relative_file_path(path) for path in (left_path, right_path)):
            raise InvalidOperationQuery("file paths must be repository-relative.")
        return cls(
            left_path,
            right_path,
            HistoryBounds(since_unix_time, limit, operation="git.cochange.pair"),
        )


@dataclass(frozen=True, slots=True)
class BoundedPathQuery:
    path: str
    bounds: HistoryBounds

    @classmethod
    def create(
        cls,
        path: str | None,
        since_unix_time: int | None,
        limit: int | None,
        *,
        operation: str,
        term_message: str,
        path_message: str,
    ) -> BoundedPathQuery:
        if path is None:
            raise InvalidOperationQuery(term_message)
        if not _is_repository_relative_file_path(path):
            raise InvalidOperationQuery(path_message)
        return cls(path, HistoryBounds(since_unix_time, limit, operation=operation))


@dataclass(frozen=True, slots=True)
class LineOriginsQuery:
    revision: str
    path: str
    lines: tuple[int, ...]

    @classmethod
    def create(
        cls, revision: str | None, path: str | None, lines: list[int] | None
    ) -> LineOriginsQuery:
        if revision is None or path is None or not lines:
            raise InvalidOperationQuery(
                "term, path, and at least one line are required for git.line_origins."
            )
        return cls(revision, path, tuple(lines))


@dataclass(frozen=True, slots=True)
class VariableClusterQuery:
    terms: tuple[str, ...]
    since_unix_time: int | None
    limit: int | None

    @classmethod
    def create(
        cls,
        terms: list[str] | tuple[str, ...] | None,
        since_unix_time: int | None,
        limit: int | None,
    ) -> VariableClusterQuery:
        if (
            not isinstance(terms, list | tuple)
            or not 2 <= len(terms) <= 8
            or any(not isinstance(name, str) or not name.isidentifier() for name in terms)
            or len(set(terms)) != len(terms)
        ):
            raise InvalidOperationQuery("terms must contain 2 to 8 distinct Python identifiers.")
        return cls(tuple(terms), since_unix_time, limit)


@dataclass(frozen=True, slots=True)
class VariableOccurrenceQuery:
    term: str

    @classmethod
    def create(cls, term: str | None) -> VariableOccurrenceQuery:
        if term is None:
            raise InvalidOperationQuery("A term is required for python.variable_cluster.")
        return cls(term)


@dataclass(frozen=True, slots=True)
class LifecycleQuery:
    carrier: str
    since_unix_time: int | None
    limit: int | None

    @classmethod
    def create(
        cls, carrier: str | None, since_unix_time: int | None, limit: int | None
    ) -> LifecycleQuery:
        if carrier is None:
            raise InvalidOperationQuery("A carrier name is required for python.object_lifecycle.")
        return cls(carrier, since_unix_time, limit)


@dataclass(frozen=True, slots=True)
class CarrierGuardsQuery:
    carrier: str
    paths: tuple[str, ...] | None

    @classmethod
    def create(cls, carrier: str | None, path: str | None) -> CarrierGuardsQuery:
        if carrier is None:
            raise InvalidOperationQuery("A carrier name is required for python.carrier_guards.")
        if path is None:
            return cls(carrier, None)
        text = path.strip()
        candidate = Path(text)
        if not text or candidate.is_absolute() or ".." in candidate.parts:
            raise InvalidOperationQuery("path must be a repository-relative path without '..'.")
        return cls(carrier, (candidate.as_posix(),))


@dataclass(frozen=True, slots=True)
class OperationSpec:
    analyzer: object
    requires_term: bool = False
    term_message: str | None = None
    value_error_policy: Callable[[ValueError], ValueError] = reject_repository_error
    echo_unused_query_fields: bool = True
    repository_factory: Callable[[Path], object] = Path

    def execute(self, request: ResearchRequest, context: OperationContext) -> object:
        """Admit a simple operation, then prepare its complete execution contract."""
        if self.requires_term and request.term is None:
            query = request.validation_query() if self.echo_unused_query_fields else {}
            return context.reject(
                request.operation,
                request.repository_root,
                self.term_message or "A term is required.",
                **query,
            )
        args = (request.term,) if self.requires_term else ()
        command = RepositoryCommand.prepare(
            request.repository_root,
            self.analyzer,
            *args,
            repository_factory=self.repository_factory,
            value_error_policy=self.value_error_policy,
        )
        metadata = {"term": request.term if self.requires_term else None}
        if self.echo_unused_query_fields:
            return context.query_run(command, **metadata)
        return context.run(request.operation, command, **metadata)


@dataclass(frozen=True, slots=True)
class CompactDuplicateOperationSpec:
    analyzer: object

    def execute(self, request: ResearchRequest, context: OperationContext) -> object:
        if request.detail not in {None, "compact"}:
            return context.reject(
                request.operation,
                request.repository_root,
                "detail must be 'compact' for python.duplicates.compact.",
                detail=request.detail,
            )
        return context.run(
            request.operation,
            RepositoryCommand.prepare(request.repository_root, self.analyzer),
            query_detail=request.detail,
        )


@dataclass(frozen=True, slots=True)
class BoundedTermOperationSpec:
    analyzer: Callable[..., object]
    term_message: str

    def execute(
        self,
        request: ResearchRequest,
        context: OperationContext,
    ) -> object:
        """Run this bounded term operation through shared query handling."""
        if request.term is None:
            return context.reject(request.operation, request.repository_root, self.term_message)
        return context.bounded(
            request.operation,
            RepositoryCommand.prepare(
                request.repository_root,
                self.analyzer,
                request.term,
                since_unix_time=request.since_unix_time,
                limit=request.limit,
            ),
            term=request.term,
            since_unix_time=request.since_unix_time,
            limit=request.limit,
        )


@dataclass(frozen=True, slots=True)
class BoundedOperationSpec:
    analyzer: object

    def execute(self, request: ResearchRequest, context: OperationContext) -> object:
        """Run this bounded operation through the shared envelope boundary."""
        return context.bounded(
            request.operation,
            RepositoryCommand.prepare(
                request.repository_root,
                self.analyzer,
                since_unix_time=request.since_unix_time,
                limit=request.limit,
            ),
            since_unix_time=request.since_unix_time,
            limit=request.limit,
        )


@dataclass(frozen=True, slots=True)
class ReviewPacketFilesOperationSpec:
    analyzer: object
    max_paths: int = 8

    def execute(self, request: ResearchRequest, context: OperationContext) -> object:
        paths = request.paths
        if not paths or len(paths) > self.max_paths:
            return context.reject(
                request.operation,
                request.repository_root,
                f"paths must contain 1 to {self.max_paths} repository-relative files.",
            )
        if not all(_is_repository_relative_file_path(path) for path in paths):
            return context.reject(
                request.operation,
                request.repository_root,
                "paths must be repository-relative without '..'.",
            )
        return context.bounded(
            request.operation,
            RepositoryCommand.prepare(
                request.repository_root,
                self.analyzer,
                paths=paths,
                since_unix_time=request.since_unix_time,
                limit=request.limit,
            ),
            since_unix_time=request.since_unix_time,
            limit=request.limit,
        )


@dataclass(frozen=True, slots=True)
class BoundedPathOperationSpec:
    analyzer: Callable[..., object]
    term_message: str
    path_message: str

    def execute(
        self,
        request: ResearchRequest,
        context: OperationContext,
    ) -> object:
        """Admit and run a bounded repository-relative path query."""
        try:
            query = BoundedPathQuery.create(
                request.term,
                request.since_unix_time,
                request.limit,
                operation=request.operation,
                term_message=self.term_message,
                path_message=self.path_message,
            )
        except ValueError as error:
            return context.reject(
                request.operation,
                request.repository_root,
                str(error),
                term=request.term,
                since_unix_time=request.since_unix_time,
                limit=request.limit,
            )
        arguments = query.bounds.arguments()
        return context.run(
            request.operation,
            RepositoryCommand.prepare(
                request.repository_root,
                self.analyzer,
                query.path,
                **arguments,
            ),
            term=query.path,
            **arguments,
        )


@dataclass(frozen=True, slots=True)
class BoundedPairOperationSpec:
    analyzer: Callable[..., object]

    def execute(
        self,
        request: ResearchRequest,
        context: OperationContext,
    ) -> object:
        """Admit and run a bounded pair-of-paths query."""
        try:
            query = BoundedPairQuery.create(
                request.left_path,
                request.right_path,
                request.since_unix_time,
                request.limit,
            )
        except ValueError as error:
            return context.reject(
                request.operation,
                request.repository_root,
                str(error),
                since_unix_time=request.since_unix_time,
                limit=request.limit,
                left_path=request.left_path,
                right_path=request.right_path,
            )
        arguments = query.bounds.arguments()
        return context.run(
            request.operation,
            RepositoryCommand.prepare(
                request.repository_root,
                self.analyzer,
                left_path=query.left_path,
                right_path=query.right_path,
                **arguments,
            ),
            **arguments,
            left_path=query.left_path,
            right_path=query.right_path,
        )


@dataclass(frozen=True, slots=True)
class LineOriginsOperationSpec:
    analyzer: object

    def execute(
        self,
        request: ResearchRequest,
        context: OperationContext,
    ) -> object:
        """Admit and run a line-origins query object."""
        try:
            query = LineOriginsQuery.create(request.term, request.path, list(request.lines or ()))
        except ValueError as error:
            return context.reject(
                request.operation, request.repository_root, str(error), term=request.term
            )
        return context.run(
            request.operation,
            RepositoryCommand.prepare(request.repository_root, self.analyzer, query),
            term=query.revision,
        )


@dataclass(frozen=True, slots=True)
class VariableClusterOperationSpec:
    cluster_analyzer: Callable[..., object]
    occurrence_analyzer: object

    def _execute_occurrence(
        self,
        request: ResearchRequest,
        context: OperationContext,
    ) -> object:
        try:
            query = VariableOccurrenceQuery.create(request.term)
        except ValueError as error:
            return context.reject(
                request.operation, request.repository_root, str(error), term=request.term
            )
        return context.run(
            request.operation,
            RepositoryCommand.prepare(
                request.repository_root, self.occurrence_analyzer, query.term
            ),
            term=query.term,
        )

    def _execute_cluster(
        self,
        request: ResearchRequest,
        context: OperationContext,
    ) -> object:
        try:
            query = VariableClusterQuery.create(
                request.terms,
                request.since_unix_time,
                request.limit,
            )
        except ValueError as error:
            return context.reject(
                request.operation, request.repository_root, str(error), terms=request.terms
            )
        return context.run(
            request.operation,
            RepositoryCommand.prepare(
                request.repository_root,
                self.cluster_analyzer,
                names=query.terms,
                since_unix_time=query.since_unix_time,
                limit=query.limit,
            ),
            terms=query.terms,
            since_unix_time=query.since_unix_time,
            limit=query.limit,
        )

    def execute(
        self,
        request: ResearchRequest,
        context: OperationContext,
    ) -> object:
        """Admit either a multi-term cluster or a single occurrence query."""
        if request.terms is not None and request.term is not None:
            return context.reject(
                request.operation,
                request.repository_root,
                "term and terms are mutually exclusive.",
                terms=request.terms,
                term=request.term,
            )
        if request.terms is None and request.term is None:
            return context.unimplemented(request.operation, request.repository_root)
        if request.term is not None:
            return self._execute_occurrence(request, context)
        return self._execute_cluster(request, context)


@dataclass(frozen=True, slots=True)
class LifecycleOperationSpec:
    analyzer: Callable[..., object]

    def execute(
        self,
        request: ResearchRequest,
        context: OperationContext,
    ) -> object:
        """Admit and run bounded or unbounded lifecycle evidence."""
        try:
            query = LifecycleQuery.create(
                request.term,
                request.since_unix_time,
                request.limit,
            )
        except ValueError as error:
            return context.reject(
                request.operation, request.repository_root, str(error), term=request.term
            )
        if query.since_unix_time is not None or query.limit is not None:
            return context.bounded(
                request.operation,
                RepositoryCommand.prepare(
                    request.repository_root,
                    self.analyzer,
                    query.carrier,
                    since_unix_time=query.since_unix_time,
                    limit=query.limit,
                ),
                term=query.carrier,
                since_unix_time=query.since_unix_time,
                limit=query.limit,
            )
        return context.run(
            request.operation,
            RepositoryCommand.prepare(request.repository_root, self.analyzer, query.carrier),
            term=query.carrier,
        )


@dataclass(frozen=True, slots=True)
class CarrierGuardsOperationSpec:
    analyzer: object

    def execute(
        self,
        request: ResearchRequest,
        context: OperationContext,
    ) -> object:
        """Admit and run carrier guard evidence with its optional path scope."""
        try:
            query = CarrierGuardsQuery.create(request.term, request.path)
        except ValueError as error:
            return context.reject(
                request.operation, request.repository_root, str(error), term=request.term
            )
        return context.run(
            request.operation,
            RepositoryCommand.prepare(
                request.repository_root, self.analyzer, query.carrier, paths=query.paths
            ),
            term=query.carrier,
        )


class RegisteredOperation(Protocol):
    def execute(self, request: ResearchRequest, context: OperationContext) -> object: ...


class OperationRegistry:
    """Immutable lookup boundary for admitted operations."""

    def __init__(
        self,
        specifications: Mapping[str, RegisteredOperation],
        *additional: Mapping[str, RegisteredOperation],
    ) -> None:
        combined = dict(specifications)
        for registrations in additional:
            duplicates = combined.keys() & registrations.keys()
            if duplicates:
                raise ValueError(
                    f"Duplicate operation registrations: {', '.join(sorted(duplicates))}"
                )
            combined.update(registrations)
        self._specifications = MappingProxyType(combined)

    def find(self, operation: str) -> RegisteredOperation | None:
        """Return the admitted specification, or ``None`` for rejection."""
        return self._specifications.get(operation)

    def names(self) -> tuple[str, ...]:
        """Return admitted operation names in stable provider-facing order."""
        return tuple(sorted(self._specifications))
