from dataclasses import replace
from pathlib import Path

import pytest

from otter_kr.git_cli_history import GitHistoryValidationError
from otter_kr.git_files import GitFileSourceError, InvalidGitRepository
from otter_kr.operation_registry import (
    OperationContext,
    OperationRegistry,
    ResearchRequest,
)
from otter_kr.python_behavioral_neighborhood import InvalidBehavioralSeed
from otter_kr.repository_command import RepositoryCommand, propagate_value_error
from otter_kr.server import OPERATION_REGISTRY, _run_bounded, _run_operation, dispatch_research


def test_dispatch_research_admits_a_registry_entry_without_dispatcher_changes() -> None:
    def analyzer(repository: Path) -> dict[str, str]:
        return {"repository": str(repository)}

    def run(*args: object, **kwargs: object) -> dict[str, bool]:
        return {"executed": True}

    context = OperationContext(
        run=run,
        query_run=run,
        bounded=run,
        reject=run,
        unimplemented=run,
    )
    definition = replace(
        OPERATION_REGISTRY.find("python.inventory"), operation="python.example", analyzer=analyzer
    )
    registry = OperationRegistry({"python.example": definition})

    result = dispatch_research(ResearchRequest.create("/repo", "python.example"), registry, context)

    assert result == {"executed": True}


@pytest.mark.parametrize(
    ("error", "code", "echo_request"),
    [
        (GitHistoryValidationError("bad history"), "invalid_query", True),
        (ValueError("bad repository"), "not_a_repository", True),
        (GitFileSourceError(("git",), 1, "failed"), "repository_access_failed", False),
        (None, None, False),
    ],
)
def test_runner_echoes_request_fields_only_for_validation_errors(error, code, echo_request) -> None:
    def analyzer(repository):
        if error is not None:
            raise error
        return {}

    result = _run_operation(
        "python.example",
        RepositoryCommand.prepare("/repo", analyzer),
        terms=("count", "limit"),
        query_detail="compact",
        validation_query={"term": "requested", "since_unix_time": 1, "limit": 2},
    )

    query = {"repository_root": "/repo", "terms": ["count", "limit"], "detail": "compact"}
    if echo_request:
        query.update(term="requested", since_unix_time=1, limit=2)
    assert result["query"] == query
    assert result.get("error", {}).get("code") == code


def test_runner_propagates_unclassified_value_errors_when_requested():
    error = ValueError("unexpected analyzer failure")

    def analyzer(repository):
        raise error

    with pytest.raises(ValueError) as failure:
        _run_operation(
            "python.example",
            RepositoryCommand.prepare("/repo", analyzer, value_error_policy=propagate_value_error),
        )

    assert failure.value is error


def test_runner_classifies_explicit_repository_errors_under_propagation_policy():
    def analyzer(repository):
        raise InvalidGitRepository("not a working tree")

    result = _run_operation(
        "python.example",
        RepositoryCommand.prepare("/repo", analyzer, value_error_policy=propagate_value_error),
    )

    assert result["error"] == {"code": "not_a_repository", "message": "not a working tree"}


def test_runner_keeps_execution_arguments_separate_from_echoed_query_fields():
    query = {"selected": "function"}

    def analyzer(repository, selected):
        assert repository == Path("/repo")
        assert selected is query
        return {"selected": selected}

    result = _run_operation(
        "python.example",
        RepositoryCommand.prepare("/repo", analyzer, query),
        term="echoed",
        since_unix_time=1,
        limit=2,
    )

    assert result["data"] == {"selected": query}
    assert result["query"] == {
        "repository_root": "/repo",
        "term": "echoed",
        "since_unix_time": 1,
        "limit": 2,
    }


def test_runner_preserves_an_explicit_empty_term():
    def analyzer(repository, term):
        return {"term": term}

    result = _run_operation(
        "python.example", RepositoryCommand.prepare("/repo", analyzer, ""), term=""
    )

    assert result["data"] == {"term": ""}
    assert result["query"] == {"repository_root": "/repo", "term": ""}


