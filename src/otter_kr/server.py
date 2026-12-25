"""FastMCP transport for repository evidence tools."""

from dataclasses import asdict, dataclass
from functools import partial
from pathlib import Path
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from otter_kr.change_evidence import collect_term_change_evidence
from otter_kr.evidence_envelope import EvidenceEnvelope
from otter_kr.git_branch_growth import collect_branch_additions
from otter_kr.git_cli_history import GitCliHistory, GitHistoryValidationError
from otter_kr.git_cochange import collect_global_cochange
from otter_kr.git_distributions import collect_git_distributions
from otter_kr.git_files import GitFileSourceError, GitRepository, InvalidGitRepository
from otter_kr.git_history_context import collect_git_history
from otter_kr.git_history_snapshot import collect_git_history_snapshot
from otter_kr.git_hotspots import collect_git_hotspots
from otter_kr.git_hunk_family import collect_topic_family
from otter_kr.git_hunks import collect_topic_hunks
from otter_kr.git_pair_cochange import collect_pair_cochange
from otter_kr.git_scoped_cochange import collect_scoped_cochange
from otter_kr.git_topic import describe_topic_commit
from otter_kr.git_topic_walk import walk_topic_history
from otter_kr.operation_registry import (
    BoundedOperationSpec,
    BoundedPairOperationSpec,
    BoundedPathOperationSpec,
    BoundedTermOperationSpec,
    CarrierGuardsOperationSpec,
    CompactDuplicateOperationSpec,
    LifecycleOperationSpec,
    LineOriginsOperationSpec,
    OperationContext,
    OperationRegistry,
    OperationSpec,
    ResearchRequest,
    ReviewPacketFilesOperationSpec,
    VariableClusterOperationSpec,
)
from otter_kr.python_behavioral_neighborhood import (
    InvalidBehavioralSeed,
    find_behavioral_neighborhood,
)
from otter_kr.python_carrier_guards import find_carrier_guards
from otter_kr.python_class_profile import ClassProfileQuery, profile_python_class
from otter_kr.python_complexity import analyze_python_complexity
from otter_kr.python_design_snapshot import (
    MAX_SNAPSHOT_TARGETS,
    SnapshotSelection,
    SnapshotSourceError,
    snapshot_committed_function,
    snapshot_committed_functions,
    snapshot_python_function,
    snapshot_python_functions,
)
from otter_kr.python_discriminations import find_type_discriminations
from otter_kr.python_duplicates import compact_duplicate_helpers, find_duplicate_helpers
from otter_kr.python_external_field_rules import find_external_field_rules
from otter_kr.python_function_profile import (
    FunctionTarget,
    profile_python_function,
    profile_python_functions,
)
from otter_kr.python_graph import build_python_import_graph
from otter_kr.python_groups import find_repeated_groups
from otter_kr.python_historical_neighborhood import find_historical_neighborhood
from otter_kr.python_imports import import_python
from otter_kr.python_inventory import inventory_python
from otter_kr.python_literals import find_repeated_literals
from otter_kr.python_names import find_names
from otter_kr.python_neighborhood import find_python_neighborhood
from otter_kr.python_object_lifecycle import find_object_lifecycle
from otter_kr.python_primitive_density import analyze_primitive_density
from otter_kr.python_snapshot_comparison import SnapshotComparisonError, compare_design_snapshots
from otter_kr.python_structural_complexity import (
    analyze_python_structural_complexity,
    supports_structural_measure,
)
from otter_kr.python_structural_neighborhood import find_structural_neighborhood
from otter_kr.python_tests import find_tests_for_symbol
from otter_kr.python_variable_cluster import find_variable_cluster, find_variable_occurrences
from otter_kr.representation_inventory import collect_representation_inventory
from otter_kr.review_packet import collect_review_packet
from otter_kr.seed_evidence import project_python_neighborhood

