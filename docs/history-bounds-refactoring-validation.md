# Admit and consolidate history bounds

Baseline: `d7095bd` on main. Scope: mandatory bounded operation admission in the
registry/server, including the multi-file review request. This is an intentional
admission fix followed by a refactoring of the corrected design. It does not
change every history analyzer's separate defensive or adapter-level validation.

## Fix first

Six public regression cases were added before production edits: absent bounds,
missing time, missing limit, zero time, zero limit, and negative bounds. All failed
because multi-file review reached repository analysis and returned not_a_repository
for a missing repository instead of rejecting the invalid query first. The same
bypass caused the malformed-input exception difference recorded in Command validation.

The minimal fix routes ReviewPacketFilesOperationSpec through the existing bounded
execution boundary. Its path admission still runs first. Invalid bounds now return
invalid_query before analyzer/repository effects, with time checked before limit,
operation-specific wording, and the supplied bounds echoed in the query. The full
suite passed 559 tests after this fix, before the representation changed.

Fifteen additional characterization cases passed against that corrected incumbent:
six shared-runner cases protect precedence and raw request echoes; nine path/pair
factory cases protect missing, invalid and equal paths taking precedence over bounds.
Existing tests also protect rejection before repository resolution and valid analyzer
arguments. Optional-history behavior remains under its existing operation owners.

## Refactor while green

HistoryBounds now owns the positive time/limit invariant and its argument projection.
The operation name is construction-only error context (InitVar), not stored value
state. BoundedPathQuery and BoundedPairQuery carry the admitted value rather than
two independent integer fields. Their factories retain path-specific admission.
Each executor prepares the bounds projection once and reuses it for command binding
and metadata; these are independent uses of the same admitted values.

The server's sole caller of _validate_history_bounds was _run_bounded. The obsolete
helper is removed; _run_bounded constructs HistoryBounds and translates a failed
construction into the existing rejection envelope. This gathers three independent
positivity-check implementations and the repeated argument projection into one owner.
It adds validated construction and a named projection, rather than retaining the
old checks behind the value object. Transport inputs remain optional until admission.

Compared with the minimally corrected incumbent, complete affected-module AST counts
(registry and server, including new code) change from 44 to 39 if sites and 22 to 18
boolean expressions. Calls rise from 532 to 536 and attributes from 353 to 356;
classes rise 23 to 24 and functions 90 to 91. Added construction/projection calls
replace existing validation and forwarding responsibilities. These are syntax-site
observations, not whole-system semantic operator/operand/path totals or a virtue score.

Unique, Developed and Coherent improve through one admitted-bounds concept. Simple
benefits from removing repeated invariant decisions and rejection assembly; construction,
projection and exception translation remain real costs. Clear/Easy are reviewer judgments:
a change to mandatory request positivity now has one admission owner. Brief improves at
the repeated validation boundaries, while explicit construction remains visible.
Working is supported by regression, characterization and full-suite evidence.

## Test refactoring and review

Two existing factory tests compared queries with a second invocation of their old
raw-field constructor. Their representation changed intentionally. The tests now
assert admitted path values and a hand-written bounds projection instead of rebuilding
the expected carrier. No expected public response was changed to accommodate extraction.

The final suite passes 574 tests with
`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider`.
Ruff lint/format and git diff --check pass. Scoped review covers all static callers
of both query factories and the removed helper, command argument binding, public
rejections, and existing optional-history cases. The Git adapter's additional 5000
limit ceiling is distinct and remains unchanged. No support server was started.

This validation record is the sole new path and is intended for addition. The other
five paths are modifications to registry, server, frontend tests, registry tests and
dispatch tests. No ignore/delete decision or unrelated refactoring is included.
Commit and push require separate user approval.
