"""Offline structural comparisons for complete bounded selections of captured function targets."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from otter_kr.python_design_snapshot import MAX_SNAPSHOT_TARGETS, SnapshotSelection, SnapshotState
from otter_kr.python_function_profile import FUNCTION_PROFILE_CONTRACT_VERSION, FunctionTarget


class _ReportObject(BaseModel):
    model_config = ConfigDict(strict=True, frozen=True, extra="ignore")


class _Target(_ReportObject):
    path: str
    qualified_name: str

    def as_target(self) -> FunctionTarget:
        return FunctionTarget(self.path, self.qualified_name)

    @model_validator(mode="after")
    def require_exact_target(self) -> Self:
        self.as_target()
        return self


class _Location(_Target):
    kind: Literal["function", "method"]
    line: int = Field(ge=1)
    column: int = Field(ge=0)
    end_line: int = Field(ge=1)

    @model_validator(mode="after")
    def require_ordered_span(self) -> Self:
        if self.end_line < self.line:
            raise ValueError("Function span must be ordered.")
        return self


class _SourceIdentity(_ReportObject):
    repository_root: str
    path: str
    byte_count: int = Field(ge=1)
    content_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def require_absolute_root(self) -> Self:
        if not Path(self.repository_root).is_absolute():
            raise ValueError("Source root must be absolute.")
        return self


class _WorkingSource(_SourceIdentity):
    kind: Literal["working_tree"]


class _CommitSource(_SourceIdentity):
    kind: Literal["commit"]
    commit_sha: str = Field(pattern=r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
    blob_oid: str = Field(pattern=r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


class _Count(_ReportObject):
    model_config = ConfigDict(strict=True, frozen=True, extra="forbid")
    count: int = Field(ge=0)


class _StructuralCounts(_ReportObject):
    operands: _Count
    operations: _Count
    paths: _Count

    @model_validator(mode="after")
    def require_structural_path(self) -> Self:
        if self.paths.count < 1:
            raise ValueError("A measured function has at least one structural path.")
        return self

    def values(self) -> dict[str, int]:
        return {
            "operands": self.operands.count,
            "operations": self.operations.count,
            "paths": self.paths.count,
        }


class _FoundProfile(_ReportObject):
    match_status: Literal["found"]
    function: _Location
    structural_complexity: _StructuralCounts
    warnings: list[dict] = Field(max_length=0)


class _CapturedTarget(_ReportObject):
    status: Literal["ok"]
    target: _Target
    source: Annotated[_WorkingSource | _CommitSource, Field(discriminator="kind")]
    profile: _FoundProfile

    @model_validator(mode="after")
    def require_exact_capture(self) -> Self:
        if (
            self.source.path != self.target.path
            or self.profile.function.as_target() != self.target.as_target()
        ):
            raise ValueError("Captured source and function must match the target.")
        return self

    def evidence(self) -> dict[str, object]:
        return {
            "source": self.source.model_dump(mode="json"),
            "function": self.profile.function.model_dump(mode="json"),
            "counts": self.profile.structural_complexity.values(),
        }


class _Coverage(_ReportObject):
    requested_targets: int = Field(ge=1, le=MAX_SNAPSHOT_TARGETS)
    captured_targets: int = Field(ge=1, le=MAX_SNAPSHOT_TARGETS)
    profiled_targets: int = Field(ge=1, le=MAX_SNAPSHOT_TARGETS)


class _BatchData(_ReportObject):
    language: Literal["python"]
    measurement_contract_version: str = Field(min_length=1)
    coverage: _Coverage
    snapshots: list[_CapturedTarget] = Field(min_length=1, max_length=MAX_SNAPSHOT_TARGETS)


class _BatchQuery(_ReportObject):
    repository_root: str
    targets: list[_Target] = Field(min_length=1, max_length=MAX_SNAPSHOT_TARGETS)
    revision: str | None = None


class _CompleteReport(_ReportObject):
    schema_version: Literal["1"]
    status: Literal["ok"]
    operation: Literal["python.design_snapshots"]
    query: _BatchQuery
    data: _BatchData

    @property
    def by_target(self) -> dict[FunctionTarget, _CapturedTarget]:
        return {row.target.as_target(): row for row in self.data.snapshots}

    @model_validator(mode="after")
    def require_consistent_scope(self) -> Self:
        targets = self.query.targets
        SnapshotSelection(tuple(target.as_target() for target in targets))
        if [row.target for row in self.data.snapshots] != targets or any(
            count != len(targets) for count in self.data.coverage.model_dump().values()
        ):
            raise ValueError("Coverage and captured rows must match the requested scope.")
        SnapshotState(self.query.revision)
        sources: dict[str, _SourceIdentity] = {}
        for row in self.data.snapshots:
            source = row.source
            if source.repository_root != self.query.repository_root or isinstance(
                source, _CommitSource
            ) != (self.query.revision is not None):
                raise ValueError("Source identity must agree with the requested state.")
            if sources.setdefault(source.path, source) != source:
                raise ValueError("Targets in one file must share one captured source.")
        commits = {
            source.commit_sha for source in sources.values() if isinstance(source, _CommitSource)
        }
        if len(commits) > 1:
            raise ValueError("A historical scope must come from one resolved commit.")
        return self


class SnapshotComparisonError(ValueError):
    """A comparison is not admitted for the supplied report pair."""

    def __init__(self, code: str, message: str, *, side: str | None = None) -> None:
        self.code = code
        self.side = side
        super().__init__(message)

    def to_dict(self) -> dict[str, object]:
        error: dict[str, object] = {"code": self.code, "message": str(self)}
        if self.side is not None:
            error["side"] = self.side
        return error


def _read_report(report: dict, side: str) -> _CompleteReport:
    try:
        return _CompleteReport.model_validate(report)
    except ValidationError as error:
        raise SnapshotComparisonError(
            "not_implemented",
            "Only complete version-1 bounded batch reports "
            "with matching query/source roots are admitted.",
            side=side,
        ) from error


def _read_comparison_reports(before: dict, after: dict) -> tuple[_CompleteReport, _CompleteReport]:
    left = _read_report(before, "before")
    right = _read_report(after, "after")
    if (
        left.data.measurement_contract_version != FUNCTION_PROFILE_CONTRACT_VERSION
        or right.data.measurement_contract_version != FUNCTION_PROFILE_CONTRACT_VERSION
    ):
        raise SnapshotComparisonError(
            "incompatible_contract", "Both reports must use the supported measurement contract."
        )
    return left, right


def compare_design_snapshots(before: dict, after: dict) -> dict[str, object]:
    left, right = _read_comparison_reports(before, after)
    old_scope, new_scope = left.by_target, right.by_target
    if (
        old_scope.keys() != new_scope.keys()
        or left.query.repository_root != right.query.repository_root
    ):
        raise SnapshotComparisonError(
            "incompatible_scope", "Repository identity and exact function target set must match."
        )
    return {
        "language": "python",
        "measurement_contract_version": FUNCTION_PROFILE_CONTRACT_VERSION,
        "scope": {
            "repository_root": left.query.repository_root,
            "targets": [target.model_dump(mode="json") for target in left.query.targets],
        },
        "comparisons": [
            _compare_target(first, new_scope[target]) for target, first in old_scope.items()
        ],
    }


def compare_design_scopes(before: dict, after: dict) -> dict[str, object]:
    left, right = _read_comparison_reports(before, after)
    if left.query.repository_root != right.query.repository_root:
        raise SnapshotComparisonError("incompatible_scope", "Repository identity must match.")
    old_scope, new_scope = left.by_target, right.by_target
    return {
        "language": "python",
        "measurement_contract_version": FUNCTION_PROFILE_CONTRACT_VERSION,
        "scope": {
            "repository_root": left.query.repository_root,
            "before_targets": [target.model_dump(mode="json") for target in left.query.targets],
            "after_targets": [target.model_dump(mode="json") for target in right.query.targets],
        },
        "comparisons": [
            _compare_target(first, new_scope[target])
            for target, first in old_scope.items()
            if target in new_scope
        ],
        "before_only": [
            {"target": row.target.model_dump(mode="json"), **row.evidence()}
            for target, row in old_scope.items()
            if target not in new_scope
        ],
        "after_only": [
            {"target": row.target.model_dump(mode="json"), **row.evidence()}
            for target, row in new_scope.items()
            if target not in old_scope
        ],
        "limitations": [
            "selection_differences_do_not_establish_code_addition_or_removal",
            "exact_target_matches_do_not_establish_semantic_identity",
            "no_unmatched_deltas_or_aggregate_complexity",
            "supplied_reports_not_authenticated",
        ],
    }


def _compare_target(first: _CapturedTarget, second: _CapturedTarget) -> dict[str, object]:
    old = first.profile.structural_complexity.values()
    new = second.profile.structural_complexity.values()
    if first.source.content_sha256 == second.source.content_sha256 and (
        old != new
        or first.source.byte_count != second.source.byte_count
        or first.profile.function != second.profile.function
    ):
        raise SnapshotComparisonError(
            "inconsistent_evidence",
            "Identical source bytes have conflicting reported observations.",
        )
    return {
        "target": first.target.model_dump(mode="json"),
        "before": first.evidence(),
        "after": second.evidence(),
        "delta": {name: new[name] - value for name, value in old.items()},
    }
