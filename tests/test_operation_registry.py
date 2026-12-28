from dataclasses import replace
from pathlib import Path

import pytest

from otter_kr.operation_registry import (
    BoundedPairQuery,
    BoundedPathQuery,
    CarrierGuardsQuery,
    InvalidOperationQuery,
    LifecycleQuery,
    LineOriginsQuery,
    OperationContext,
    OperationRegistry,
    ResearchRequest,
    VariableClusterQuery,
    VariableOccurrenceQuery,
)
from otter_kr.server import OPERATION_REGISTRY


def execution_context(
    runner,
    *,
    bounded=None,
    reject=None,
    unimplemented=None,
) -> OperationContext:
    return OperationContext(
        run=runner,
        query_run=runner,
        bounded=bounded or runner,
        reject=reject or runner,
        unimplemented=unimplemented or runner,
    )


def test_registry_finds_an_admitted_operation() -> None:
    definition = replace(OPERATION_REGISTRY.find("python.inventory"), operation="python.example")
    registry = OperationRegistry({"python.example": definition})

    assert registry.find("python.example") is definition


def test_registry_combines_independently_owned_operation_sets() -> None:
    first = OPERATION_REGISTRY.find("python.inventory")
    second = OPERATION_REGISTRY.find("python.imports")

    registry = OperationRegistry({"python.first": first}, {"python.second": second})

    assert registry.names() == ("python.first", "python.second")
    assert registry.find("python.first") is first
    assert registry.find("python.second") is second


def test_registry_rejects_an_operation_owned_by_two_registration_sets() -> None:
    specification = OPERATION_REGISTRY.find("python.inventory")

    with pytest.raises(ValueError, match="Duplicate operation registrations: python.example"):
        OperationRegistry({"python.example": specification}, {"python.example": specification})


def test_registry_rejects_an_unknown_operation() -> None:
    registry = OperationRegistry({})

    assert registry.find("python.unknown") is None


def test_research_request_develops_the_transport_argument_boundary() -> None:
    request = ResearchRequest.create(
        "/repo",
        "python.variable_cluster",
        term="count",
        terms=["count", "limit"],
        since_unix_time=1,
        limit=2,
        left_path="src/a.py",
        right_path="src/b.py",
        path="src/a.py",
        lines=[3, 5],
    )

    assert request.repository_root == "/repo"
    assert request.operation == "python.variable_cluster"
    assert request.value("term") == "count"
    assert request.value("terms") == ("count", "limit")
    assert request.value("path") == "src/a.py"
    assert request.value("lines") == (3, 5)
    assert request.validation_query() == {
        "term": "count",
        "since_unix_time": 1,
        "limit": 2,
        "left_path": "src/a.py",
        "right_path": "src/b.py",
    }


def test_bounded_pair_query_develops_its_validation_boundary() -> None:
    query = BoundedPairQuery.create("src/a.py", "src/b.py", 1, 2, operation="git.cochange.pair")

    assert (query.left_path, query.right_path) == ("src/a.py", "src/b.py")
    assert query.bounds.arguments() == {"since_unix_time": 1, "limit": 2}


def test_bounded_path_query_develops_its_validation_boundary() -> None:
    query = BoundedPathQuery.create(
        "src/a.py",
        1,
        2,
        operation="git.cochange.file",
        term_message="term",
        path_message="path",
    )

    assert query.path == "src/a.py"
    assert query.bounds.arguments() == {"since_unix_time": 1, "limit": 2}


@pytest.mark.parametrize("operation", ["git.history", "git.snapshot", "git.distributions"])
def test_registered_bounded_operation_owns_its_execution_shape(operation) -> None:
    calls = []

    def analyzer(repository, *, since_unix_time, limit):
        return repository, since_unix_time, limit

    def runner(operation, command, **metadata):
        calls.append((operation, command.execute(), metadata))
        return "ran"

    request = ResearchRequest.create("/repo", operation, since_unix_time=1, limit=2)
    definition = replace(OPERATION_REGISTRY.find(operation), analyzer=analyzer)
    result = definition.execute(request, execution_context(runner))

    assert result == "ran"
    assert calls == [(operation, (Path("/repo"), 1, 2), {"since_unix_time": 1, "limit": 2})]


