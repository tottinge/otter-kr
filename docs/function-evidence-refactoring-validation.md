# Gather function evidence in one body pass

Baseline: `dc83e7f` on main. Scope: function-profile guards, comparisons, attributes
and comprehensions, including class-profile and design-snapshot callers. This is a
characterization-backed refactoring; no production bug fix or new-behavior red is claimed.

Twelve cases passed against the incumbent before production edits. They protect nested
sync/async/class/lambda exclusions, augmented assignment roles, comprehension result
conditions versus iterator/filter conditions, nested comprehensions, dictionary keys
and values, empty evidence, and independent ordering/truncation at 16 versus 17 sites.
Existing frontend tests independently protect exact site coordinates and class fields.

_function_evidence now gathers four evidence streams through one body enumeration.
The three former collection passes are removed. Bounded serialization remains in
specialized functions; operand/operation/path counters keep their distinct contracts.
_body_nodes remains the authoritative walker, including for class-profile field
accesses. Bounded comprehension subtree queries also remain: this does not claim
one traversal for every profile measurement or a newly deduplicated scope rule.

A temporary object collector and a pure collector were compared while green. The
observations share one calculation and have no independent lifecycle. The retained
pure function gives collection one owner without construction/serialization methods
or an additional class. This reduces machinery relative to that object alternative.

Compared with the committed profiler, functions/classes remain 15/1, call sites fall
88 to 87, attribute sites 107 to 105, and for-loop sites 9 to 7. If sites rise 16 to 17
as comprehension selection moves from a generator condition into the common dispatch.
These are whole-module syntax counts, not a semantic complexity score. Their meaning
comes from removing repeated body enumeration, not merely rearranging declarations.

Sixteen complete profiles match the committed implementation exactly across ordinary,
async, nested-scope, comprehension, attribute, boundary-size, not-found, ambiguous and
parse-failure examples. Instrumentation of the same body walker reports 2671 invocations
before and 1105 after on that fixed corpus. This establishes less repeated traversal
work, not an elapsed-time benchmark. The comparison summary is retained locally at
`/private/tmp/otter-kr-function-evidence-comparison-dc83e7f.json`.

The complete suite passes 628 tests with
`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider`.
Ruff lint/format and git diff --check pass. No existing expected result required edits.
Scoped review covers all removed helper callers, the shared walker imported by class
profiling, output keys/limits/ordering, nested-comprehension barriers and unchanged
structural diagnostics. No further production change is proposed in this slice.

Cumulative assessment: the preceding four follow-ups after Command consolidated real
mechanisms, not just names. Across their eight affected modules, including new code
and callers, if sites fell 76 to 65, calls 827 to 822, attributes 933 to 902 and for loops
13 to 9. Guard construction, mandatory bounds, response outcomes and lexical file-path
policy have fewer independent homes. Agents should need less cross-file reconstruction
for those maintenance tasks; no agent-comprehension benchmark is claimed. Response
admission versus prepared-context execution remains an indirection cost worth keeping
explicit. This fifth change adds a smaller collection-work/ownership improvement.

The new test module and this validation record are intended additions; the profiler
is the sole modified production path. No ignored/deleted or unrelated path is included.
No support server was started. Commit and push require separate user approval.