OPERATION_REGISTRY = OperationRegistry(
    {
        "git.topic": OperationSpec(
            describe_topic_commit,
            requires_term=True,
            term_message="A commit reference is required for git.topic.",
            echo_unused_query_fields=False,
        ),
        "git.topic_hunks": OperationSpec(
            collect_topic_hunks,
            requires_term=True,
            term_message="A commit reference is required for git.topic_hunks.",
            echo_unused_query_fields=False,
        ),
        "git.topic_walk": BoundedTermOperationSpec(
            walk_topic_history,
            term_message="A commit reference is required for git.topic_walk.",
        ),
        "git.topic_family": BoundedTermOperationSpec(
            collect_topic_family,
            term_message="A commit reference is required for git.topic_family.",
        ),
        "python.term_change_evidence": BoundedTermOperationSpec(
            collect_term_change_evidence,
            term_message="A term is required.",
        ),
        "python.representation_inventory": BoundedOperationSpec(
            collect_representation_inventory,
        ),
        "git.review_packet": BoundedOperationSpec(collect_review_packet),
        "git.review_packet.file": BoundedPathOperationSpec(
            lambda repository, path, *, since_unix_time, limit: collect_review_packet(
                repository, path=path, since_unix_time=since_unix_time, limit=limit
            ),
            term_message="A Python file path is required for git.review_packet.file.",
            path_message="path must be a repository-relative path without '..'.",
        ),
        "git.review_packet.files": ReviewPacketFilesOperationSpec(collect_review_packet),
        "git.review_packet.revision": BoundedTermOperationSpec(
            lambda repository, tip_sha, *, since_unix_time, limit: collect_review_packet(
                repository,
                tip_sha=tip_sha,
                since_unix_time=since_unix_time,
                limit=limit,
            ),
            term_message="A commit reference is required for git.review_packet.revision.",
        ),
        "git.history": BoundedOperationSpec(
            lambda repository, *, since_unix_time, limit: collect_git_history(
                repository,
                since_unix_time=since_unix_time,
                limit=limit,
                history=GitCliHistory(),
            )
        ),
        "git.snapshot": BoundedOperationSpec(
            lambda repository, *, since_unix_time, limit: collect_git_history_snapshot(
                repository,
                since_unix_time=since_unix_time,
                limit=limit,
                changes=GitCliHistory(),
            )
        ),
        "git.distributions": BoundedOperationSpec(
            lambda repository, *, since_unix_time, limit: collect_git_distributions(
                repository,
                since_unix_time=since_unix_time,
                limit=limit,
                history=GitCliHistory(),
            )
        ),
        "git.hotspots": BoundedOperationSpec(
            lambda repository, *, since_unix_time, limit: collect_git_hotspots(
                repository,
                since_unix_time=since_unix_time,
                limit=limit,
                changes=GitCliHistory(),
            )
        ),
        "git.cochange": BoundedOperationSpec(
            lambda repository, *, since_unix_time, limit: collect_global_cochange(
                repository,
                since_unix_time=since_unix_time,
                limit=limit,
                changes=GitCliHistory(),
            )
        ),
        "git.cochange.file": BoundedPathOperationSpec(
            lambda repository, focus_path, *, since_unix_time, limit: collect_scoped_cochange(
                repository,
                focus_path,
                since_unix_time=since_unix_time,
                limit=limit,
                changes=GitCliHistory(),
            ),
            term_message="A focus file term is required for git.cochange.file.",
            path_message="focus_path must be repository-relative.",
        ),
        "git.branch_additions": BoundedPathOperationSpec(
            lambda repository, path, *, since_unix_time, limit: collect_branch_additions(
                repository,
                path,
                since_unix_time=since_unix_time,
                limit=limit,
                history=GitCliHistory(),
                patches=GitCliHistory(),
            ),
            term_message="A Python file path is required for git.branch_additions.",
            path_message="path must be a repository-relative path without '..'.",
        ),
        "git.line_origins": LineOriginsOperationSpec(
            lambda repository, query: {
                "revision": query.revision,
                "path": query.path,
                "origins": [
                    origin.__dict__
                    if hasattr(origin, "__dict__")
                    else {
                        "path": origin.path,
                        "line": origin.line,
                        "text": origin.text,
                        "origin_commit": origin.origin_commit,
                        "status": origin.status,
                        "revision": origin.revision,
                        "source_line": origin.source_line,
                        "source_span": origin.source_span,
                    }
                    for origin in GitCliHistory().line_origins(
                        repository, query.path, query.revision, query.lines
                    )
                ],
            }
        ),
        "python.variable_cluster": VariableClusterOperationSpec(
            cluster_analyzer=find_variable_cluster,
            occurrence_analyzer=find_variable_occurrences,
        ),
        "python.object_lifecycle": LifecycleOperationSpec(find_object_lifecycle),
        "python.carrier_guards": CarrierGuardsOperationSpec(find_carrier_guards),
        "python.external_field_rules": OperationSpec(
            find_external_field_rules,
            requires_term=True,
            term_message="A carrier name is required for python.external_field_rules.",
        ),
        "python.external_field_rules.history": BoundedTermOperationSpec(
            lambda repository, carrier, *, since_unix_time, limit: find_external_field_rules(
                repository,
                carrier,
                since_unix_time=since_unix_time,
                limit=limit,
            ),
            term_message="A carrier name is required for python.external_field_rules.history.",
        ),
        "git.cochange.pair": BoundedPairOperationSpec(
            lambda repository,
            *,
            left_path,
            right_path,
            since_unix_time,
            limit: collect_pair_cochange(
                repository,
                left_path,
                right_path,
                since_unix_time=since_unix_time,
                limit=limit,
                changes=GitCliHistory(),
            ),
        ),
        "python.inventory": OperationSpec(inventory_python),
        "python.names": OperationSpec(
            find_names, requires_term=True, term_message="A term is required for python.names."
        ),
        "python.neighborhood": OperationSpec(
            find_python_neighborhood,
            requires_term=True,
            term_message="A seed is required for python.neighborhood.",
        ),
        "python.neighborhood.structural": OperationSpec(
            find_structural_neighborhood,
            requires_term=True,
            term_message="A seed is required for python.neighborhood.structural.",
        ),
        "python.neighborhood.historical": BoundedTermOperationSpec(
            find_historical_neighborhood,
            term_message="A seed is required for python.neighborhood.historical.",
        ),
        "python.neighborhood.behavioral": OperationSpec(
            find_behavioral_neighborhood,
            requires_term=True,
            term_message="A seed is required for python.neighborhood.behavioral.",
            requires_git_repository=True,
            catches_value_error=False,
        ),
        "python.seed_evidence": OperationSpec(
            project_python_neighborhood,
            requires_term=True,
            term_message="A seed is required for python.seed_evidence.",
        ),
        "python.graph_topology": OperationSpec(build_python_import_graph),
        "python.discriminations": OperationSpec(
            find_type_discriminations,
            requires_term=True,
            term_message="A term is required for python.discriminations.",
        ),
        "python.tests": OperationSpec(
            find_tests_for_symbol,
            requires_term=True,
            term_message="A term is required for python.tests.",
        ),
        "python.imports": OperationSpec(import_python),
        "python.complexity": OperationSpec(analyze_python_complexity, catches_value_error=False),
        "python.literals": OperationSpec(find_repeated_literals),
        "python.groups": OperationSpec(find_repeated_groups),
        "python.primitive_density": OperationSpec(analyze_primitive_density),
        "python.duplicates": OperationSpec(find_duplicate_helpers),
        "python.duplicates.compact": CompactDuplicateOperationSpec(compact_duplicate_helpers),
    }
)


@dataclass(frozen=True, slots=True)
class _TypedToolDescriptor:
    operation: str
    name: str
    title: str
    description: str