def test_registered_bounded_term_binds_term_after_admission() -> None:
    def analyzer(repository, term, *, since_unix_time, limit):
        return repository, term, since_unix_time, limit

    def runner(operation, command, **metadata):
        return command.execute()

    def reject(operation, repository_root, message):
        return message

    context = execution_context(runner, reject=reject)
    spec = replace(OPERATION_REGISTRY.find("git.topic_walk"), analyzer=analyzer)
    request = ResearchRequest.create(
        "/repo", "git.topic_walk", term="HEAD", since_unix_time=1, limit=2
    )

    assert spec.execute(request, context) == (Path("/repo"), "HEAD", 1, 2)
    assert (
        spec.execute(ResearchRequest.create("/repo", "git.topic_walk"), context)
        == "A commit reference is required for git.topic_walk."
    )


def test_registered_bounded_path_binds_path() -> None:
    def analyzer(repository, path, *, since_unix_time, limit):
        return repository, path, since_unix_time, limit

    def runner(operation, command, **metadata):
        return command.execute()

    request = ResearchRequest.create(
        "/repo", "git.cochange.file", term="src/a.py", since_unix_time=1, limit=2
    )
    spec = replace(OPERATION_REGISTRY.find("git.cochange.file"), analyzer=analyzer)

    assert spec.execute(request, execution_context(runner)) == (Path("/repo"), "src/a.py", 1, 2)


def test_registered_pair_operation_binds_paths_to_analyzer() -> None:
    def analyzer(repository, *, left_path, right_path, since_unix_time, limit):
        return repository, left_path, right_path, since_unix_time, limit

    def run(operation, command, **metadata):
        return command.execute()

    request = ResearchRequest.create(
        "/repo",
        "git.cochange.pair",
        left_path="src/a.py",
        right_path="src/b.py",
        since_unix_time=1,
        limit=2,
    )
    specification = replace(OPERATION_REGISTRY.find("git.cochange.pair"), analyzer=analyzer)
    result = specification.execute(request, execution_context(run))

    assert result == (Path("/repo"), "src/a.py", "src/b.py", 1, 2)


def test_registered_line_origins_owns_query_admission() -> None:
    calls = []

    def analyzer(repository, query):
        return repository, query

    def runner(operation, command, **metadata):
        calls.append((operation, command.execute(), metadata))
        return "ran"

    request = ResearchRequest.create(
        "/repo", "git.line_origins", term="HEAD", path="src/a.py", lines=[3, 5]
    )
    specification = replace(OPERATION_REGISTRY.find("git.line_origins"), analyzer=analyzer)
    result = specification.execute(request, execution_context(runner))

    assert result == "ran"
    assert calls == [
        (
            "git.line_origins",
            (Path("/repo"), LineOriginsQuery("HEAD", "src/a.py", (3, 5))),
            {"term": "HEAD"},
        )
    ]


def test_registered_lifecycle_owns_optional_bounds() -> None:
    calls = []

    def analyzer(repository, carrier, *, since_unix_time=None, limit=None):
        return repository, carrier, since_unix_time, limit

    def runner(operation, command, **metadata):
        calls.append((operation, command.execute(), metadata))
        return "ran"

    def bounded_runner(operation, command, **metadata):
        return command.execute()

    specification = replace(OPERATION_REGISTRY.find("python.object_lifecycle"), analyzer=analyzer)
    result = specification.execute(
        ResearchRequest.create("/repo", "python.object_lifecycle", term="state"),
        execution_context(runner, bounded=bounded_runner),
    )
    assert result == "ran"
    assert calls == [
        ("python.object_lifecycle", (Path("/repo"), "state", None, None), {"term": "state"})
    ]

    bounded = specification.execute(
        ResearchRequest.create(
            "/repo", "python.object_lifecycle", term="state", since_unix_time=1, limit=2
        ),
        execution_context(runner, bounded=bounded_runner),
    )
    assert bounded == (Path("/repo"), "state", 1, 2)


def test_registered_carrier_guards_owns_path_scope() -> None:
    calls = []

    def analyzer(repository, carrier, *, paths):
        calls.append((repository, carrier, paths))
        return "evidence"

    def runner(operation, command, **metadata):
        result = command.execute()
        calls.append((operation, command.repository_root, result))
        return "ran"

    specification = replace(OPERATION_REGISTRY.find("python.carrier_guards"), analyzer=analyzer)
    result = specification.execute(
        ResearchRequest.create(
            "/repo", "python.carrier_guards", term="state", path="src/service.py"
        ),
        execution_context(runner),
    )
    assert result == "ran"
    assert calls == [
        (Path("/repo"), "state", ("src/service.py",)),
        ("python.carrier_guards", "/repo", "evidence"),
    ]


