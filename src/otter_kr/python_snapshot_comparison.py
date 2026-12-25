"""Offline structural comparisons for one complete captured function target."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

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

    def evidence(self) -> dict[str, object]:
        return {
            "source": self.source.model_dump(mode="json"),
            "function": self.profile.function.model_dump(mode="json"),
            "counts": self.profile.structural_complexity.values(),
        }


class _CompleteCoverage(_ReportObject):
    requested_targets: int = Field(ge=1, le=1)
    captured_targets: int = Field(ge=1, le=1)
    profiled_targets: int = Field(ge=1, le=1)


class _BatchData(_ReportObject):
    language: Literal["python"]
    measurement_contract_version: str = Field(min_length=1)
    coverage: _CompleteCoverage
    snapshots: list[_CapturedTarget] = Field(min_length=1, max_length=1)


class _BatchQuery(_ReportObject):
    repository_root: str
    targets: list[_Target] = Field(min_length=1, max_length=1)
    revision: str | None = None


class _SingleTargetReport(_ReportObject):
    schema_version: Literal["1"]
    status: Literal["ok"]
    operation: Literal["python.design_snapshots"]
    query: _BatchQuery
    data: _BatchData

    @property
    def captured(self) -> _CapturedTarget:
        return self.data.snapshots[0]

    @model_validator(mode="after")
    def require_consistent_scope(self) -> Self:
        target = self.query.targets[0]
        row = self.captured
        if (
            row.target != target
            or row.source.path != target.path
            or row.profile.function.as_target() != target.as_target()
            or self.query.repository_root != row.source.repository_root
        ):
            raise ValueError("Captured source, function, and requested scope must agree.")
        if isinstance(row.source, _CommitSource) != (self.query.revision is not None):
            raise ValueError("Source kind must agree with the requested state.")
        if self.query.revision is not None and not self.query.revision.strip():
            raise ValueError("A supplied revision must be non-empty.")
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


def _read_report(report: dict, side: str) -> _SingleTargetReport:
    try:
        return _SingleTargetReport.model_validate(report)
    except ValidationError as error:
        raise SnapshotComparisonError(
            "not_implemented",
            "Only complete version-1 single-target batch reports "
            "with matching query/source roots are admitted.",
            side=side,
        ) from error


def compare_design_snapshots(before: dict, after: dict) -> dict[str, object]:
    left = _read_report(before, "before")
    right = _read_report(after, "after")
    if (
        left.data.measurement_contract_version != FUNCTION_PROFILE_CONTRACT_VERSION
        or right.data.measurement_contract_version != FUNCTION_PROFILE_CONTRACT_VERSION
    ):
        raise SnapshotComparisonError(
            "incompatible_contract", "Both reports must use the supported measurement contract."
        )
    first, second = left.captured, right.captured
    if (
        first.target != second.target
        or first.source.repository_root != second.source.repository_root
    ):
        raise SnapshotComparisonError(
            "incompatible_scope", "Repository identity and exact function target must match."
        )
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
    target = first.target.model_dump(mode="json")
    return {
        "language": "python",
        "measurement_contract_version": FUNCTION_PROFILE_CONTRACT_VERSION,
        "scope": {"repository_root": first.source.repository_root, "targets": [target]},
        "comparisons": [
            {
                "target": target,
                "before": first.evidence(),
                "after": second.evidence(),
                "delta": {name: new[name] - value for name, value in old.items()},
            }
        ],
    }