_TYPED_TOOL_DESCRIPTORS = (
    _TypedToolDescriptor(
        "python.inventory",
        "python_inventory",
        "Inventory Python files",
        "List tracked Python files and report parse health for a repository.",
    ),
    _TypedToolDescriptor(
        "git.history",
        "git_history",
        "Read bounded Git history",
        "Return bounded Git history after a positive timestamp, capped by limit.",
    ),
    _TypedToolDescriptor(
        "git.line_origins",
        "git_line_origins",
        "Find Git line origins",
        "Find line origins at a Git revision for a repository-relative path and line list.",
    ),
    _TypedToolDescriptor(
        "python.names",
        "python_names",
        "Find Python names",
        "Find definitions and uses of a Python symbol in a repository.",
    ),
    _TypedToolDescriptor(
        "git.cochange.pair",
        "git_cochange_pair",
        "Compare two co-changing files",
        "Compare co-change evidence for two repository-relative paths within bounded history.",
    ),
    _TypedToolDescriptor(
        "python.imports",
        "python_imports",
        "Find Python imports",
        "List imports, imported modules, and imported names in tracked Python files.",
    ),
    _TypedToolDescriptor(
        "python.graph_topology",
        "python_graph_topology",
        "Map Python import topology",
        "Build a deterministic Python import graph and report its topology.",
    ),
    _TypedToolDescriptor(
        "python.complexity",
        "python_complexity",
        "Analyze Python complexity",
        "Measure cyclomatic complexity in tracked Python files.",
    ),
    _TypedToolDescriptor(
        "python.design_snapshot",
        "python_design_snapshot",
        "Request Python design-state evidence",
        "Snapshot one Python function from the working tree or a resolved Git commit.",
    ),
    _TypedToolDescriptor(
        "python.design_snapshots",
        "python_design_snapshots",
        "Snapshot selected Python functions",
        "Snapshot 1–16 exact functions from working-tree bytes or one resolved Git commit.",
    ),
    _TypedToolDescriptor(
        "python.compare_design_snapshots",
        "python_compare_design_snapshots",
        "Compare captured design-state reports",
        "Compare structural counts for one complete, matching target in captured batch reports.",
    ),
    _TypedToolDescriptor(
        "python.function_profile",
        "python_function_profile",
        "Profile an exact Python function",
        "Combine complexity and primitive density for one tracked Python function or method.",
    ),
    _TypedToolDescriptor(
        "python.function_profiles",
        "python_function_profiles",
        "Profile selected Python functions",
        "Combine evidence for up to 16 exact tracked Python functions or methods.",
    ),
    _TypedToolDescriptor(
        "python.class_profile",
        "python_class_profile",
        "Profile an exact Python class",
        "Report declared-field density and bounded direct method profiles for one tracked class.",
    ),
    _TypedToolDescriptor(
        "python.structural_complexity",
        "python_structural_complexity",
        "Measure Python structural complexity",
        "Count operands, operations, or structural paths in tracked Python functions.",
    ),
    _TypedToolDescriptor(
        "python.literals",
        "python_literals",
        "Find repeated Python literals",
        "Find repeated literals in tracked Python files.",
    ),
    _TypedToolDescriptor(
        "python.groups",
        "python_groups",
        "Find repeated Python groups",
        "Find repeated code groups in tracked Python files.",
    ),
    _TypedToolDescriptor(
        "python.primitive_density",
        "python_primitive_density",
        "Measure Python primitive density",
        "Measure annotated primitive versus specialized types in tracked Python files.",
    ),
    _TypedToolDescriptor(
        "python.duplicates",
        "python_duplicates",
        "Find duplicate Python helpers",
        "Find duplicate helper implementations in tracked Python files.",
    ),
    _TypedToolDescriptor(
        "git.snapshot",
        "git_snapshot",
        "Inspect Git snapshot",
        "Describe the current tracked Git snapshot and working tree state.",
    ),
    _TypedToolDescriptor(
        "git.distributions",
        "git_distributions",
        "Inspect Git distributions",
        "Summarize the distribution of commits and changes in repository history.",
    ),
    _TypedToolDescriptor(
        "git.hotspots",
        "git_hotspots",
        "Inspect Git hotspots",
        "Identify Git hotspots: repository files with concentrated historical change activity.",
    ),
    _TypedToolDescriptor(
        "git.cochange",
        "git_cochange",
        "Inspect Git co-change",
        "Find bounded co-change relationships among repository files.",
    ),
    _TypedToolDescriptor(
        "git.topic", "git_topic", "Describe a Git topic", "Describe a commit topic."
    ),
    _TypedToolDescriptor(
        "git.topic_hunks",
        "git_topic_hunks",
        "Inspect topic hunks",
        "Collect changed hunks for a commit topic.",
    ),
    _TypedToolDescriptor(
        "git.topic_walk",
        "git_topic_walk",
        "Walk a Git topic",
        "Walk bounded history related to a commit topic.",
    ),
    _TypedToolDescriptor(
        "git.topic_family",
        "git_topic_family",
        "Find a Git topic family",
        "Find bounded history in a commit topic family.",
    ),
    _TypedToolDescriptor(
        "python.term_change_evidence",
        "python_term_change_evidence",
        "Find Python term change evidence",
        "Find bounded Git change evidence for a Python term.",
    ),
    _TypedToolDescriptor(
        "python.representation_inventory",
        "python_representation_inventory",
        "Inventory Python representations",
        "Inventory bounded representation evidence in a Python repository.",
    ),
    _TypedToolDescriptor(
        "git.review_packet",
        "git_review_packet",
        "Build a Git review packet",
        "Build a bounded review packet for a repository.",
    ),
    _TypedToolDescriptor(
        "git.review_packet.file",
        "git_review_packet_file",
        "Build a file review packet",
        "Build a bounded review packet focused on one repository-relative file.",
    ),
    _TypedToolDescriptor(
        "git.review_packet.files",
        "git_review_packet_files",
        "Build a multi-file review packet",
        "Build a bounded review packet focused on repository-relative files.",
    ),
    _TypedToolDescriptor(
        "git.review_packet.revision",
        "git_review_packet_revision",
        "Build a revision review packet",
        "Build a bounded review packet for a commit revision.",
    ),
    _TypedToolDescriptor(
        "git.cochange.file",
        "git_cochange_file",
        "Inspect file co-change",
        "Find bounded co-change relationships for one repository-relative file.",
    ),
    _TypedToolDescriptor(
        "git.branch_additions",
        "git_branch_additions",
        "Inspect branch additions",
        "Find bounded branch additions for one repository-relative file.",
    ),
    _TypedToolDescriptor(
        "python.variable_cluster",
        "python_variable_cluster",
        "Find a Python variable cluster",
        "Find related Python variables using a term or distinct identifier terms.",
    ),
    _TypedToolDescriptor(
        "python.object_lifecycle",
        "python_object_lifecycle",
        "Trace a Python object lifecycle",
        "Trace a bounded Python object lifecycle for a carrier name.",
    ),
    _TypedToolDescriptor(
        "python.carrier_guards",
        "python_carrier_guards",
        "Find Python carrier guards",
        "Find guards for a Python carrier, optionally scoped to a path.",
    ),
    _TypedToolDescriptor(
        "python.external_field_rules",
        "python_external_field_rules",
        "Find external field rules",
        "Find external field rules for a Python carrier.",
    ),
    _TypedToolDescriptor(
        "python.external_field_rules.history",
        "python_external_field_rules_history",
        "Find historical external field rules",
        "Find bounded historical external field rules for a Python carrier.",
    ),
    _TypedToolDescriptor(
        "python.neighborhood",
        "python_neighborhood",
        "Find a Python neighborhood",
        "Find the Python neighborhood around a seed.",
    ),
    _TypedToolDescriptor(
        "python.neighborhood.structural",
        "python_neighborhood_structural",
        "Find a structural Python neighborhood",
        "Find the structural Python neighborhood around a seed.",
    ),
    _TypedToolDescriptor(
        "python.neighborhood.historical",
        "python_neighborhood_historical",
        "Find a historical Python neighborhood",
        "Find a bounded historical Python neighborhood around a seed.",
    ),
    _TypedToolDescriptor(
        "python.neighborhood.behavioral",
        "python_neighborhood_behavioral",
        "Find a behavioral Python neighborhood",
        "Find the behavioral Python neighborhood around a seed.",
    ),
    _TypedToolDescriptor(
        "python.seed_evidence",
        "python_seed_evidence",
        "Find Python seed evidence",
        "Find evidence related to a Python seed.",
    ),
    _TypedToolDescriptor(
        "python.discriminations",
        "python_discriminations",
        "Find Python discriminations",
        "Find type discriminations for a Python term.",
    ),
    _TypedToolDescriptor(
        "python.tests",
        "python_tests",
        "Find Python tests",
        "Find tests related to a Python symbol.",
    ),
    _TypedToolDescriptor(
        "python.duplicates.compact",
        "python_duplicates_compact",
        "Compact duplicate Python helpers",
        "Return a compact duplicate-helper report for a Python repository.",
    ),
)