def test_variable_cluster_operation_spec_owns_both_query_forms() -> None:
    calls = []

    def analyzer(repository, query):
        if isinstance(query, VariableOccurrenceQuery):
            return "ran"
        return repository, query.terms, query.since_unix_time, query.limit

    def runner(operation, command, **metadata):
        calls.append((operation, command.repository_root, metadata))
        return command.execute()

    def unimplemented(*args, **kwargs):
        return "unimplemented"

    spec = replace(OPERATION_REGISTRY.find("python.variable_cluster"), analyzer=analyzer)
    context = execution_context(runner, unimplemented=unimplemented)
    cluster = spec.execute(
        ResearchRequest.create(
            "/repo", "python.variable_cluster", terms=["count", "limit"], limit=2
        ),
        context,
    )
    assert cluster == (Path("/repo"), ("count", "limit"), None, 2)

    occurrence = spec.execute(
        ResearchRequest.create("/repo", "python.variable_cluster", term="count"), context
    )
    assert occurrence == "ran"
    assert calls[-1] == ("python.variable_cluster", "/repo", {"term": "count"})
    assert (
        spec.execute(ResearchRequest.create("/repo", "python.variable_cluster"), context)
        == "unimplemented"
    )


def test_registered_term_owns_its_envelope_policy() -> None:
    calls = []

    def analyzer(repository, term):
        return repository, term

    def runner(command, **metadata):
        calls.append((command.execute(), metadata))
        return "ran"

    definition = replace(OPERATION_REGISTRY.find("python.names"), analyzer=analyzer)
    result = definition.execute(
        ResearchRequest.create(
            "/repo",
            "python.names",
            term="count",
            since_unix_time=1,
            limit=2,
            left_path="src/a.py",
            right_path="src/b.py",
        ),
        execution_context(runner),
    )
    assert result == "ran"
    assert calls == [((Path("/repo"), "count"), {"term": "count"})]


def test_registered_term_rejects_missing_selector_with_validation_fields() -> None:
    def run(*args, **kwargs):
        raise AssertionError("Execution must follow term admission.")

    def reject(operation, repository_root, message, **query):
        return (
            operation,
            repository_root,
            message,
            {key: value for key, value in query.items() if value is not None},
        )

    request = ResearchRequest.create(
        "/repo", "python.names", since_unix_time=1, limit=2, left_path="src/a.py", detail="compact"
    )
    context = execution_context(run, reject=reject)

    spec = OPERATION_REGISTRY.find("python.names")
    assert spec.execute(request, context) == (
        "python.names",
        "/repo",
        "A term is required for python.names.",
        {"since_unix_time": 1, "limit": 2, "left_path": "src/a.py", "detail": "compact"},
    )


def test_line_origins_query_develops_its_validation_boundary() -> None:
    query = LineOriginsQuery.create("HEAD", "src/a.py", [1, 2], operation="git.line_origins")

    assert query == LineOriginsQuery("HEAD", "src/a.py", (1, 2))


def test_variable_cluster_query_develops_its_validation_boundary() -> None:
    query = VariableClusterQuery.create(["count", "limit"], 1, 2)

    assert query == VariableClusterQuery(("count", "limit"), 1, 2)


def test_variable_cluster_query_admits_eight_names() -> None:
    names = ["one", "two", "three", "four", "five", "six", "seven", "eight"]

    query = VariableClusterQuery.create(names, 1, 2)

    assert query.terms == tuple(names)


def test_variable_occurrence_query_develops_its_validation_boundary() -> None:
    query = VariableOccurrenceQuery.create("count")

    assert query == VariableOccurrenceQuery("count")


def test_lifecycle_query_develops_its_validation_boundary() -> None:
    query = LifecycleQuery.create("state", 1, 2, operation="python.object_lifecycle")

    assert query == LifecycleQuery("state", 1, 2)


def test_carrier_guards_query_develops_its_path_boundary() -> None:
    query = CarrierGuardsQuery.create("state", "pkg/service.py", operation="python.carrier_guards")

    assert query == CarrierGuardsQuery("state", ("pkg/service.py",))


