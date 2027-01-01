"""Query projection and outcome construction for one evidence response."""

from dataclasses import dataclass

from otter_kr.evidence_envelope import EvidenceEnvelope
from otter_kr.git_files import GitFileSourceError


@dataclass(frozen=True, slots=True)
class ResponseContext:
    operation: str
    query: dict[str, object]

    @classmethod
    def for_repository(
        cls,
        operation: str,
        repository_root: str,
        **fields: object,
    ) -> "ResponseContext":
        return cls(
            operation,
            {
                "repository_root": repository_root,
                **{
                    name: list(value) if isinstance(value, list | tuple) else value
                    for name, value in fields.items()
                    if value is not None
                },
            },
        )

    def success(self, evidence: object) -> dict[str, object]:
        return EvidenceEnvelope(self.operation, self.query, evidence).to_dict()

    def reject(self, code: str, message: str, **details: object) -> dict[str, object]:
        return {
            "schema_version": "1",
            "status": "rejected",
            "operation": self.operation,
            "query": self.query,
            "error": {"code": code, "message": message, **details},
        }

    def validation_rejection(
        self, code: str, message: str, overrides: dict[str, object] | None
    ) -> dict[str, object]:
        context = self
        if overrides is not None:
            context = self.for_repository(self.operation, **(self.query | overrides))
        return context.reject(code, message)

    def access_failure(self, error: GitFileSourceError) -> dict[str, object]:
        return self.reject(
            "repository_access_failed",
            str(error),
            command=list(error.command),
            returncode=error.returncode,
            stderr=error.stderr,
        )