_TYPED_TOOL_BY_OPERATION = {
    descriptor.operation: descriptor for descriptor in _TYPED_TOOL_DESCRIPTORS
}


def _typed_tool(operation: str) -> _TypedToolDescriptor:
    return _TYPED_TOOL_BY_OPERATION[operation]


def _query(
    repository_root: str,
    term: str | None = None,
    since_unix_time: int | None = None,
    limit: int | None = None,
    left_path: str | None = None,
    right_path: str | None = None,
    terms: list[str] | tuple[str, ...] | None = None,
    detail: str | None = None,
) -> dict:
    query = {"repository_root": repository_root}
    if term is not None:
        query["term"] = term
    if terms is not None:
        query["terms"] = list(terms)
    if since_unix_time is not None:
        query["since_unix_time"] = since_unix_time
    if limit is not None:
        query["limit"] = limit
    if left_path is not None:
        query["left_path"] = left_path
    if right_path is not None:
        query["right_path"] = right_path
    if detail is not None:
        query["detail"] = detail
    return query


def _success(
    operation: str,
    repository_root: str,
    data: dict,
    term: str | None = None,
    terms: list[str] | tuple[str, ...] | None = None,
    since_unix_time: int | None = None,
    limit: int | None = None,
    left_path: str | None = None,
    right_path: str | None = None,
    detail: str | None = None,
) -> dict:
    return EvidenceEnvelope(
        operation,
        _query(
            repository_root,
            term,
            since_unix_time,
            limit,
            left_path,
            right_path,
            terms,
            detail,
        ),
        data,
    ).to_dict()


def _invalid_query(
    operation: str,
    repository_root: str,
    message: str,
    *,
    term: str | None = None,
    terms: list[str] | tuple[str, ...] | None = None,
    since_unix_time: int | None = None,
    limit: int | None = None,
    left_path: str | None = None,
    right_path: str | None = None,
    detail: str | None = None,
) -> dict:
    return {
        "schema_version": "1",
        "status": "rejected",
        "operation": operation,
        "query": _query(
            repository_root,
            term,
            since_unix_time,
            limit,
            left_path,
            right_path,
            terms,
            detail,
        ),
        "error": {
            "code": "invalid_query",
            "message": message,
        },
    }


def _not_implemented(operation: str, repository_root: str) -> dict:
    return {
        "schema_version": "1",
        "status": "rejected",
        "operation": operation,
        "query": _query(repository_root),
        "error": {
            "code": "not_implemented",
            "message": "Variable-cluster evidence has not been admitted yet.",
        },
    }


def _not_admitted(
    operation: str,
    repository_root: str,
    valid_operations: tuple[str, ...],
) -> dict:
    return {
        "schema_version": "1",
        "status": "rejected",
        "operation": operation,
        "query": _query(repository_root),
        "error": {
            "code": "not_implemented",
            "message": "No repository research capabilities have been admitted yet.",
            "correction": {
                "action": "Retry with one of the admitted operation names.",
                "valid_operations": list(valid_operations),
            },
        },
    }


def dispatch_research(
    request: ResearchRequest,
    registry: OperationRegistry,
    context: OperationContext,
) -> dict:
    """Dispatch one normalized request through an injectable registry."""
    spec = registry.find(request.operation)
    if spec is None:
        return _not_admitted(request.operation, request.repository_root, registry.names())
    return spec.execute(request, context)


def _not_a_repository(
    operation: str,
    repository_root: str,
    error: ValueError,
    term: str | None = None,
    terms: tuple[str, ...] | None = None,
    since_unix_time: int | None = None,
    limit: int | None = None,
    left_path: str | None = None,
    right_path: str | None = None,
    detail: str | None = None,
) -> dict:
    return {
        "schema_version": "1",
        "status": "rejected",
        "operation": operation,
        "query": _query(
            repository_root, term, since_unix_time, limit, left_path, right_path, terms, detail
        ),
        "error": {
            "code": "not_a_repository",
            "message": str(error),
        },
    }


def _repository_access_failed(
    operation: str,
    repository_root: str,
    error: GitFileSourceError,
    term: str | None = None,
    terms: tuple[str, ...] | None = None,
    since_unix_time: int | None = None,
    limit: int | None = None,
    left_path: str | None = None,
    right_path: str | None = None,
    detail: str | None = None,
) -> dict:
    return {
        "schema_version": "1",
        "status": "rejected",
        "operation": operation,
        "query": _query(
            repository_root, term, since_unix_time, limit, left_path, right_path, terms, detail
        ),
        "error": {
            "code": "repository_access_failed",
            "message": str(error),
            "command": list(error.command),
            "returncode": error.returncode,
            "stderr": error.stderr,
        },
    }