def test_registry_admits_topic_operations() -> None:
    assert OPERATION_REGISTRY.find("git.topic") is not None
    assert OPERATION_REGISTRY.find("git.topic_hunks") is not None


@pytest.mark.parametrize(
    ("left", "right", "since", "limit", "message"),
    [
        (None, None, 0, 0, "left_path and right_path are required for git.cochange.pair."),
        ("a.py", "a.py", 0, 0, "left_path and right_path must be different files."),
        ("/a.py", "b.py", 0, 0, "file paths must be repository-relative."),
        ("a.py", "b.py", 0, 0, "A positive since_unix_time is required for git.cochange.pair."),
        ("a.py", "b.py", 1, 0, "A positive limit is required for git.cochange.pair."),
    ],
)
def test_pair_query_preserves_path_then_bounds_admission(left, right, since, limit, message):
    with pytest.raises(InvalidOperationQuery) as rejected:
        BoundedPairQuery.create(left, right, since, limit, operation="git.cochange.pair")

    assert str(rejected.value) == message


@pytest.mark.parametrize(
    ("path", "since", "limit", "message"),
    [
        (None, 0, 0, "missing path"),
        ("/a.py", 0, 0, "invalid path"),
        ("a.py", 0, 0, "A positive since_unix_time is required for git.example."),
        ("a.py", 1, 0, "A positive limit is required for git.example."),
    ],
)
def test_path_query_preserves_path_then_bounds_admission(path, since, limit, message):
    with pytest.raises(InvalidOperationQuery) as rejected:
        BoundedPathQuery.create(
            path,
            since,
            limit,
            operation="git.example",
            term_message="missing path",
            path_message="invalid path",
        )

    assert str(rejected.value) == message


@pytest.fixture(params=["single", "pair", "multiple"])
def admit_file_path(request):
    def admit(path):
        if request.param == "single":
            return BoundedPathQuery.create(
                path,
                1,
                2,
                operation="git.example",
                term_message="missing path",
                path_message="invalid path",
            ).path
        if request.param == "pair":
            return BoundedPairQuery.create(
                path, "other.py", 1, 2, operation="git.cochange.pair"
            ).left_path

        def analyzer(repository, *, paths, since_unix_time, limit):
            assert (since_unix_time, limit) == (1, 2)
            return paths[0]

        def execute(operation, command, **metadata):
            return command.execute()

        def reject(operation, repository_root, message, **metadata):
            raise InvalidOperationQuery(message)

        query = ResearchRequest.create(
            "/repo", "git.review_packet.files", paths=[path], since_unix_time=1, limit=2
        )
        specification = replace(
            OPERATION_REGISTRY.find("git.review_packet.files"), analyzer=analyzer
        )
        return specification.execute(query, execution_context(execute, reject=reject))

    return admit


@pytest.mark.parametrize(
    ("path", "admitted"),
    [
        ("src/a.py", True),
        ("", False),
        ("/a.py", False),
        ("src\\a.py", False),
        ("../a.py", False),
        ("src/../a.py", False),
        ("src/.../a.py", True),
        ("src/./a.py", True),
        ("src//a.py", True),
        (" a.py ", True),
        ("C:/a.py", True),
        ("src/a..py", True),
    ],
)
def test_file_path_admission_preserves_lexical_policy_and_original_spelling(
    admit_file_path, path, admitted
):
    if admitted:
        assert admit_file_path(path) == path
    else:
        with pytest.raises(InvalidOperationQuery):
            admit_file_path(path)


def test_research_request_captures_new_fields_without_a_second_field_declaration():
    request = ResearchRequest.create("/repo", "python.example", focus="count", depth=2)

    assert request.value("focus") == "count"
    assert request.value("depth") == 2
    assert request.value("missing") is None


def test_research_request_captures_lists_and_owns_its_argument_mapping():
    terms = ["count", "limit"]
    arguments = {"terms": terms, "lines": [3, 5], "paths": ["src/a.py"]}
    request = ResearchRequest.create("/repo", "python.example", **arguments)
    terms.append("other")
    arguments["extra"] = "late"

    assert request.value("terms") == ("count", "limit")
    assert request.value("lines") == (3, 5)
    assert request.value("paths") == ("src/a.py",)
    assert request.value("extra") is None
    with pytest.raises(TypeError):
        request.arguments["extra"] = "late"
