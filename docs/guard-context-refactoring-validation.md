# Correct and consolidate guard context

Baseline: `75de182` on main. Scope: lifecycle and variable-occurrence guard/scope
traversal and their serialized evidence. This is a bug fix followed by a
behavior-preserving refactoring, not a claim that the complete change preserves
the defective baseline behavior.

## Fix before refactoring

The original variable-occurrence algorithm assigned nested body guards depth 1
where lifecycle assigned depth 2. Its else construction happened while the body
guard was still on the stack, so changing only the depth expression would have
introduced a new else-depth error.

The nested-body/else regression was added before production edits. It failed on
`('inner', 'body', 1)` versus the required `('inner', 'body', 2)`. The minimal fix
made depth enclosing-count plus one and popped the body context before constructing
the else context. The complete suite then passed 547 tests.

The intended observable change is correct nesting depth for variable-occurrence
and variable-cluster evidence. Existing report fields, guard order, branch labels,
source expressions, scope naming, and outside-context behavior remain stable.
Direct collector callers are `_find_variable_cluster` and `find_object_lifecycle`;
cluster aggregation continues to use immutable guard values for shared contexts.

## Refactor while green

`python_guard_context.py` now owns one immutable GuardContext and one
GuardedScopeVisitor. The base supplies class/function scope traversal, predicate
visits, branch entry/exit, depth, loop-body context and statement traversal.
Both analyzers keep their own construction, alias, boundary and operation rules.
Lifecycle's parameter-boundary hook delegates to the shared function traversal;
its async hook remains intact. GuardContext remains imported at its former module
locations for existing imports and report annotations.

This replaces two guard declarations and separate stack/branch algorithms;
it does not leave those algorithms behind a wrapper. One shared Visitor base and
inheritance relationship replace the distributed implementations. Across both old
modules plus the introduced module, complete AST syntax-site counts change from
51 to 45 functions, 287 to 265 calls, 575 to 517 attributes and 13 to 9 for loops.
Classes remain 17 and if statements remain 32. These observations include the new
owner; they are not semantic operand totals or whole-system path measurements.

The representation improves Unique and Coherent through one authoritative rule,
Developed through a named traversal role, and Simple/Brief by removing repeated
traversal machinery. Review judgment favors Clear and Easy because future changes
to guard construction have one home. Inheritance adds a dependency on the shared
Visitor contract; analyzer-specific observation methods remain separate.

## Verification and review

Six cross-analyzer component cases were added against the corrected incumbent
before extraction. They protect loop-else and following-statement restoration,
nested async/class scopes, and single predicate visits in their enclosing context.
Existing conditional-body/else tests remain unchanged; the new bug regression
asserts hand-written expected depths rather than using the other analyzer as its
oracle. Tests use disposable repositories and the existing public analyzer APIs.
No existing test expectations were rewritten to mirror the extraction.

A contained differential probe reconstructed the minimal corrected incumbent from
`75de182` and compared every collected evidence field against the refactored
collectors for six syntax examples each: 12 scenarios matched. Examples cover
nested body/else, while/else, async scopes, aliases, mutation, deletion and boundaries.
This is finite corroboration, not exhaustive proof.

The final complete suite passes 553 tests with
`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider`.
`ruff check --no-cache .`, `ruff format --check --no-cache .`, and
`git diff --check` pass. Scoped review includes both subclasses, direct callers,
shared-guard aggregation, inherited async dispatch, imports and report serialization;
no further production change is proposed in this slice. No support server was started.

All new paths are intended additions: the shared production module, its
cross-analyzer component tests, and this validation record. No ignored or deleted
path is part of this change. Commit and push require separate user approval.