def _validate_history_bounds(
    operation: str,
    repository_root: str,
    since_unix_time: int | None,
    limit: int | None,
    *,
    term: str | None = None,
    left_path: str | None = None,
    right_path: str | None = None,
) -> dict | None:
    if since_unix_time is None or since_unix_time <= 0:
        return _invalid_query(
            operation,
            repository_root,
            f"A positive since_unix_time is required for {operation}.",
            term=term,
            since_unix_time=since_unix_time,
            limit=limit,
            left_path=left_path,
            right_path=right_path,
        )
    if limit is None or limit <= 0:
        return _invalid_query(
            operation,
            repository_root,
            f"A positive limit is required for {operation}.",
            term=term,
            since_unix_time=since_unix_time,
            limit=limit,
            left_path=left_path,
            right_path=right_path,
        )
    return None


def _run_operation(
    operation: str,
    repository_root: str,
    analyzer,
    *,
    term: str | None = None,
    terms: tuple[str, ...] | None = None,
    since_unix_time: int | None = None,
    limit: int | None = None,
    left_path: str | None = None,
    right_path: str | None = None,
    validation_query: dict[str, object] | None = None,
    query_detail: str | None = None,
    catches_value_error: bool = True,
    query_object: object | None = None,
    requires_git_repository: bool = False,
) -> dict:
    error_query = {
        "term": term,
        "terms": terms,
        "since_unix_time": since_unix_time,
        "limit": limit,
        "left_path": left_path,
        "right_path": right_path,
        "detail": query_detail,
        **(validation_query or {}),
    }
    try:
        path = Path(repository_root)
        repository = GitRepository(path) if requires_git_repository else path
        if query_object is not None:
            report = analyzer(repository, query_object)
        elif term is not None:
            report = analyzer(repository, term)
        elif since_unix_time is not None or limit is not None:
            report = analyzer(repository, since_unix_time=since_unix_time, limit=limit)
        else:
            report = analyzer(repository)
    except (GitHistoryValidationError, InvalidBehavioralSeed) as error:
        return _invalid_query(operation, repository_root, str(error), **error_query)
    except InvalidGitRepository as error:
        return _not_a_repository(operation, repository_root, error, **error_query)
    except ValueError as error:
        if catches_value_error:
            return _not_a_repository(operation, repository_root, error, **error_query)
        raise
    except GitFileSourceError as error:
        return _repository_access_failed(
            operation,
            repository_root,
            error,
            term,
            terms,
            since_unix_time,
            limit,
            left_path,
            right_path,
            query_detail,
        )

    data = report.to_dict() if hasattr(report, "to_dict") else report
    return _success(
        operation,
        repository_root,
        data,
        term,
        terms,
        since_unix_time,
        limit,
        left_path,
        right_path,
        query_detail,
    )


def _run_bounded(
    operation: str,
    repository_root: str,
    analyzer,
    *,
    since_unix_time: int | None,
    limit: int | None,
    term: str | None = None,
    query_object: object | None = None,
) -> dict:
    rejection = _validate_history_bounds(
        operation, repository_root, since_unix_time, limit, term=term
    )
    if rejection is not None:
        return rejection
    return _run_operation(
        operation,
        repository_root,
        analyzer,
        term=term,
        since_unix_time=since_unix_time,
        limit=limit,
        query_object=query_object,
    )


def _run_snapshot(
    operation: str,
    repository_root: str,
    analyzer,
    query_object: object,
    query: dict[str, object],
) -> dict:
    try:
        result = _run_operation(
            operation,
            repository_root,
            analyzer,
            query_object=query_object,
            requires_git_repository=True,
        )
    except SnapshotSourceError as error:
        return {
            **_invalid_query(operation, repository_root, str(error)),
            "query": query,
            "error": error.to_dict(),
        }
    return {**result, "query": query}


