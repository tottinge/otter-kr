# Retire obsolete implementation paths

Preflight base: `a08bcd5`. The working tree was clean. The complete baseline passed
1,580 tests. Scope is the three remnants identified in the preceding design review;
no source-collector or annotation work is part of this batch.

## Removed responsibilities

- Retire `match_hunk_candidates`, its `include_unmatched` flag, and the alternate
  synthetic unmatched-match branch. Only its own test called it. The production
  family traversal still calculates and reports unmatched topic hunks separately.
  Keep the live match record's serialized fields, including `status`.
- Retire additional-map merging from `OperationRegistry`. Production builds one
  mapping from the authoritative catalog. Keep immutable capture, stable name order,
  registry injection, and the catalog's duplicate-operation/tool-name validation.
- Retire the dedicated `OperationContext.unimplemented` callback and its server
  helper. Missing variable-cluster selectors are malformed requests to an admitted
  operation. Reject them through the existing `invalid_query` path. Unknown operation
  names retain `not_implemented`, with a message naming the unadmitted operation and
  the existing valid-operation correction.

## Behavior and test evidence

Before production changes, three frontend cases failed on the old rejection behavior:
unknown-operation wording and missing-selector classification through both typed and
compatibility tools. These are intentional error-contract corrections. Dead-path
removal is refactoring, not a separately claimed strict TDD feature cycle.

Retire tests whose only purpose was preserving the removed mode or merge protocol.
Retain meaningful no-match coverage through `match_hunks`, and characterize registry
ownership by mutating the caller's mapping after construction. Existing family tests
protect real unmatched-hunk reporting. Withdrawing the unused context constructor
argument initially exposed positional constructors in contract fixtures: the first
full run failed 60 cases (58 constructor-related cases and two old error-code assertions).
Consolidate fixture construction in `tests.support.operation_context`, with named active
roles and the original fallback callbacks. Update both omitted and explicit-null selector
expectations to the authorized `invalid_query` correction. No successful-operation
assertions are weakened.

Post-slice review covers the production family caller, registry construction and
catalog validation, both MCP transports, execution contexts, and their direct tests.
The current successful-result contracts and tool schemas remain unchanged. The
obsolete names and placeholder messages have no remaining source/test references.
No additional cleanup was selected. No stdio support server was started.

Verification uses the full pytest suite, `ruff check --no-cache .`,
`ruff format --check --no-cache .`, and `git diff --check`. No untracked deletion
is required: this record is an intentional new documentation file.