def test_invalid_bounds_reject_before_executing_analyzer():
    def analyzer(repository, **kwargs):
        raise AssertionError("Admission must happen before execution")

    def resolve_repository(path):
        raise AssertionError("Admission must happen before repository discovery")

    result = _run_bounded(
        "git.example",
        RepositoryCommand.prepare(
            "/repo",
            analyzer,
            repository_factory=resolve_repository,
            since_unix_time=0,
            limit=2,
        ),
        since_unix_time=0,
        limit=2,
    )

    assert result["error"]["code"] == "invalid_query"


def test_runner_serializes_a_report_at_the_envelope_boundary():
    class Report:
        def to_dict(self):
            return {"observation": "captured"}

    def analyzer(repository):
        return Report()

    result = _run_operation("python.example", RepositoryCommand.prepare("/repo", analyzer))

    assert result["data"] == {"observation": "captured"}


@pytest.mark.parametrize(
    "error",
    [
        GitHistoryValidationError("invalid history"),
        InvalidBehavioralSeed("invalid seed"),
    ],
)
def test_known_query_errors_take_precedence_over_command_value_error_policy(error):
    def analyzer(repository):
        raise error

    def policy(unclassified_error):
        raise AssertionError("Known query errors must retain their classification")

    result = _run_operation(
        "python.example",
        RepositoryCommand.prepare("/repo", analyzer, value_error_policy=policy),
    )

    assert result["error"] == {"code": "invalid_query", "message": str(error)}


@pytest.mark.parametrize(
    ("since_unix_time", "limit", "field"),
    [
        (None, None, "since_unix_time"),
        (None, 2, "since_unix_time"),
        (1, None, "limit"),
        (0, 0, "since_unix_time"),
        (-1, 2, "since_unix_time"),
        (1, -2, "limit"),
    ],
)
def test_bounded_admission_preserves_error_precedence_and_request_echo(
    since_unix_time, limit, field
):
    def analyzer(repository):
        raise AssertionError("Invalid bounds must be rejected before execution")

    result = _run_bounded(
        "git.example",
        RepositoryCommand.prepare("/repo", analyzer),
        term="focus.py",
        since_unix_time=since_unix_time,
        limit=limit,
    )

    assert result == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "git.example",
        "query": {
            "repository_root": "/repo",
            "term": "focus.py",
            **({"since_unix_time": since_unix_time} if since_unix_time is not None else {}),
            **({"limit": limit} if limit is not None else {}),
        },
        "error": {
            "code": "invalid_query",
            "message": f"A positive {field} is required for git.example.",
        },
    }


@pytest.mark.parametrize(
    ("error", "uses_overrides"),
    [
        (None, False),
        (GitHistoryValidationError("bad history"), True),
        (InvalidGitRepository("not a repository"), True),
        (ValueError("legacy repository error"), True),
        (GitFileSourceError(("git",), 1, "failed"), False),
    ],
)
def test_runner_query_overrides_remove_fields_only_from_validation_rejections(
    error, uses_overrides
):
    def analyzer(repository):
        if error is not None:
            raise error
        return {}

    result = _run_operation(
        "python.example",
        RepositoryCommand.prepare("/repo", analyzer),
        term="",
        terms=("original", "names"),
        limit=2,
        query_detail="compact",
        validation_query={
            "term": None,
            "terms": ("requested", "names"),
            "limit": None,
            "detail": None,
        },
    )

    assert result["query"] == (
        {"repository_root": "/repo", "terms": ["requested", "names"]}
        if uses_overrides
        else {
            "repository_root": "/repo",
            "term": "",
            "terms": ["original", "names"],
            "limit": 2,
            "detail": "compact",
        }
    )


def test_runner_access_failure_preserves_command_diagnostics():
    def analyzer(repository):
        raise GitFileSourceError(("git", "ls-files"), 17, "permission denied")

    result = _run_operation(
        "python.example", RepositoryCommand.prepare("/repo", analyzer), term="focus"
    )

    assert result == {
        "schema_version": "1",
        "status": "rejected",
        "operation": "python.example",
        "query": {"repository_root": "/repo", "term": "focus"},
        "error": {
            "code": "repository_access_failed",
            "message": "permission denied",
            "command": ["git", "ls-files"],
            "returncode": 17,
            "stderr": "permission denied",
        },
    }