def create_server() -> FastMCP:
    server = FastMCP(
        name="otter-kr",
        instructions=(
            "Research source repositories using deterministic evidence. "
            "Prefer the operation-specific typed tools; use the compatibility research router "
            "only when no typed tool matches the request. "
            "Use the returned locations and counts as evidence; reserve semantic conclusions "
            "for your own reasoning."
        ),
    )

    @server.tool(
        name="research",
        title="Research a repository",
        annotations=ToolAnnotations(
            readOnlyHint=True,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )
    def research(
        repository_root: str,
        operation: Annotated[
            str,
            Field(
                description=(
                    "Compatibility router: prefer the matching operation-specific typed tool. "
                    "If no typed tool matches, choose one admitted operation from the enum and "
                    "provide only its operation-specific fields."
                ),
                json_schema_extra={"enum": list(OPERATION_REGISTRY.names())},
            ),
        ],
        term: str | None = None,
        terms: list[str] | None = None,
        since_unix_time: int | None = None,
        limit: int | None = None,
        left_path: str | None = None,
        right_path: str | None = None,
        path: str | None = None,
        lines: list[int] | None = None,
        paths: list[str] | None = None,
        detail: str | None = None,
    ) -> dict:
        """Compatibility router for callers that cannot use an operation-specific typed tool.

        Prefer the matching typed tool whenever one is available. Choose one admitted operation
        and provide only the fields it needs.

        The repository_root is the repository to inspect. The operation enum is authoritative.
        Use term for a symbol, seed, carrier, commit reference, or the focus path required by
        git.cochange.file, git.review_packet.file, and git.branch_additions. Use path for
        python.carrier_guards and git.line_origins. Use paths for git.review_packet.files.

        Bounded Git operations require both since_unix_time (positive Unix timestamp) and limit
        (positive result cap): git.history, git.snapshot, git.distributions, git.hotspots,
        git.cochange, git.cochange.file, git.cochange.pair, git.branch_additions,
        git.review_packet, git.review_packet.file, git.review_packet.files,
        git.review_packet.revision, git.topic_walk, and git.topic_family.

        Term-based operations require term: git.topic, git.topic_hunks, git.topic_walk,
        git.topic_family, python.names, python.neighborhood, python.neighborhood.structural,
        python.neighborhood.historical, python.neighborhood.behavioral, python.seed_evidence,
        python.discriminations, python.tests, python.external_field_rules, and
        python.external_field_rules.history. git.line_origins requires term as the revision,
        path, and at least one line. git.cochange.pair requires left_path and right_path.
        python.variable_cluster accepts either term or 2–8 distinct Python identifiers in terms.
        python.duplicates.compact accepts detail='compact' when detail is supplied.

        If a request is rejected, use the structured error message and correction information to
        repair the request and retry; do not invent an unsupported operation or field shape.
        """

        request = ResearchRequest.create(
            repository_root,
            operation,
            term=term,
            terms=terms,
            since_unix_time=since_unix_time,
            limit=limit,
            left_path=left_path,
            right_path=right_path,
            path=path,
            lines=lines,
            paths=paths,
            detail=detail,
        )
        validation_query = {
            name: value
            for name, value in (
                ("term", request.term),
                ("since_unix_time", request.since_unix_time),
                ("limit", request.limit),
                ("left_path", request.left_path),
                ("right_path", request.right_path),
            )
            if value is not None
        }

        def run(analyzer, **kwargs):
            return _run_operation(
                request.operation,
                request.repository_root,
                analyzer,
                validation_query=validation_query,
                query_detail=request.detail,
                **kwargs,
            )

        context = OperationContext(
            run=_run_operation,
            query_run=run,
            bounded=_run_bounded,
            reject=_invalid_query,
            unimplemented=_not_implemented,
        )
        return dispatch_research(request, OPERATION_REGISTRY, context)

    def read_only_tool(descriptor: _TypedToolDescriptor):
        return server.tool(
            name=descriptor.name,
            title=descriptor.title,
            description=descriptor.description,
            annotations=ToolAnnotations(
                readOnlyHint=True,
                idempotentHint=True,
                openWorldHint=False,
            ),
        )

    @read_only_tool(_typed_tool("python.inventory"))
    def python_inventory(repository_root: str) -> dict:
        """List tracked Python files and report parse health for a repository."""
        return research(repository_root, _typed_tool("python.inventory").operation)

    @read_only_tool(_typed_tool("git.history"))
    def git_history(repository_root: str, since_unix_time: int, limit: int) -> dict:
        """Return bounded Git history after a positive timestamp, capped by limit."""
        return research(
            repository_root,
            _typed_tool("git.history").operation,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.line_origins"))
    def git_line_origins(
        repository_root: str,
        revision: str,
        path: str,
        lines: list[int],
    ) -> dict:
        """Find line origins at a Git revision for a repository-relative path and line list."""
        return research(
            repository_root,
            _typed_tool("git.line_origins").operation,
            term=revision,
            path=path,
            lines=lines,
        )

    @read_only_tool(_typed_tool("python.names"))
    def python_names(repository_root: str, term: str) -> dict:
        """Find definitions and uses of a Python symbol in a repository."""
        return research(repository_root, _typed_tool("python.names").operation, term=term)

    @read_only_tool(_typed_tool("git.cochange.pair"))
    def git_cochange_pair(
        repository_root: str,
        left_path: str,
        right_path: str,
        since_unix_time: int,
        limit: int,
    ) -> dict:
        """Compare co-change evidence for two repository-relative paths within bounded history."""
        return research(
            repository_root,
            _typed_tool("git.cochange.pair").operation,
            left_path=left_path,
            right_path=right_path,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("python.imports"))
    def python_imports(repository_root: str) -> dict:
        """List imported modules and imported names in tracked Python files."""
        return research(repository_root, _typed_tool("python.imports").operation)

    @read_only_tool(_typed_tool("python.graph_topology"))
    def python_graph_topology(repository_root: str) -> dict:
        """Build a deterministic Python import graph and report its topology."""
        return research(repository_root, _typed_tool("python.graph_topology").operation)

    @read_only_tool(_typed_tool("python.complexity"))
    def python_complexity(repository_root: str) -> dict:
        """Measure cyclomatic complexity in tracked Python files."""
        return research(repository_root, _typed_tool("python.complexity").operation)

    @read_only_tool(_typed_tool("python.design_snapshot"))
    def python_design_snapshot(
        repository_root: str, path: str, qualified_name: str, revision: str | None = None
    ) -> dict:
        """Capture one function from working-tree bytes or an immutable Git commit."""
        query = {
            "repository_root": repository_root,
            "path": path,
            "qualified_name": qualified_name,
        }
        if revision is not None:
            query["revision"] = revision
        operation = _typed_tool("python.design_snapshot").operation
        try:
            if not Path(repository_root).is_absolute():
                raise ValueError("repository_root must be an absolute path.")
            target = FunctionTarget(path, qualified_name)
            if revision is not None and not revision.strip():
                raise ValueError("revision must be non-empty when supplied.")
        except ValueError as error:
            return {**_invalid_query(operation, repository_root, str(error)), "query": query}
        analyzer = (
            snapshot_python_function
            if revision is None
            else partial(snapshot_committed_function, revision=revision)
        )
        return _run_snapshot(operation, repository_root, analyzer, target, query)

    @read_only_tool(_typed_tool("python.design_snapshots"))
    def python_design_snapshots(
        repository_root: str,
        targets: Annotated[
            list[FunctionTarget], Field(min_length=1, max_length=MAX_SNAPSHOT_TARGETS)
        ],
        revision: str | None = None,
    ) -> dict:
        """Snapshot an explicit scope from the working tree or one resolved commit."""
        operation = _typed_tool("python.design_snapshots").operation
        query = {"repository_root": repository_root, "targets": [asdict(t) for t in targets]}
        if revision is not None:
            query["revision"] = revision
        try:
            if not Path(repository_root).is_absolute():
                raise ValueError("repository_root must be an absolute path.")
            selection = SnapshotSelection(tuple(targets))
            if revision is not None and not revision.strip():
                raise ValueError("revision must be non-empty when supplied.")
        except ValueError as error:
            return {**_invalid_query(operation, repository_root, str(error)), "query": query}
        analyzer = (
            snapshot_python_functions
            if revision is None
            else partial(snapshot_committed_functions, revision=revision)
        )
        return _run_snapshot(operation, repository_root, analyzer, selection, query)

    @read_only_tool(_typed_tool("python.compare_design_snapshots"))
    def python_compare_design_snapshots(before: dict, after: dict) -> dict:
        """Compare one complete target from matching captured Python scopes."""
        operation = _typed_tool("python.compare_design_snapshots").operation
        try:
            data = compare_design_snapshots(before, after)
        except SnapshotComparisonError as error:
            return {
                "schema_version": "1",
                "status": "rejected",
                "operation": operation,
                "query": {},
                "error": error.to_dict(),
            }
        return EvidenceEnvelope(operation, {}, data).to_dict()

    @read_only_tool(_typed_tool("python.function_profile"))
    def python_function_profile(repository_root: str, path: str, qualified_name: str) -> dict:
        """Profile one function by its repository-relative path and qualified name."""
        operation = _typed_tool("python.function_profile").operation
        query = {**_query(repository_root), "path": path, "qualified_name": qualified_name}
        try:
            target = FunctionTarget(path, qualified_name)
        except ValueError as error:
            return {**_invalid_query(operation, repository_root, str(error)), "query": query}
        result = _run_operation(
            operation, repository_root, profile_python_function, query_object=target
        )
        return {**result, "query": query}

    @read_only_tool(_typed_tool("python.function_profiles"))
    def python_function_profiles(
        repository_root: str,
        targets: Annotated[list[FunctionTarget], Field(min_length=1, max_length=16)],
    ) -> dict:
        """Profile exact functions by repository-relative path and qualified name."""
        operation = _typed_tool("python.function_profiles").operation
        query = {
            **_query(repository_root),
            "targets": [asdict(target) for target in targets],
        }
        result = _run_operation(
            operation, repository_root, profile_python_functions, query_object=targets
        )
        return {**result, "query": query}

    @read_only_tool(_typed_tool("python.class_profile"))
    def python_class_profile(
        repository_root: str,
        path: str,
        qualified_name: str,
        limit: Annotated[int, Field(ge=1, le=16)] = 8,
    ) -> dict:
        """Profile a class by path and qualified name, showing up to limit direct methods."""
        operation = _typed_tool("python.class_profile").operation
        query = {
            **_query(repository_root, limit=limit),
            "path": path,
            "qualified_name": qualified_name,
        }
        try:
            target = FunctionTarget(path, qualified_name)
        except ValueError as error:
            return {**_invalid_query(operation, repository_root, str(error)), "query": query}
        result = _run_operation(
            operation,
            repository_root,
            profile_python_class,
            query_object=ClassProfileQuery(target, limit),
        )
        return {**result, "query": query}

    @read_only_tool(_typed_tool("python.structural_complexity"))
    def python_structural_complexity(repository_root: str, measure: str) -> dict:
        """Count operands, operations, or structural paths in tracked Python functions."""
        operation = _typed_tool("python.structural_complexity").operation
        query = {**_query(repository_root), "measure": measure}
        if supports_structural_measure(measure):
            result = _run_operation(
                operation,
                repository_root,
                analyze_python_structural_complexity,
                query_object=measure,
            )
            return {**result, "query": query}
        return {
            "schema_version": "1",
            "status": "rejected",
            "operation": operation,
            "query": query,
            "error": {
                "code": "unsupported_measure",
                "message": f"Structural complexity measure '{measure}' is not admitted yet.",
            },
        }

    @read_only_tool(_typed_tool("python.literals"))
    def python_literals(repository_root: str) -> dict:
        """Find repeated literals in tracked Python files."""
        return research(repository_root, _typed_tool("python.literals").operation)

    @read_only_tool(_typed_tool("python.groups"))
    def python_groups(repository_root: str) -> dict:
        """Find repeated code groups in tracked Python files."""
        return research(repository_root, _typed_tool("python.groups").operation)

    @read_only_tool(_typed_tool("python.primitive_density"))
    def python_primitive_density(repository_root: str) -> dict:
        """Measure annotated primitive versus specialized types in tracked Python files."""
        return research(repository_root, _typed_tool("python.primitive_density").operation)

    @read_only_tool(_typed_tool("python.duplicates"))
    def python_duplicates(repository_root: str) -> dict:
        """Find duplicate helper implementations in tracked Python files."""
        return research(repository_root, _typed_tool("python.duplicates").operation)

    @read_only_tool(_typed_tool("git.snapshot"))
    def git_snapshot(repository_root: str) -> dict:
        """Describe the current tracked Git snapshot and working tree state."""
        return research(repository_root, _typed_tool("git.snapshot").operation)

    @read_only_tool(_typed_tool("git.distributions"))
    def git_distributions(repository_root: str) -> dict:
        """Summarize the distribution of commits and changes in repository history."""
        return research(repository_root, _typed_tool("git.distributions").operation)

    @read_only_tool(_typed_tool("git.hotspots"))
    def git_hotspots(repository_root: str, since_unix_time: int, limit: int) -> dict:
        """Identify Git hotspots: repository files with concentrated historical change activity."""
        return research(
            repository_root,
            _typed_tool("git.hotspots").operation,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.cochange"))
    def git_cochange(repository_root: str, since_unix_time: int, limit: int) -> dict:
        """Find bounded co-change relationships among repository files."""
        return research(
            repository_root,
            _typed_tool("git.cochange").operation,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.topic"))
    def git_topic(repository_root: str, commit: str) -> dict:
        """Describe a commit topic."""
        return research(repository_root, _typed_tool("git.topic").operation, term=commit)

    @read_only_tool(_typed_tool("git.topic_hunks"))
    def git_topic_hunks(repository_root: str, commit: str) -> dict:
        """Collect changed hunks for a commit topic."""
        return research(repository_root, _typed_tool("git.topic_hunks").operation, term=commit)

    @read_only_tool(_typed_tool("git.topic_walk"))
    def git_topic_walk(repository_root: str, commit: str, since_unix_time: int, limit: int) -> dict:
        """Walk bounded history related to a commit topic."""
        return research(
            repository_root,
            _typed_tool("git.topic_walk").operation,
            term=commit,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.topic_family"))
    def git_topic_family(
        repository_root: str, commit: str, since_unix_time: int, limit: int
    ) -> dict:
        """Find bounded history in a commit topic family."""
        return research(
            repository_root,
            _typed_tool("git.topic_family").operation,
            term=commit,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("python.term_change_evidence"))
    def python_term_change_evidence(
        repository_root: str, term: str, since_unix_time: int, limit: int
    ) -> dict:
        """Find bounded Git change evidence for a Python term."""
        return research(
            repository_root,
            _typed_tool("python.term_change_evidence").operation,
            term=term,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("python.representation_inventory"))
    def python_representation_inventory(
        repository_root: str, since_unix_time: int, limit: int
    ) -> dict:
        """Inventory bounded representation evidence in a Python repository."""
        return research(
            repository_root,
            _typed_tool("python.representation_inventory").operation,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.review_packet"))
    def git_review_packet(repository_root: str, since_unix_time: int, limit: int) -> dict:
        """Build a bounded review packet for a repository."""
        return research(
            repository_root,
            _typed_tool("git.review_packet").operation,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.review_packet.file"))
    def git_review_packet_file(
        repository_root: str, path: str, since_unix_time: int, limit: int
    ) -> dict:
        """Build a bounded review packet focused on one repository-relative file."""
        return research(
            repository_root,
            _typed_tool("git.review_packet.file").operation,
            term=path,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.review_packet.files"))
    def git_review_packet_files(
        repository_root: str, paths: list[str], since_unix_time: int, limit: int
    ) -> dict:
        """Build a bounded review packet focused on repository-relative files."""
        return research(
            repository_root,
            _typed_tool("git.review_packet.files").operation,
            paths=paths,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.review_packet.revision"))
    def git_review_packet_revision(
        repository_root: str, revision: str, since_unix_time: int, limit: int
    ) -> dict:
        """Build a bounded review packet for a commit revision."""
        return research(
            repository_root,
            _typed_tool("git.review_packet.revision").operation,
            term=revision,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.cochange.file"))
    def git_cochange_file(
        repository_root: str, path: str, since_unix_time: int, limit: int
    ) -> dict:
        """Find bounded co-change relationships for one repository-relative file."""
        return research(
            repository_root,
            _typed_tool("git.cochange.file").operation,
            term=path,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("git.branch_additions"))
    def git_branch_additions(
        repository_root: str, path: str, since_unix_time: int, limit: int
    ) -> dict:
        """Find bounded branch additions for one repository-relative file."""
        return research(
            repository_root,
            _typed_tool("git.branch_additions").operation,
            term=path,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("python.variable_cluster"))
    def python_variable_cluster(
        repository_root: str,
        term: str | None = None,
        terms: list[str] | None = None,
    ) -> dict:
        """Find related Python variables using a term or distinct identifier terms."""
        return research(
            repository_root,
            _typed_tool("python.variable_cluster").operation,
            term=term,
            terms=terms,
        )

    @read_only_tool(_typed_tool("python.object_lifecycle"))
    def python_object_lifecycle(
        repository_root: str,
        carrier: str,
        since_unix_time: int | None = None,
        limit: int | None = None,
    ) -> dict:
        """Trace a bounded Python object lifecycle for a carrier name."""
        return research(
            repository_root,
            _typed_tool("python.object_lifecycle").operation,
            term=carrier,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("python.carrier_guards"))
    def python_carrier_guards(repository_root: str, carrier: str, path: str | None = None) -> dict:
        """Find guards for a Python carrier, optionally scoped to a path."""
        return research(
            repository_root,
            _typed_tool("python.carrier_guards").operation,
            term=carrier,
            path=path,
        )

    @read_only_tool(_typed_tool("python.external_field_rules"))
    def python_external_field_rules(repository_root: str, carrier: str) -> dict:
        """Find external field rules for a Python carrier."""
        return research(
            repository_root, _typed_tool("python.external_field_rules").operation, term=carrier
        )

    @read_only_tool(_typed_tool("python.external_field_rules.history"))
    def python_external_field_rules_history(
        repository_root: str, carrier: str, since_unix_time: int, limit: int
    ) -> dict:
        """Find bounded historical external field rules for a Python carrier."""
        return research(
            repository_root,
            _typed_tool("python.external_field_rules.history").operation,
            term=carrier,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("python.neighborhood"))
    def python_neighborhood(repository_root: str, seed: str) -> dict:
        """Find the Python neighborhood around a seed."""
        return research(repository_root, _typed_tool("python.neighborhood").operation, term=seed)

    @read_only_tool(_typed_tool("python.neighborhood.structural"))
    def python_neighborhood_structural(repository_root: str, seed: str) -> dict:
        """Find the structural Python neighborhood around a seed."""
        return research(
            repository_root, _typed_tool("python.neighborhood.structural").operation, term=seed
        )

    @read_only_tool(_typed_tool("python.neighborhood.historical"))
    def python_neighborhood_historical(
        repository_root: str, seed: str, since_unix_time: int, limit: int
    ) -> dict:
        """Find a bounded historical Python neighborhood around a seed."""
        return research(
            repository_root,
            _typed_tool("python.neighborhood.historical").operation,
            term=seed,
            since_unix_time=since_unix_time,
            limit=limit,
        )

    @read_only_tool(_typed_tool("python.neighborhood.behavioral"))
    def python_neighborhood_behavioral(repository_root: str, seed: str) -> dict:
        """Find the behavioral Python neighborhood around a seed."""
        return research(
            repository_root, _typed_tool("python.neighborhood.behavioral").operation, term=seed
        )

    @read_only_tool(_typed_tool("python.seed_evidence"))
    def python_seed_evidence(repository_root: str, seed: str) -> dict:
        """Find evidence related to a Python seed."""
        return research(repository_root, _typed_tool("python.seed_evidence").operation, term=seed)

    @read_only_tool(_typed_tool("python.discriminations"))
    def python_discriminations(repository_root: str, term: str) -> dict:
        """Find type discriminations for a Python term."""
        return research(repository_root, _typed_tool("python.discriminations").operation, term=term)

    @read_only_tool(_typed_tool("python.tests"))
    def python_tests(repository_root: str, term: str) -> dict:
        """Find tests related to a Python symbol."""
        return research(repository_root, _typed_tool("python.tests").operation, term=term)

    @read_only_tool(_typed_tool("python.duplicates.compact"))
    def python_duplicates_compact(repository_root: str, detail: str | None = None) -> dict:
        """Return a compact duplicate-helper report for a Python repository."""
        return research(
            repository_root,
            _typed_tool("python.duplicates.compact").operation,
            detail=detail,
        )

    return server


mcp = create_server()


def main() -> None:
    """Run the MCP server over stdio."""
    mcp.run()


if __name__ == "__main__":
    main()
