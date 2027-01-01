# Initial design-taste evaluation

## Baselines

- Skill source: otter-skills commit `d2f8997a8f38ff3f2f74375e01f32efe78a67338`,
  annotated tag `design-taste-initial`.
- Product source: otter-kr commit `d58720a1923f77de74f002b923025d3717592cf5`,
  annotated tag `design-taste-initial`.
- Baseline verification: 1,354 tests passed; Ruff lint and format checks passed.
- Use the canonical skills under the tagged otter-skills plugin tree. The installed
  copies may differ; this session explicitly read the updated review and testing guidance.

## Evaluation purpose

Observe both the larger design and the successive working changes. Record the
responsibilities and machinery retained, removed, and added; caller and test effects;
and the evidence that supports or challenges the target. This is a human-guided pilot,
not a controlled causal comparison of agents with and without the skills.

The larger target is bounded observations, analysis passes, whole evidence values,
and typed report composition. This first slice develops the evidence-result side.
Source acquisition, shared analysis traversal, and other report families remain later work.

## Slice 1 preflight: structural neighborhood identity and construction

Scope: `python_structural_neighborhood.py`, its focused behavioral tests, a narrow MCP
contract example if needed, and this evaluation record. No source-acquisition redesign.

Direct production entry: the `python.neighborhood.structural` operation definition in
`server.py`. It invokes `find_structural_neighborhood` and serializes the returned report.
Tests also call the function with a tracked-file source. No other constructor callers for
`PythonStructuralNeighborhoodReport` or `StructuralEdge` were found in the repository.
Existing tests observe serialized evidence and parse failures, rather than private counters.

Preserve: tracked-file selection, root/seed admission, occurrence counting, import target
resolution, separate relationship reasons and weights, deterministic ordering, files-scanned
count, native parse/decode diagnostics, and propagation of source-read failures.
Correct: repeated node rows caused by deriving node identity from `(neighbor, reason)` keys.

Test list:

1. One neighbor row across several reasons, with independently correct occurrence counts
   and accumulated weights across two files; file-provider order must not affect output order.
2. The completed result remains a snapshot when construction continues or serialized data is edited.
3. Existing import, adjacency, co-occurrence, scope, failure, and MCP contracts remain protected.

Alternatives: a set-only repair; a whole result constructed by a mutable evidence accumulator;
and a general graph/rule framework. Prefer the whole result and accumulator as the first target:
identity, counting, finalization, and serialization have explicit owners without a universal graph
or plugin mechanism. Evaluate its complete machinery, including retained AST passes and added calls.

Before production changes: add and run the first test against unchanged production; record the
actual red result below. Green, test-refactor decisions, post-slice review, and design accounting
will be recorded after they occur.

### Red evidence

The new focused test failed against unchanged production: expected two node rows,
received four; all other report fields matched. Command:

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-design-taste-red tests/test_python_structural_neighborhood.py::test_reports_each_neighbor_once_across_relationship_reasons
```

This establishes a strict red for the node-identity correction. The first green
change deduplicates neighbor identity at assembly. That is an intermediate repair;
the subsequent green refactor will evaluate the whole result and accumulator target.

### First green and second behavior

The minimal uniqueness repair passed all 12 focused tests and the complete 1,355-test
suite (49.84 seconds). Existing edge reasons, weights, and occurrence counts were retained.
A second test now asks whether editing a serialized node can mutate completed evidence.
This tests the whole-value boundary rather than a private counter or class layout.

The target representation will hold one immutable neighbor value with its occurrence count
and reason weights. Node rows and edges will be derived views of that single representation,
replacing the report's independently stored nodes and edges. A mutable accumulator will own
construction. This removes the possibility that a new reason creates a second entity row.

The second test failed meaningfully: changing the first serialized occurrence count to 999
changed the next serialization of the report. The minimal second green copies node dictionaries
at serialization. Once green, the representation refactor will make this isolation intrinsic to
immutable neighbor values instead of retaining a defensive-copy repair over mutable node records.

### Representation refactor while green

The second minimal green passed 13 focused tests and all 1,356 tests (49.10 seconds).
The following refactor therefore starts from a verified green state.

`StructuralNeighbor` is the immutable whole value: a name, its independent occurrence
count, and a sorted tuple of reason weights. The completed report stores neighbors;
its former `nodes` and `edges` attributes become derived compatibility views. Serialization
projects those values into the existing MCP schema. There is no separately stored node
collection that can disagree with the relationships.

`StructuralNeighborhoodBuilder` accumulates occurrences and reason weights, applies the
existing AST relationship rules, and snapshots immutable neighbors at `build`. The domain
entry point retains repository admission, tracked-file selection, parsing, and failure policy.
It feeds successful sources to the builder and returns the completed report.

Accounting: the same AST passes and counting semantics remain. The free-standing counter
coordination and independent node/edge assembly leave the entry point; the report's redundant
stored projections disappear. Added machinery includes the neighbor value, builder lifetime,
helper calls, and derived views. These are costs to assess, not automatically a reduction
in overall Simple merely because the entry point becomes shorter.

### Refactor green and test review

The representation refactor passed 39 focused source/neighborhood tests and all 1,356 tests
(47.07 seconds). Existing tests did not need rewriting to track the new classes. The two
new behavioral regressions remained unchanged through the refactor.

The test review adds characterization of building a second result without changing the first,
and public contract coverage for both typed and compatibility MCP tools. The builder lifecycle
example is characterization of the now-existing interface, not a claimed new red/green cycle.
The contract examples strengthen coverage of the same node-identity correction.

### Early design observations

- The report now has one neighbor representation. Public node and edge collections are derived
  views, so adding a reason cannot create another stored entity row.
- Immutable neighbor values contain independent occurrence counts and sorted reason weights.
  Building another report copies the construction state into new values.
- Import-target occurrence/relationship updates now have one named construction operation.
- Repository admission and acquisition policy remain at the existing entry point; no new
  shared analysis framework or source cache was introduced in this slice.
- Static syntax observations for the changed production file: 125 to 173 lines; 2 to 4 classes;
  3 to 12 functions/methods; 47 to 65 call sites; 13 `if` sites and 8 `for` sites in both versions.
  These are file-level syntax observations, not whole-system complexity or runtime costs.
  They show added representation/dispatch machinery; they do not establish a Simple improvement.
- The current case for keeping the change is Working, Developed, Coherent, and clearer ownership
  of identity and snapshot behavior. Brief and structural machinery have costs. Evaluate later
  slices against this real tradeoff rather than crediting the skill for a smaller entry function.

### Scoped post-slice review

Reviewed the complete changed production module, the lexical-neighborhood sibling, the operation
catalog entry, source-error characterization, and both MCP invocation paths. The collector's
signature and report attributes used by in-repository callers remain available. No caller outside
this module constructs the report directly; its internal constructor now takes neighbor values.
The external JSON fields, query schema, relationship semantics, ordering, and diagnostics remain
protected by the existing suite and added contract examples. No required follow-up was found
inside this slice. Source lifetime and wider report composition remain the next architectural
questions; they were not folded into this change.

Test-refactor decision: retain existing behavioral expectations, add the two independently
observed regressions, and add snapshot lifecycle and MCP contract coverage. No existing test
expectation was weakened or rewritten to mirror the new representation.

Final behavior verification passed 96 focused tests and all 1,359 tests (49.04 seconds).
Ruff lint and format checks passed. Five temporary differential fixture comparisons with the
baseline passed for `payment`, `amount`, `Payment`, `missing`, and `order-status`, covering imports,
co-occurrence, scope, invalid syntax, invalid encoding, and empty input. Baseline node rows were
normalized by name only; every other serialized field had to agree. These probes are supporting
characterization, not a second production algorithm or a replacement for independent assertions.

Reproduce the full verification from the repository root:

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-design-taste-review
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

Untracked-file disposition: **add** `docs/design-taste-evaluation.md` as the durable pilot record.
The other three changed paths are the production module and its two existing test modules.
No support server was started by this session. Earlier source-grounded evidence at the unchanged
baseline was reused; no extra one-shot server was launched. No causal claim about the skill
arrangement follows from this human-guided pilot.

The slice is prepared for human review, not yet committed or pushed. The `design-taste-initial`
tags continue to identify the untouched product baseline and the introducing skill revision.

## Slice 2 preflight: attribute-use evidence

The user requests one combined commit containing slice 1 and this evidence addition.
Work continues in the original checkout; the newly created managed worktree remains untouched.

Scope: `python_names.py`, its behavioral tests, a typed/compatibility MCP contract example,
the public evidence description, and this record. The smallest admission is reporting the
previously omitted attribute use in `neighborhood.observe_source(...)`. This is syntactic
evidence, not a resolved caller relationship or inferred receiver type.

Direct production callers: the `python.names` operation in `server.py` serializes the name
report; `find_historical_neighborhood` in `python_historical_neighborhood.py` derives seed
paths from occurrence paths. `NameOccurrence` construction is local to `python_names.py`.
The review packet uses its own definition collector and does not call `find_names`.
Tests also call the analyzer directly and protect tracked-file selection, deterministic
ordering, native parse/decode failures, symlink behavior, and repository/query admission.
Adding attribute occurrences intentionally gives historical neighborhoods additional seed
paths; it must not replace any existing identifier occurrence or change the report shape.

Test list (one new behavior at a time):

1. A method call produces an attribute-reference occurrence at its source location.
2. Reads, writes, and deletes have explicit syntactic roles; unrelated attributes do not match.
3. Chained receiver traversal retains existing name references and each matching attribute.
4. Typed and compatibility MCP entry points expose the same new evidence.
5. Historical neighborhoods include an attribute-only seed file.

Tidy First decision: After. The existing AST visitor has an appropriate extension point;
no preparatory abstraction is needed. Retain the current occurrence value and lexical-family
matching. Review duplication and test resilience while green. No call graph, dispatch resolution,
pattern framework, or semantic ownership inference is admitted by this slice.

Containment: existing tests use test-owned temporary repositories and in-process MCP clients.
The process check found three pre-existing otter-kr support processes (8565, 18110, 49025);
they were stopped before testing. This session starts no support server. Recheck the process
table before commit preparation. The complete existing state is being verified as the baseline.

### Baseline and red evidence

The combined existing state passed all 1,359 tests (52.87 seconds). Against unchanged
production, `test_reports_attribute_use_with_its_syntactic_role` failed in all four cases:
method call, read, write, and delete each returned no occurrences instead of the expected
attribute-use observation. No existing expectation was changed.

Commands (from the repository root):

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-attribute-baseline
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-attribute-red tests/test_python_names.py::test_reports_attribute_use_with_its_syntactic_role
```

### First green and representation/test review

The smallest production change adds `visit_Attribute` to the existing name collector. It
reuses the authoritative lexical matching and occurrence construction, classifies the three
AST contexts explicitly, and continues traversing the receiver. The report schema and
existing identifier kinds remain unchanged. The eight focused name tests passed (0.57 seconds),
then the complete 1,363-test suite passed (51.49 seconds).

Test refactor: replace computed expected columns with independent literal examples; retain
assertions against the public serialized evidence. Add regression-strengthening examples
for distinct receivers, chained attributes, no matches, the historical-neighborhood caller,
and both MCP entry points. These additional examples characterize the now-green behavior;
they are not claimed as separate red/green cycles.

Production refactor decision: no further abstraction is warranted. The existing visitor
already owns syntax dispatch; `_record` still owns lexical matching and occurrence assembly.
The new observation is an attribute use, not a resolved call edge. Keeping that distinction
explicit improves Clear and Coherent and avoids introducing a competing name-matching rule
(Unique). The real cost is one syntax visitor and three new occurrence kinds. No named design
pattern beyond the existing AST visitor is required. Working is established by the regression
and complete suite; no whole-system complexity improvement is claimed.

Scoped review covers the changed collector, lexical identity and behavioral-neighborhood
siblings, historical-neighborhood caller, operation registration, source-error contracts, and
the earlier structural-neighborhood slice. The direct caller accepts the additional seed files;
its regression example protects that consequence. Source parsing, sorting, diagnostics, and
tracked-file selection remain in their existing owners. No required follow-up was found
inside this admission. Definition-specific caller resolution and interprocedural value flow
remain later evidence work; attribute matches do not establish either.

Untracked-file dispositions: **add** `docs/design-taste-evaluation.md` (already staged when
this session began). All other changed paths are existing tracked files. No new non-ignored
paths were created in the original checkout. The combined batch remains uncommitted pending
complete-state verification and human review under `atomic-commit`.

## Slice 3 preflight: exact-function call-site observations

Slice 1 and slice 2 were committed together as `e3fcfbd` after human review. The exact
approved state passed 1,369 tests, Ruff lint/format, and whitespace checks; the post-commit
workspace is clean. No support server is running or will be started for this slice.

Scope: additive call-site evidence in `python_function_profile.py`, focused behavior and
existing MCP consumer tests, public documentation, and this record. The smallest behavior
is locating the calls written in one selected function, with callee and supplied argument
expressions. This is a prerequisite observation for caller and replacement accounting;
definition binding, receiver types, dispatch, argument-to-parameter binding, execution order,
and interprocedural dataflow remain outside this admission.

Direct consumers of the shared profile assembly: exact/batch function profiling, class
method profiles, and exact/batch design snapshots. Snapshot comparison consumes the three
existing structural counts, not a call graph. Existing source selection, match status,
diagnostics, source identity, and numerical measurements must remain unchanged. The new
stream uses the existing lexical body walker, excluding nested definitions and lambda bodies.
Call sites inside comprehensions remain lexical syntax observations rather than runtime counts.

Test list (select one behavior at a time):

1. A method call has its source span, normalized callee expression, and explicit positional,
   starred, keyword, and keyword-unpack argument forms.
2. Empty functions, nested definitions, and lambda bodies do not invent caller relationships.
3. Multiple and nested calls have stable source ordering and an independently bounded site list.
4. Argument lists and normalized expressions are bounded, with explicit counts/truncation.
5. Exact/batch/class/snapshot consumers retain this additive stream and existing measurements.

Tidy First decision: After. Extend the existing shared body walk and report composition.
Keep the profile as evidence about the selected definition, not an inferred caller graph.
Review small expression/argument helpers while green; introduce no resolver or pattern framework.
Normalized expressions describe syntax, not guaranteed target identity or preserved source text.
Adding observations does not change the structural counting contract (version 1).

### First red

`test_call_site_preserves_callee_and_supplied_argument_forms` failed against unchanged
production because the successful profile had no `call_sites` observation. The example
requires the source span and the four supplied argument forms without claiming formal
parameter binding. Command:

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-calls-red tests/test_function_profile_evidence.py::test_call_site_preserves_callee_and_supplied_argument_forms
```

### First green and bounded-output red

The first call/argument observation passed all 13 focused evidence tests and the complete
1,370-test suite (51.63 seconds). The intermediate report has not yet admitted output bounds.
The next focused test supplies 17 call sites with 17 arguments each and 257-character
callee/argument expressions. It failed because truncation was reported false. The desired
limits are 16 sites, 16 supplied arguments per site, and 256 characters per normalized
expression, retaining original counts and explicit truncation flags.

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-calls-first-green
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-calls-bounds-red tests/test_function_profile_evidence.py::test_call_evidence_reports_site_argument_and_expression_truncation
```

### Bounded green and refactor review

The bounded-output change passed all 14 focused evidence tests and the complete 1,371-test
suite (51.42 seconds). Counts describe the complete lexical stream even when the displayed
sites or arguments are limited. Expression truncation is explicit and is not a valid-source
guarantee. Supplied keyword names remain source identifiers; the limits above are not a
whole-report serialized-byte budget.

Green refactor: use the symbol-aware rename to name the helper `_bounded_call_sites`,
matching sibling stream composers. Keep one expression-normalization/bounding helper and
one supplied-argument classifier rather than duplicating their rules at call sites. No new
class, resolver, or framework is justified. The real cost is an additional evidence stream,
three small helpers, and bounded output; it removes manual reconstruction of the callee and
supplied argument forms when comparing selected owners. This supports Clear, Unique, and
Coherent without claiming that the target repository became structurally simpler.

Test refactor decision: retain independent literal expectations for the original example,
then add green characterization for empty/exact/over-limit lists, nested and dynamic calls,
async/comprehension syntax, signature and nested-scope exclusions, and source-order arguments.
Public contract examples exercise all five consuming MCP tools; a committed-snapshot example
checks that the new evidence belongs to the captured historical bytes. These strengthening
examples are not claimed as separate red/green cycles. No existing expectation is weakened.

Scoped post-slice review covers the collector and sibling stream composers, lexical body walk,
all profile/snapshot entry points, class method profiles, and snapshot comparison. Existing
source selection, diagnostics, identity, and structural counters remain in their current owners;
comparison continues to use structural counts and does not treat callee text as target identity.
The observation cannot establish an incoming caller set. No required follow-up was found
inside this admission; binding-aware caller association remains separate evidence work.

Untracked-file disposition: no new non-ignored paths are needed. All changes are to existing
tracked files. Final full-suite and scan results will accompany the complete-state review.

## Slice 4 preflight: direct receiver-attribute evidence

Slice 3 was committed as `0f59737` after human review. Its exact state passed 1,394 tests,
Ruff lint/format, and whitespace checks; the post-commit workspace is clean. No support server
is running or will be started for this slice.

Scope: `python_class_profile.py`, existing class-profile behavioral/contract tests, README,
and this record. The smallest behavior is observing direct receiver-attribute syntax in a
class method when the attribute lacks a class-body annotation. This closes the demonstrated
`StructuralNeighborhoodBuilder` gap without claiming field identity, invariants, cohesion,
semantic ownership, or a recommendation to split or extract a class.

Direct production caller: the `python.class_profile` operation in `server.py` invokes
`profile_python_class`. The field-access helper is private to the class-profile module.
Existing tests protect exact target selection, method limits, receiver names, augmented
assignments, static/nested-scope exclusions, native validation, and source diagnostics.
The existing MCP test deliberately excludes `receiver.undeclared` from `field_accesses`.
Preserve that contract and annotation density. Add the independently bounded
`receiver_attribute_accesses` stream to each returned method instead of widening old counts.

Test list (select one behavior at a time):

1. An unannotated receiver attribute has read, write, read/write, or delete evidence with
   its source location; existing declared-field evidence and density remain unchanged.
2. Empty, exact-limit, and over-limit streams keep total counts and independent bounds.
3. Only the first positional parameter's direct attributes are selected; other receivers,
   nested definitions, lambdas, and recognized static methods are excluded.
4. Member lookups may name fields, properties, or methods; aliases and runtime identity are
   not inferred. Class methods are syntax through their first receiver, not instance claims.
5. Declared-field evidence remains available even when unrelated receiver sites consume the
   new stream's display limit; ordinary __init__ stores are visible in real builder profiles.

Tidy First decision: After. Establish the missing behavior first. While green, review any
duplicated receiver selection, body traversal, and bounding rules; prefer one observation
source with compatibility and raw-attribute projections if that improves the representation.
No new class or pattern framework is required. All intended paths are existing tracked files;
no new untracked files are planned.

### Red evidence

All four cases of `test_class_profile_reports_unannotated_receiver_attribute_syntax`
failed against unchanged production because the successful method profile has no
`receiver_attribute_accesses` stream. Each case also specifies that legacy declared-field
evidence and annotation density retain their current meanings. Command:

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-receiver-red tests/test_class_profile_contract.py::test_class_profile_reports_unannotated_receiver_attribute_syntax
```

### First green and refactor guards

The smallest additive stream passed 19 focused class-profile/compatibility checks and all
1,398 tests (50.84 seconds). The existing declared-field expectations were not changed.
The first green duplicates receiver selection, static-method exclusion, and lexical traversal
between the old field stream and the new attribute stream. That duplication is now a concrete
Unique/Coherent concern: future scope changes could make the views disagree.

Before refactoring, add green characterization for independent limits, empty streams, aliases,
other objects, nested scopes, receiver forms, deleted declared fields, and constructor/later-read
examples. Keep independent expected results. A small fixture helper removes repeated temporary
repository/MCP setup without deriving expectations from the analyzer. These guards characterize
the first-green behavior; they are not claimed as separate red/green cycles.

Target representation: collect the selected method's receiver observations once, then derive
the legacy declared-field view and the raw-attribute view from that complete observation set.
Apply each display limit after projection. Preserve legacy omission of delete sites and its
`field` key, while the new view uses `attribute` and includes deletes. Keep returned operation
lists separate between views. No new public query, class, semantic classification, or pattern
framework is needed; the useful pattern is one source with derived views.

### Refactor review and compatibility

All 31 focused characterization/compatibility checks passed before the production refactor.
The refactor collects receiver sites once per selected method and derives two independently
bounded views. The collector owns source ordering; a shared bounded projection owns counts,
keys, and operation-list copies. Named tuple components keep the declared-field filter explicit. Symbol-aware renaming
changes the private bound name to `_ACCESS_SITE_LIMIT` to reflect both views. The refactored
code passed 47 focused class/function-profile and MCP checks before this final naming/clarity pass.

The improvement removes duplicated receiver/static/traversal policy from the first green and
gives raw observations and the compatibility view one source. It adds a projection helper and
method composer; no class or semantic cluster model is introduced. This improves Unique and
Coherent, and makes the evidence distinction Clear. The same AST body-selection policy remains;
no whole-system complexity or target-design quality claim follows from the new stream.

Scoped review covers class selection, both access projections, the shared function-body walker
and attribute-operation helper, the MCP caller, and the original declared-field tests. Existing
source and query admission, method limits, diagnostics, field density, and function measures
retain their owners and meanings. Legacy declared-field sites remain visible after unrelated
raw sites reach the new display limit; legacy deletion behavior remains protected. No required
follow-up was found inside this admission. Method/field grouping, boundary judgment, and incoming
caller association remain consumer reasoning or separate evidence admissions.

Test-refactor decision: share only incidental source/repository setup, keep role and location
expectations independent, and retain all existing assertions. The extra boundary/counterexample
tests are characterization of first-green behavior, not additional claimed strict TDD cycles.
Untracked-file disposition: none; all four changed files are existing tracked paths. Final suite
and scan results will accompany the complete-state review.

## Slice 5 preflight: explicit return-site evidence

Slice 4 was committed as `138917c` after human review. Its exact state passed 1,410 tests,
Ruff lint/format, and whitespace checks; the post-commit workspace is clean. No support server
is running or will be started for this slice.

Scope: additive `return_sites` in exact function profiles, focused behavior and public consumer
tests, README, and this record. The smallest observation is an explicit return statement's
source span and normalized value expression, preserving the syntactic distinction between a
bare return and an explicit `return None`. No implicit fall-through return is invented.

Direct consumers are exact/batch function profiles, class method profiles, and exact/batch
design snapshots through the existing shared profile assembly. Snapshot comparison consumes
existing structural counts. Preserve source admission, match status, diagnostics, identity,
all current streams, numerical measurements, and measurement contract version 1.

Test list (select one behavior at a time):

1. Empty syntax, bare return, explicit None, and a supplied expression have faithful observations.
2. The total and display truncation remain explicit at zero, one, 16, and 17 sites; expression
   text uses the existing 256-character bound and truncation flag.
3. Nested definitions and lambda bodies remain excluded; async functions, conditional expressions,
   and textually unreachable returns remain lexical observations without execution claims.
4. Public profile/snapshot consumers retain this stream, including captured committed bytes.

Tidy First decision: After. Extend the existing shared body walker and normalized-expression
owner. While green, review repeated span serialization across the streams and keep tests tied
to public observations. No control-flow resolver, result-type inference, guard-path attribution,
caller association, or dataflow analysis is admitted. All intended paths are existing tracked files.

### Red evidence

All four cases of `test_return_sites_preserve_explicit_return_syntax` failed against unchanged
production because a successful profile has no `return_sites` stream. The examples specify no
invented return for `pass`, a bare return with no expression, explicit None syntax, and an
ordinary value expression. Command:

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-returns-red tests/test_function_profile_evidence.py::test_return_sites_preserve_explicit_return_syntax
```

### First green and refactor guards

The smallest stream passed all 35 focused profile-evidence tests and the complete 1,414-test
suite (53.39 seconds). Explicit returns are collected through the existing lexical walk and
use the existing normalized-expression bound; no runtime outcome is inferred.

Before refactoring, add green characterization for independent limits, long and multiline
expressions, syntax variants, nested scopes, unreachable statements, finally clauses, async
and generator bodies. Strengthen the existing five-consumer and committed-source examples
without changing any existing expected measurement. These guards are characterization of
the first green, not additional claimed strict TDD cycles.

Refactor target: four stream serializers repeat the same source-span format. Give that format
one small helper while retaining each stream's own selection, bounds, and value-specific fields.
This removes repeated coordinate knowledge; it does not introduce a control-flow or result model.

### Refactor review and compatibility

All 96 focused profile/consumer guards passed before refactoring. The green refactor gives
return, call, decision, and comprehension sites one `_source_span` helper. Each stream still
owns its collection rules, limits, and additional fields. Normalized expressions retain their
existing owner. No new public query, runtime-result model, or named pattern is introduced.

The representation gain is one authoritative coordinate format (Unique/Coherent), with return
syntax available for consumer interpretation (Clear). The helper adds calls and temporary
span dictionaries; it does not remove a runtime responsibility or prove that total complexity
fell. Keep that cost separate from the repeated formatting knowledge it replaces.

Scoped review covers all four span-using serializers, the lexical body walker, the shared
profile entry points, class method composition, immutable source capture, and snapshot
comparison. Existing fields and measurements retain their semantics. Finally/unsupported-path
diagnostics remain explicit alongside return syntax; unreachable sites never become claims
about supported outcomes. No required follow-up was found inside this admission. Connecting
producer values to consumers and associating incoming callers remain separate evidence work.

Test-refactor decision: retain independent literal locations and values, add boundary and
counterexample characterization while green, and extend existing consumer checks without
weakening their assertions. The extra examples are not claimed as separate red/green cycles.
Documentation scope also refreshes the current backlog capability row to include the profile
observations admitted in this series. Untracked-file disposition: none; all seven changed paths
are existing tracked files. No support server was started.

Final verification commands (results accompany the complete-state review):

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-returns-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

## Slice 6 preflight: imported-name call candidates

The working tree is clean at `2c171fe`; the approved baseline passed 1,430 tests and was
reinstalled and smoke-checked locally. No support server is running or will be started.

Scope: one typed-only `python_imported_call_sites` operation, its analyzer/query, focused MCP
tests, README/backlog, and this record. Inputs are an explicit absolute import module, imported
name, and 1–16 distinct normalized repository-relative Python caller paths. No module-to-file
identity or runtime import resolution is inferred. The first observation joins a direct-name
call spelling to a matching explicit module-body `from ... import ... [as ...]` declaration.

Direct production caller: a new operation-catalog entry and typed invocation in `server.py`.
Existing name, import, profile, and test-mapping operations retain their contracts. Reuse tracked
regular-source parsing and existing source diagnostics; do not extend the compatibility router.
Report selected-file coverage and retain unavailable file rows without inventing zero evidence.
Within each parsed file, independently bounded import, call-candidate, binding, and scope-gap
streams retain totals and source locations. Enclosing definitions have names and declaration
locations; they are syntactic enclosures, not resolved namespaces or caller identities.

Test list (one new behavior at a time):

1. A direct call using an explicit imported alias has the import and enclosing-function locations.
2. Parameters, stores/deletes, imports, definitions, and scope declarations matching that spelling
   are exposed as binding observations; shadowed spellings are not labeled resolved callers.
3. Bounds, duplicate/invalid paths, selector errors, native type validation, unavailable sources,
   and parsed-file coverage remain explicit and independent.
4. Other modules, attribute calls, relative imports, signatures, lambdas, and comprehensions do
   not silently become supported call relationships; unsupported body scopes have source gaps.

Tidy First decision: After. Keep this query separate from test mappings and semantic resolution.
Refactor collector/report duplication only after the new public behavior is green. All inference
about name lookup, execution, identity, and design remains with the consumer.

Untracked-file dispositions planned: **add** `src/otter_kr/python_imported_call_sites.py` and
**add** `tests/test_imported_call_sites.py`. Other intended changes are existing tracked files.

### First red

The focused alias/caller example failed through the real MCP client because
`python_imported_call_sites` is not available. This is a new public-capability red, not an
import/compile placeholder. Command:

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-imported-calls-red tests/test_imported_call_sites.py::test_imported_alias_call_has_its_import_and_enclosing_definition
```

### First green and binding red

The first alias/call example passed, followed by all 1,431 tests (53.23 seconds). The intermediate
report does not yet collect other binding forms. Twelve binding examples then failed because
`binding_sites` was empty: parameters, stores/deletes, imports, definitions, global declarations,
exception targets, and pattern captures. Call spellings remain candidates in these examples.

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-imported-calls-first-green
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-imported-calls-bindings-red tests/test_imported_call_sites.py::test_candidate_spelling_keeps_binding_observations_instead_of_resolving_calls
```

### Binding green and excluded-scope red

All 13 focused tests and the complete 1,443-test suite passed (53.28 seconds). Binding sites
now record syntactic parameters, stores/deletes, imports, definitions, scope declarations,
exception targets, and pattern captures. They do not decide name lookup or suppress candidates.

Seven excluded-context examples then failed: lambda/comprehension calls were incorrectly
included under their enclosing definition, while skipped signature/class-header expressions
had no gap observation. The next admission excludes those scopes and reports locations of
excluded expressions mentioning the selected alias. Gaps are encountered exclusions, not an
exhaustive Python name-resolution or runtime-analysis certificate.

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-imported-calls-bindings-green
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-imported-calls-gaps-red tests/test_imported_call_sites.py::test_unsupported_contexts_are_gaps_instead_of_direct_call_candidates --tb=short
```

### Excluded-scope green and representation review

All 20 focused examples and the complete 1,450-test suite passed (54.03 seconds). Before
refactoring, 48 public behavior/contract guards passed, covering source ordering, independent
bounds, unsupported forms, nested provenance, native validation, and unavailable source rows.
These extra guards characterize the existing green behavior, rather than additional TDD cycles.

Representation concern: four provenance values travel together from AST declaration to the
definition stack and then to calls, bindings, and gaps. The visitor constructs qualified names
through dictionary keys and three event writers independently copy that dictionary shape.
Compare keeping the dictionaries, centralizing copying in a helper, and a frozen definition-site
value owning child-name construction and serialization. A helper can centralize copying; the
value gathers both construction and provenance representation. Choose that value for this role.

`_DefinitionSite.within` now derives the qualified name, syntactic kind, and declaration location.
The immutable value is carried on the stack; one collector method serializes the current site.
Removed: inline frame dictionaries, string-key qualified-name lookup, and three copying dialects.
Retained: visitor traversal and stack lifetime, each evidence stream, source-selection policy,
and the requirement to serialize provenance. Added: one private value class, its factory/serializer,
and calls through them. This is a source-location role, not a resolved scope/namespace model.
The original 48 public guards still passed after this refactor; no expectation was rewritten.

A second concrete duplication was the normalized Python-file selector grammar shared by the new
query and `FunctionTarget`. Gather that predicate in `python_sources` while preserving each
caller's error text and precedence. Existing profile/class/snapshot callers and their contract
tests protect the old admission. This expands the green refactor scope to the shared source
module and function-target constructor; it adds no new accepted input shape.

Virtue assessment: Working remains the gate; Unique/Coherent improve through authoritative
construction, provenance serialization, and path grammar. The definition-site value makes the
carried concept explicit (Developed/Clear). The additional class and calls do not by themselves
establish a Simple or Brief loss or gain; the responsibilities above replace existing handling.
No framework, semantic ownership model, or speculative resolver was added.

Scoped review covers every collector callback, syntax exclusions, bounds applied after alias
selection, typed invocation, compatibility rejection, shared tracked-source admission, and all
`FunctionTarget` consumers. Unsupported and unavailable cases remain explicit. The review found
one follow-up: directly assert ordinary imports without `as`, as well as aliases. The initial
public example now covers both forms without production changes; this is characterization.
The first final full suite passed 1,481 tests before that additional guard. No other required
follow-up was found inside this admission. More syntax forms, scope relationships, immutable
provenance, and qualified calls remain separately selected evidence work.

Test-refactor decision: share incidental request assembly, preserve independent expected facts,
and add source-read/health counterexamples. These strengthening examples are characterization.
Untracked dispositions: **add** the new analyzer and its MCP test module named in preflight;
all other changed paths are existing tracked files. No support server was started.

Final verification commands (results accompany the complete-state review):

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-imported-calls-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

## Slice 7: compare explicitly different captured selections

### Preflight and test list

Slice 6 is committed as `adfc5e0`; the workspace was clean. The existing comparison's
63 focused tests pass. Its only production caller is the typed operation registered in
`server.py`; tests also call the public analyzer directly. The shared typed handler catches
`SnapshotComparisonError`, uses an empty query, and does not open a repository. Preserve
the existing exact-target-set contract, ordering, rejection codes, and offline behavior.
The connected review-packet transport returned `Transport closed`; bounded source/caller/test
inspection supplies the missing evidence. No support server was started.

Smallest admission: a separate typed `python_compare_design_scopes(before, after)` operation
for two complete 1–16-target batch reports with the same repository root and supported
measurement contract. Report exact matches in baseline order, with the existing individual
deltas; preserve observations for targets selected only before or only after in each request's
order. Selection differences do not prove creation, deletion, movement, or semantic identity.
There are no unmatched deltas, zero substitutes, aggregate counts, or design judgments.

Beck test list: mixed overlap through MCP; empty/singleton/full overlap and disjoint scopes;
exact path/name identity and request ordering; unmatched source/count preservation; malformed,
incomplete, contradictory, wrong-root/contract reports; closed offline transport and schema;
input immutability and 16-target bounds. Keep rejection atomic even when an unusable target
has no counterpart. Shared validation is a green refactor candidate; no preparatory tidy is
needed before the first red. Existing tracked files suffice; there are no untracked paths.

### Red, green, and representation review

The public mixed-selection test failed against unchanged production with
`Unknown tool: 'python_compare_design_scopes'` (1 failed). The minimal implementation adds a
typed-only operation and reuses the established complete-report reader and exact-target
comparison. All 64 focused tests then passed, followed by the complete 1,483-test suite
(54.12 seconds). These commands used the existing `.venv`, disposable test repositories,
and in-process MCP clients; no external support server was launched.

The initial green implementation repeated report-pair admission: read both complete reports,
reject unsupported measurement contracts, then apply the operation's scope policy. Leaving
that rule twice invites one comparison mode to accept evidence the other rejects after a
future contract change. Compare the incumbent duplicated sequence, one shared admission
function, and a policy/strategy object. One function gathers the existing common rule;
the strategy adds configuration and dispatch with no demonstrated axis of variation to own.
Choose Extract Function while green: `_read_comparison_reports` now owns complete-report and
measurement-contract admission for both operations. Each operation retains its explicit scope
policy and error text. Both use the existing `_compare_target` and captured-evidence serializer.

Replacement accounting: remove two copies of pair reading and contract checking, retain one
authoritative implementation and each mode's scope check; add the named helper and its two
calls. This consolidates a rule rather than introducing a comparison framework or a new type.
Working remains protected by old and new public tests. Unique/Easy/Coherent improve because
admission changes have one home; Clear improves by naming that rule. The helper adds a call
boundary but no new coordination protocol. No material peer loss was identified; line counts
alone do not establish the result.

Test-refactor decision: parameterize existing analyzer and transport contract tests over the
two operations, keeping strict-only scope assertions separate. This shares behavior expectations
without testing private helper layout. Additional green guards cover independent list orders,
zero/singleton/multiple matches, disjoint 16-target scopes, exact selector identity, immutable
inputs, atomic rejection of unusable unmatched evidence, schema errors, and an actual extraction
from committed to working-tree source. They are characterization, not additional red cycles.
The extraction example deliberately leaves an unselected function unchanged in source: its
`before_only` membership must not become a claim that code was removed.

Scoped post-slice review covers both analyzers, the shared validators and evidence serializer,
snapshot selection/capture siblings, the typed handler/catalog, and discovered direct callers.
The strict tool still rejects unequal target sets. The new tool never gives an unmatched row a
counterpart or delta; all rows pass complete-report validation before output. Source identity
is retained rather than re-researched. No required follow-up was found within this admission.
Cross-selector correspondence, partial reports, source authentication, and proof that selected
code is absent remain outside it. This was the implementing agent's review, not an independent
reviewer trial.

Untracked-file disposition: none; all six changed paths were already tracked. Support-process
cleanup and full-state checks precede staging. Final verification commands:

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-scope-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

## Slice 8: explicit lexical definition contexts

### Preflight and characterization

Start from clean `b068aa2`. Scope: replace `FunctionCollector`'s encoded class-context
strings with explicit immutable context values. Preserve traversal, ordered definitions,
qualified names, function/method classification, AST nodes, and source locations. No new
evidence admission or runtime name-resolution claim is intended.

The first evidence query was Otter's file review packet for `python_sources.py`, with
`since_unix_time=1796083200`, `limit=8`, tip `HEAD`. Its history is truncated; Python evidence
has no warnings. The class-profile follow-up shows the stack, prefix checks, and encoded
class construction; its six methods are not truncated. Raw receiver accesses are lexical
observations, not ownership verdicts. The packet's test-name mapping does not establish
execution coverage. Serena references and bounded source inspection identify the direct users:
`collect_tracked_functions`, `profile_python_source_functions`, and `_ClassCollector` (which
uses `qualified_name` and delegates class entry). None reads the stack. Downstream function
profiles, cyclomatic/structural measurements, class profiles, and snapshots consume collected
names, kinds, source nodes, and locations. Keep their public contracts unchanged.

The existing complexity/function-profile/class-profile focused suite passed 48 tests. Beck
test list: empty module; synchronous/asynchronous nested functions and local classes; restoration
to enclosing class/function/module; conditional class members; duplicate declarations; source
node identity and spans; class-profile selection through the subclass. Add behavioral guards
before production edits. This is characterization plus green refactoring, not strict TDD:
no new externally missing behavior is intended and no artificial red will be introduced.

Untracked-file disposition chosen before creation: **add** `tests/test_python_sources.py`.
All other planned changes are tracked (`python_sources.py`, class-profile contract tests,
and this record). An existing support server (PID 31001) was found; do not start another.
Stop it during cleanup before the commit protocol and verify no leftovers.

All 57 focused checks, including nine new characterization cases, pass against unchanged
production. No red result was established. The tests observe discovered definitions and
the public class-profile result; none asserts the stack's layout or the proposed type.

### Representation decision

Compare the incumbent encoded strings, a plain `(name, kind)` pair, an immutable named
context value, and polymorphic visitor states. The pair preserves meaning but leaves positional
access conventions. Choose a private `_DefinitionContext` with explicit name/kind and the
rule for a directly contained function's kind. Keep traversal in `FunctionCollector`.
State classes would introduce dispatch without behavioral variation to own. The incoming-call
collector's `_DefinitionSite` carries source provenance and has different traversal promises;
do not make either collector depend on the other's private model.

Replacement accounting: remove class-marker formatting, prefix tests, name slicing, and the
two callbacks' independent classification expressions. Retain the stack's entry/exit protocol,
AST visitation, ordered result construction, qualified-name joining, and separate sync/async
callbacks. Add one immutable context type, its child-kind property, and construction on class
and function entry. The existing `_visit_function` owns one current-context classification
instead of accepting a kind selected independently by both callbacks.

The target protects the distinction the producer already knows at AST entry. It improves
Developed/Clear by carrying explicit meaning and Unique/Easy by gathering classification.
There is no new traversal protocol or runtime resolver. An added type/constructor is not an
inherent burden; assess its replacement of the encoding machinery. No overall structural
complexity reduction is claimed from per-function counts or shorter callbacks.

### Green result and scoped review

After the production refactor, the same 57 focused tests pass (2.81 seconds), with no
expectation changes. The test-refactor decision is to share only the sync/async input variation;
keep independently written expected names/kinds and source spans. No additional test abstraction
is warranted: these guards can contradict a broken stack/classification implementation and do
not inspect `_DefinitionContext` or stack entries.

Post-change Otter profiles for `FunctionCollector.qualified_name`, `_visit_function`, and
`_DefinitionContext.child_function_kind` all match, have no warnings, and have untruncated call
and return streams. They expose direct name access, explicit context construction, and the
child-kind decision. The extra constructor call represents existing context-entry work; it does
not establish an extra responsibility or a complexity verdict. Behavioral protection comes
from tests executing the changed code, not from these syntax observations.

Scoped review covers every collector entry/exit, the class-profile subclass, original-node
consumers, captured-source profiles, and the complexity/structural measurement callers. Empty
scope, nested sync/async functions/classes, duplicate declarations, source metadata, restoration,
and subclass selection remain protected. No required follow-up was found. The immutable context
replaces the string protocol rather than wrapping it; no class-marker encoding remains in this
collector. Working is checked by the focused and complete suites. The result strengthens
Developed, Clear, Unique, and Coherent without a new coordination protocol; no material peer
loss was identified. This was the implementing agent's scoped review, not an independent trial.

Final full-state verification commands (results accompany the staged review):

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-context-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

## Slice 9: preserve declared function annotation syntax

### Preflight and test list

Slice 8 is committed as `cc83bda`; the workspace is clean. Select the remaining evidence gap
around type declarations: primitive-density counts discard the actual signature annotation
expressions. Consumers need those declarations when investigating whether a representation
protects distinctions. Syntax alone does not establish a type guarantee or enforcement.
The review-packet transport is closed after the prescribed support-server cleanup; bounded
source/caller/test inspection supplies the evidence. No support server is running or started.

Scope: add `annotation_sites` to found function profiles. Preserve source-ordered annotations
on the selected function's positional-only, positional-or-keyword, variadic positional,
keyword-only, and variadic keyword parameters, plus its return annotation. Parameter rows name
the parameter and its syntactic kind; return rows have a distinct tag. Include source spans
and normalized expressions. Retain at most 16 sites with total/truncation, normalize only the
retained expressions, and bound expression text at the existing 256 characters. Unannotated
parameters do not become inferred annotations. Include explicitly annotated `self`/`cls`.
Do not include local/nested declarations, type comments, or type-parameter declarations;
do not resolve names, evaluate annotations, run a checker, or infer decorator/inherited types.

Direct production composition is `_profile_matches`; callers are current exact/batch profiles,
captured-source profiles/snapshots, and class method profiles. Preserve unavailable/ambiguous
profile shapes, body-only call/return evidence, structural measurements, and annotation-density
semantics. The existing density helper deliberately excludes `self`/`cls` and return annotations;
it must not acquire the new stream's different selection policy. The focused evidence/profile/
snapshot baseline passed 96 tests.

Beck test list: public annotation stream for all five parameter kinds plus return; no declarations;
0/1/16/17 sites and independently bounded expression text; multiline/quoted/compound expressions;
async and explicit receiver annotations; nested/local/type-comment exclusions; no target-code
execution; all five profile consumers and historical capture. Add one meaningful red before
production edits, then minimal green and whole fast suite; characterize remaining boundaries
while green. Reuse existing source-span/expression formatting; no preparatory tidy is required.
All planned paths are tracked; no untracked-file dispositions are needed.

### Red, green, and representation review

The focused test for all five parameter kinds plus a return annotation failed against unchanged
production with `KeyError: 'annotation_sites'` (1 failed). The minimal implementation adds one
header collector/formatter using existing `_source_span` and `_expression_evidence`, and one
field in the shared found-profile producer. All 97 focused tests passed, then the complete
1,560-test suite passed (61.10 seconds). The remaining 20 focused examples are green
characterization of bounds, normalization, exclusions, unchanged density/body policies, and
historical provenance, rather than additional claimed red cycles. All 117 focused tests pass.

Compare the incumbent explicit evidence-stream functions, a generic stream registry/serializer,
and a new annotation record class. The new stream has one selection/assembly owner and one
transient AST/metadata pairing; it has no independent lifecycle or construction invariant
requiring a new class. A registry would introduce callbacks/options to accommodate different
site shapes and selection policies across existing streams. Keep an explicit annotation owner
and share the established span/expression mechanisms. Density and annotation evidence have
different selection promises: gathering their selection under one rule would change existing
meaning. Retain the density helper and prove that its counts do not clip with the new stream.

Replacement accounting: no old stream is removed. Add one bounded signature observation,
five explicit parameter-kind mappings, and one shared-profile composition point. Retain the
body walker, all measurements, validation/capture paths, expression clipping, and source-span
formatting. Normalization/serialization of an annotation occurs only after this stream's site
limit; the existing density calculation remains independently complete. This adds required
evidence work without multiplying producer paths across the five consumers. Developed/Clear
benefit from explicit parameter/return tags and preserved names/kinds; Unique/Coherent benefit
from sharing formatting and composition. It does not prove a Simple gain: this is added
behavior. No refactoring framework or semantic type resolver is justified by this admission.

While green, clarify the parameter-kind local name and rename the existing shared-consumer
contract test to cover signature and body evidence. Parameterize boundary cases, retain hand-worked
expected spans/kinds, and reuse the existing five-consumer test instead of copying transport
fixtures. No broader production or test abstraction improves the demonstrated responsibility.
No expectations were relaxed to make the new behavior pass.

Scoped post-slice review covers the new collector, sibling evidence streams, density selection,
found/unavailable/ambiguous profile composition, all five profile/snapshot consumers, and the
captured-report comparator (which continues to compare structural counts only). No required
follow-up was found within this admission. The stream preserves declarations, not checker
configuration/results, resolved type identities, or effective guarantees. These remain evidence
gaps for future consumer-driven work. The implementing agent performed this review; it was not
an independent reviewer trial.

All 117 focused checks pass after the green naming/test refactor (3.33 seconds). Untracked-file
dispositions: none; all seven changed paths were already tracked. No support server was started.
Final full-state verification commands (results accompany the staged review):

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-annotation-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

## Slice 10: preserve ordinary assignment syntax

### Preflight and test list

Resume from clean `0f87fbb`, after the independently completed remnant cleanup. That commit
does not change profile collectors or their successful-result contracts. The integrated
baseline passes all 1,580 tests (64.48 seconds), including 117 focused evidence/profile/snapshot
checks. No support server is running or started. The typed file review packet returned
`Transport closed`; use bounded source, caller, test, and sibling-skill inspection for this gap.

Representation-refactor-review asks reviewers to trace producer distinctions into consumers,
and its modularity guidance asks about caller preparation and repeated reconstruction. Existing
calls and returns describe expressions, but profiles omit the written assignment connecting
a result to its local target. Smallest admission: source-ordered `assignment_sites` for ordinary
`ast.Assign` statements in the selected function's lexical body. Retain the statement span,
normalized right-hand `value`, and the written top-level `targets`. Each target/value uses the
existing 256-character expression bound. Retain at most 16 assignment sites and 16 top-level
targets per retained site, with independent total/truncation metadata. Tuple/list unpacking is
one target expression, not a set of inferred component bindings. Chained targets retain their
written order. Nothing claims execution order, object identity, value propagation, reachability,
mutation effects, or a resolved producer/consumer relationship.

Keep the existing lexical walker and its nested-definition/lambda exclusions. Annotated,
augmented, and named-expression assignments are outside this admission; their expressions can
still appear in existing body streams. No assignments are inferred from annotations or imports.
Unreachable and conditional ordinary assignments remain syntax. All five profile/snapshot
consumers should receive the new stream from the shared producer; historical evidence must
come from captured bytes. Existing measurements and stream meanings remain unchanged.

Direct composition: `_function_evidence` is called by `_profile_matches`; exact/batch current
and captured-source functions and class method profiles use that shared producer. Source capture,
name selection, and transport schemas need no change. Inspect those callers and their existing
contract tests before editing. All planned paths are already tracked; no untracked dispositions.

Beck test list: one result assignment; empty/0/1/16/17 sites; chained/attribute/subscript/unpacking
targets; 1/16/17 target bounds; independently clipped target/value expressions; multiline source
spans; nested/signature/other-assignment exclusions; lexical source order and unsupported-measure
diagnostics; five public consumers and committed capture. No preparatory tidy is required.

### Red, green, and representation review

The focused assignment test failed against unchanged production with `KeyError:
'assignment_sites'` (1 failed). The minimal implementation adds ordinary assignments to the
existing body walk, one bounded formatter, and two independent limits. It uses existing source
span and expression normalization; no transport/capture change is necessary. All 118 focused
checks passed, followed by the complete 1,581-test suite (62.47 seconds). The additional 27
examples are green characterization, not additional claimed TDD red cycles. All 145 focused
checks then pass (3.81 seconds).

The green representation comparison considers the existing stream-specific collectors, a
generic evidence registry with callbacks, and a separate assignment/dataflow model. Preserve
the explicit stream owner: a registry would add configuration/dispatch around distinct payloads
and selection rules; a dataflow model would exceed the admitted observations. No new class is
justified for a transient AST-to-evidence projection. Share the existing lexical walker and
source/expression formatting. This makes construction/preparation syntax inspectable while
keeping semantic relationship judgment with the consumer.

Replacement accounting: add one AST-kind collection case, one bounded projection, and a new
evidence field. Retain the single body traversal, nested-scope policy, measurements, source
capture, target selection, and five consumer paths. No old responsibility is removed by this
feature, so no overall Simple gain is claimed. Shared formatting/traversal protects Unique and
Coherent; explicit target/value roles improve the usable representation (Developed/Clear).
The genuine addition is the observation and its bounded output, not a new inference engine.

Test refactor while green: gather the five-consumer request/path selection and incidental
repository setup in one parameterized fixture. Keep the existing signature/call/return examples
and every behavioral expectation; add a separate assignment example using that same fixture.
Independent hand-worked targets, normalized expressions, spans, bounds, and captured historical
values remain in tests. Tests do not inspect the collector's lists or helper identities.

A read-only in-process MCP demonstration on `FunctionCollector._visit_function` reports three
assignment sites: `qualname`, `kind`, and `definition`, with their right-hand expressions and
source spans, without clipping. Those observations make preparation before `CollectedFunction`
construction visible; they do not prove a semantic producer/consumer relationship. No external
support process was needed.

Scoped post-slice review covers ordinary/chained/unpacking/attribute/subscript assignments,
lexical exclusions, each independent bound, sibling call/return/annotation streams, structural
diagnostics, all five profile consumers, and historical byte capture. No required follow-up was
found within this admission. Other assignment forms, component bindings, cross-statement flow,
aliases, mutation semantics, and runtime relationships remain unadmitted. This is the implementing
agent's review, not an independent trial.

Untracked-file dispositions: none; all seven changed paths were already tracked. No support
server was started. Final full-state verification commands (results accompany staged review):

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-assignment-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

## Slice 11: preserve annotated initialization syntax

### Preflight and test list

Start from clean `4c1354e`, the approved ordinary-assignment slice with 1,608 passing tests.
The focused evidence/profile/snapshot baseline passes 145 checks. The review-packet transport
remains closed after prior lifecycle cleanup; bounded source/caller/test inspection supplies
the evidence. No support server is running or started.

Consumer question: what annotation and initializer are written when a representation's state
is prepared, such as `self.stack: list[Context] = []`? Signature `annotation_sites` excludes local
annotations, and ordinary `assignment_sites` intentionally excludes `ast.AnnAssign`. Add a
separate `annotated_assignment_sites` stream; do not broaden either existing selection policy.
Each source-ordered row preserves its statement span, normalized target and annotation,
`simple_name` (the parser's bare-name target flag), and optional initializer `value`. No written
initializer is `null`; explicit `= None` is an expression record. `simple_name` distinguishes a
bare name from parenthesized names/attribute/subscript targets; it is syntax, not a virtue score.
Retain at most 16 rows with total/truncation and the existing 256-character per-expression bound.
Preserve the shared lexical walk and all five consumers, including captured historical source.

No type resolution, enforcement, object identity, dataflow, target evaluation, or runtime write
effect is claimed. Annotated declarations without an initializer are not invented assignments
of a value. Class-body/nested declarations, signatures, and other assignment forms remain
outside this stream; existing body call/access streams retain their own syntax policies.

Direct composition is `_function_evidence` into `_profile_matches`, then exact/batch current
and captured-source functions and class method profiles. The stream can share source-span and
expression formatting without transport, selector, capture, or measurement changes. A possible
green refactor is gathering the nullable-expression rule shared with return evidence; preserve
the established distinction between no expression and the literal `None`. Return/profile
callers and their existing tests are part of that refactoring scope. No preparatory tidy needed.

Beck test list: annotated result; absent versus explicit-none initializer; bare/parenthesized/
attribute/subscript targets; 0/1/16/17 rows; target/annotation/value expression bounds; multiline
spans; nested/signature/other-assignment exclusions; independent ordinary/signature streams;
all five consumers and historical capture. All planned paths are tracked; no untracked
dispositions are needed. Write one meaningful red before the first production edit.

### Red, green, and representation review

The focused typed-initialization test failed against unchanged production with `KeyError:
'annotated_assignment_sites'` (1 failed). The minimal implementation adds one collection case
to the existing lexical walk and a separately bounded formatter. All 146 focused checks passed,
then the complete 1,609-test suite passed (62.82 seconds). The additional 30 cases characterize
green behavior: absence versus explicit `None`/string values, parser target flags, independent
bounds, spans, exclusions, body syntax versus measured operations, five consumers, and historical
capture. They are not additional claimed TDD red cycles. All 176 focused tests passed before
the green extraction (4.12 seconds) and after it (4.17 seconds).

Representation comparison: expanding ordinary assignments would change an existing selection
promise; merging locals into signature annotations would obscure different roles. A separate
stream reuses existing traversal and formatting while exposing the known distinctions. A new
record class or generic stream registry would add machinery around this transient projection
without an evidenced construction rule or variation to own. Keep the explicit stream owner.

The minimal green code repeated the optional-expression decision already used by return sites.
Extract `_optional_expression_evidence` while green. It accepts a missing AST expression or
a real expression, preserving the distinction between parser absence and a `None` literal.
Removed: two independently written nullable-expression conditionals. Retained: one conditional,
existing normalization/clipping, return-site semantics, and each stream's site admission/limits.
Added: the named helper and two calls. There is no new sentinel, state, or sequencing protocol.
Signature annotations still omit absent declarations; they do not adopt the initializer's null
representation. Independent old return examples and new initializer examples protect both roles.

This gives the optional-expression rule one home (Unique/Easy/Coherent), and makes typed state
preparation and absence explicit (Developed/Clear). The feature adds required observation work;
no overall Simple reduction is inferred from moving the conditional. No material peer loss was
identified in the green refactor. The tests parameterize boundary inputs and reuse the existing
five-consumer fixture without weakening or rewriting old expected results.

The read-only in-process MCP example `FunctionCollector.__init__` now exposes two typed
initializations: `self.stack: list[_DefinitionContext] = []` and
`self.definitions: list[CollectedFunction] = []`. Both have complete spans and unclipped
expressions. These observations describe source preparation, not enforced element types.

Scoped review covers declarations with/without values, target flags, all independent bounds,
existing body/signature streams, return evidence, structural measures, five consumers, and
historical capture. It found a documentation follow-up: the call-stream exclusion describes
signature annotations, not body annotation expressions. Clarify that wording and characterize
the existing syntax/measurement distinction: two written calls can accompany an operations
count of two because the measurement excludes the annotation expression while counting the
assignment and initializer call. No collector or measurement policy change is made. No other
required follow-up was found. This is the implementing agent's review, not an independent trial.

Untracked-file dispositions: none; all seven changed paths were already tracked. No support
server was started. Final full-state verification commands (results accompany staged review):

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-annassign-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

## Slice 12: identify incoming-call evidence by captured source bytes

### Preflight and test list

Slice 11 is committed as `a2e943c`; the workspace is clean and its exact state passed 1,639
tests. The resumed focused incoming-call/source/class-profile baseline passes 91 checks. No
support server is running or started. The two-file Otter review packet returned `Transport
closed`; use bounded source, tests, and caller inspection for the missing evidence.

Periodic obsolescence check, prompted by the user's request: trace recently edited profile,
source, and snapshot entry points to production callers. `SnapshotSource.snapshot` is called
by `SnapshotState.snapshot_function`, which the typed single-snapshot operation invokes;
`profile_python_source` serves that live path as well as tests. Keep both. The tree collector
has production consumers in profiles, imports, density, groups, duplicates, discriminations,
external field rules, tests mapping, and literals. A tree-only view is still a needed contract.
No obsolete method or test-only production mode is established in this bounded check.

Consumer question: which exact bytes produced incoming-call observations that may be reused
while code is changing? Add `source` to each parsed `python.imported_call_sites` file row,
containing the existing `PythonSource.identity()` fields: relative path, byte count, SHA-256.
The identity and AST must derive from one immutable capture. Never reopen the path to hash it.
Unavailable/unparsed rows retain their current shape, without invented identity or counts.
The report remains working-tree evidence, not an atomic multi-file/Git snapshot or an
authenticity/runtime-target certificate. Source identity does not resolve a call's target.

Scope: extract tracked-source capture/admission into `collect_tracked_python_sources`, yielding
existing `PythonSource` values. Keep `collect_tracked_python_trees` as the parsed projection for
its live callers, preserving its tuple shape, order, warning/read-error policy, and bounds.
The incoming-call analyzer consumes captures, parses through the existing warning policy, and
serializes observations plus identity. `PythonSource.parse` remains live; do not add a new
parser mode or alternate return type. No selectors, tool schemas, or syntax admissions change.

Beck test list: source identity and candidate observations survive a file edit after capture;
single selected-file read; raw newline/UTF-8 byte identity; stable repeat queries and changed
bytes; request order and empty candidate rows; unavailable/invalid/read-failure rows without
identity; source-admission/warning parity for existing tree consumers. Existing expressions,
binding/gap streams, and limits remain protected. No preparatory tidy is required. All planned
paths are tracked; no untracked-file dispositions are needed.

### Red, green, and representation review

The focused one-capture test failed against unchanged production with `KeyError: 'source'`
(1 failed). It edits the test-owned file immediately after its read and requires both syntax
observations and identity to describe the original bytes. The minimal implementation extracts
tracked-source capture, leaves the existing parsed projection in place, and composes identity
with the incoming-call row. All 118 focused checks passed, followed by the complete 1,640-test
suite (60.44 seconds). The additional 11 focused cases are green characterization, not additional
claimed TDD red cycles. They protect raw UTF-8/newline bytes, repeatability, comment-only edits,
empty parsed files, read failures, and the capture/tree views' warning policies. Existing unavailable
row tests continue to reject invented source metadata. All 129 focused checks pass (6.18 seconds).

Representation comparison: rereading paths to calculate a digest could identify different bytes
from those parsed, while a return-shape flag on the tree collector would make callers select and
interpret incompatible payloads. A parallel capture loop would duplicate file admission and
read-error policy. Choose the existing immutable `PythonSource` as the phase product and one
capture iterator, with the old tree projection retained for production consumers that need it.
The incoming-call analyzer parses that same value and calls its existing identity method.

Replacement accounting: move the old combined loop's read/admission responsibility to the
capture owner; retain parsing/warning serialization in `PythonSource.parse`, and retain the old
tree iterator's signature, tuple shape, order, and policy through delegation. Remove the old
inlined read loop from that parsed view; do not retain a second implementation. Add one capture
iterator and a source record per parsed row. No new parser API, source type, cache, include-source
flag, syntax resolver, or second file read is introduced. This preserves provenance through a
boundary that previously discarded it (Developed/Clear), while admission remains authoritative
(Unique/Coherent/Easy). Hashing captured bytes is required new work; no overall Simple gain is
claimed from extracting the loop or shortening an analyzer.

Test refactor while green: parameterize newline and bounded/unbounded read-failure cases, keep
expected identities based on explicit raw fixture bytes, and remove a local `Path` import now
obviated by the shared module import. Do not call production identity code to generate expected
answers or add tests for private delegation. The first read-race counterexample remains intact.

Scoped post-slice review covers selected-file admission, raw-byte capture, parser warning policy,
legacy tree/function consumers, incoming-call shape/order/bounds, unavailable rows, and snapshot
source ownership. The obsolescence check confirms both capture consumers are production-used;
the old tree view and single-snapshot/profile chain remain live. No dead production entry point
or mode is established, and no further required follow-up was found. The redundant test import
is removed. This is the implementing agent's bounded review, not a whole-repository dead-code
proof or an independent reviewer trial.

Untracked-file dispositions: none; all seven changed paths were already tracked. No support
server was started. Final full-state verification commands (results accompany staged review):

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-incoming-provenance-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

## Slice 13: named incoming-call evidence values

Preflight: preserve the incoming-call MCP response exactly while replacing root/file/stream
dictionary navigation with role-bearing values. This is characterization and green refactoring,
not a new feature or a claimed red/green cycle. The smallest promise is unchanged source identity,
observations, unavailable rows, request order, limits, warnings, and envelope serialization.
Direct production callers: the operation registry consumes `find_imported_call_sites` through the
server's existing `to_dict` boundary; `SnapshotSource.metadata` is the other caller of
`PythonSource.identity`. Both callers must migrate with the representation. Domain tests will use
path-keyed files and named attributes; an independent whole-envelope characterization keeps the
transport contract explicit. No runtime target inference is added.

The approved provenance slice is committed as `7002cc1`. The workspace was clean before this
slice. Otter's native transport was unavailable for the bounded review packet; the fallback was
bounded source/caller/test inspection. No additional support server is started.

### Supporting repair preflight: exact early Unix history bounds

The first full run had five history failures (1,647 passed); those five passed immediately
in isolation. A second full run outside the sandbox had three history failures (1,649 passed).
Git 2.98.0 resolves `--since=@1` and `--since=@123` to now, but `--since=@1 +0000` to timestamp 1.
The preceding sandbox explanation was insufficient. This baseline defect makes same-second
fixture histories disappear nondeterministically. The batch is explicitly broadened to include
this small supporting correctness repair rather than hiding failures or claiming a green state.

Scope/direct callers: `GitCliHistory.commit_metadata` and `commit_file_changes` construct the
same Unix lower bound for all history collectors. Admit no new operation: preserve exact positive
Unix-second query meaning, including small timestamps. Add an old dated fixture for both public
readers and run it unchanged before adjusting the two CLI arguments. Existing runner contracts
will document the explicit UTC offset. No new date parser, mode, or timestamp abstraction.

Green refactoring scope refinement: rename the envelope's Python member, response-success
parameter, and the two server success-result locals from `data` to `evidence`. Direct callers
are positional, and the envelope/dispatch characterization remains green (26 passed). The public
JSON key stays `data`; no schema or external keyword-call migration is claimed. This puts the
role name at the actual transport owner rather than only improving test-local names.

### Evidence and resulting representation

The new independent whole-envelope characterization passed against unchanged production as part
of 160 focused checks (9.27 seconds); there is no claimed red for the representation change.
The Git repair has separate genuine red evidence: all four old-commit cases failed with empty
histories before production edits. Adding the UTC offset to both existing Git lower-bound
arguments restored those checks, 89 focused checks, and the complete 1,656-test suite (65.21
seconds). The regression was strengthened while green with a second fixture at Unix second 60:
queries since 1 include both commits, while queries since 123 exclude the earlier commit.

Test refactoring while green: domain tests now call the analyzer and select `report.files[path]`,
then access named source identity and observation streams. Preserve the capture/edit race,
raw-byte expectations, independent literal observations, ordering, and independent stream bounds.
Keep native validation, repository rejection, discovery, and the whole response contract at the
MCP boundary. No generic dictionary navigator or production convenience API exists only for tests.
After this refactoring and the transport-role renames, all 215 focused checks pass (9.72 seconds).
Final complete-state verification results accompany the staged review.

Replacement accounting:

| Incumbent mechanism | Resulting owner |
| --- | --- |
| Source metadata dictionary shared between two consumers | `SourceIdentity`, serialized by each transport owner |
| `_bounded` helper producing count/flag/list dictionaries | `ObservationSites.bounded`, with truncation derived from count and retained sites |
| Optional parsed-row fields and status dictionaries | Distinct parsed and unparsed file evidence values |
| Root dictionary with separately assembled coverage and file list | `ImportedCallReport`, path-keyed files, derived coverage, ordered wire projection |
| Domain tests navigating envelope/file-list offsets | Named report/file/stream access; wire layout checked at its boundary |
| Python members and locals named `data` at success construction | `evidence`; the existing JSON spelling remains compatible |

A renamed local or test dictionary accessor would leave the graph's shape and missing-field
assumptions distributed. A generic dot-dictionary adapter would disguise that protocol. Choose
values that own actual construction/projection decisions, using the existing server serialization
hook. No second envelope adapter, report registry, resolver, schema migration, or dependency is
introduced. New declarations and serializer methods replace existing dictionary construction;
they are not merely wrappers around the old root/file graph. All new methods have production
callers. Clear/Developed improve through role names and explicit outcomes; Unique/Easy improve
through derived coverage and ownership of projections. The representation adds named vocabulary
and a mapping copy; it does not establish a net reduction in operators or execution paths, so
no unsupported overall Simple gain is claimed.

Scoped post-slice review covers the changed analyzer, its operation registration/serialization,
source identity's snapshot caller, sibling capture/tree views, unavailable-file and warning
policies, stream limits, and both Git history readers. Remove the obviated `_bounded` dictionary
helper; no references or parallel implementation remain in this analyzer. Retain the production-used
capture/tree views and snapshot/profile chain. The success envelope has no remaining Python field
or local named `data` in its changed construction path. No additional required fix or established
test-only production method was found. This is a bounded implementing-agent review, not a
whole-repository dead-code proof.

Remaining boundary: individual observation and warning records are still dictionaries; nested
syntactic enclosure records remain there too. The new frozen containers are not a claim of deep
immutability. Extending named representations to those records or sibling profile reports is a
possible subsequent slice, not silently included here. Otter still supplies observations only;
virtue assessments and refactoring choices above are the implementing agent's judgments.

Untracked-file dispositions: none; all eleven changed paths were already tracked. No additional
support server was launched. The existing support process is stopped and the process table
checked before entering the commit protocol. Verification commands for the final exact state:

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-named-evidence-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```

## Slice 14 preflight: retain named incoming-call syntax observations

Begin from clean commit `0b8f5d4`. The native Otter transport remains closed; after checking
that no server existed, one owned stdio MCP session connected, passed ping, discovered 51 tools,
and returned `git.review_packet.file` for the incoming-call analyzer. Bounds: since 1796083200,
limit 8, HEAD `0b8f5d4`; history is truncated. The packet is retained outside the checkout at
`/private/tmp/otter-kr-observation-review-packet.json`. Observations are evidence, not design
judgments. Do not equate its duplicate `asdict` projections with duplicated domain knowledge.

Scope: retain matching-import, call-candidate, binding, gap, and lexical-enclosure values through
collection and bounded streams; preserve the MCP shape exactly. The live chain is the AST visitor,
`_file_evidence`, `ObservationSites`, `ParsedFileCallEvidence`, the registered analyzer, and the
server's existing serialization boundary. The source/snapshot APIs and other analyzers are outside
this slice. Smallest promise: the same syntactic observations, optional import-origin fields,
coordinates, enclosures, ordering, and independent 16-site limits. This is characterization and
green refactoring; no new behavior is admitted and no artificial TDD red will be claimed.

The incumbent serializes lexical context during traversal and makes stream sorting and consumers
recover fields from dictionaries. A generic dictionary adapter retains those conventions; a
shared optional-field record obscures which observations have which facts. Choose distinct syntax
records and named import origins, with homogeneous typed streams and serialization at the edge.
Binding kind remains an observed syntax label; no inference moves into Otter. Keep warnings in
the existing flat contract. Remove helpers only when this migration obviates their production role.
Characterize all optional import-origin fields before production edits; retain existing independent
whole-envelope, lexical-context, source-capture, and stream-bound examples. All planned paths are
tracked; no untracked disposition is needed. Stop the owned session in cleanup before staging.

### Characterization, green migration, and scoped review

Before production changes, all 63 incoming-call tests passed (2.50 seconds), including three
new independent import-origin projections. An initial wrong expected column in one new fixture
was corrected against the literal source (18 for `from other import f as quote`); that test-author
mistake is not a TDD red. After production migration, the four focused wire-contract checks passed
(0.86 seconds). Migrating direct domain-test callers from dictionary fields to attributes retained
their independent expected facts; all 63 checks passed (2.37 seconds), then all 1,659 tests passed
(67.31 seconds). There is no new external behavior or claimed strict-TDD feature cycle.

Test refactoring while green: unpack single binding/gap observations instead of repeating index
lookups, preserving assertions about their exact cardinality. Retain the complete independent
response, import-origin projection, source-race, and lexical-enclosure checks. Expected coordinates
remain hand-worked from fixtures rather than generated by production code. Final checks follow
this refactoring; results and exact commands accompany staged review.

Replacement accounting: four dictionary shapes become matching-import, call-candidate, binding,
and scope-gap records. Two explicit import-origin forms replace `_binding`'s arbitrary `**facts`.
The existing lexical definition value now travels to the observation consumer; it is no longer
serialized on each traversal observation. Typed bounded streams own source ordering and project
records only when serializing. The `asdict` serializers are per-record contract projections,
not a reason to invent a serializer superclass or registry. No string-key compatibility accessor,
new AST traversal, optional-field bag for all observations, or inference engine is introduced.

Remove the obviated `_position` dictionary-expansion helper and `_DefinitionSite.to_dict` method;
the latter's former production role is now handled by the enclosing observation's projection.
Keep `_enclosing_definition`: its three production callers still need the stack's current lexical
value. Every new serializer has a production stream caller. The two origin records have no
convenience methods; their fields are consumed by the binding serializer. This bounded obsolescence
review found no additional dead production entry point. Method-only text searches cannot establish
that dataclass fields consumed by serialization are unused.

The follow-up typed Otter profile query found `_CandidateCollector._binding`,
`_CandidateCollector.visit_Call`, and `ObservationSites.bounded` with no warnings. Raw results are
retained at `/private/tmp/otter-kr-observation-values-profiles.json`; source spans and bounded
expression streams remain evidence rather than a design verdict. The packet also reports
truncated dependency edges; neither that packet nor this scoped review proves whole-repository
absence of callers. Bounded source/test reference inspection covers the changed value consumers.

Resulting design assessment: Clear/Developed improve because site meaning, lexical context, and
import-origin distinctions survive internally. Easy improves for consumers that need those facts:
they no longer reconstruct leaf record layouts. Source-order and serialized field meaning remain
unchanged. Named declarations and constructors add vocabulary; explicit origin projection adds
one serialization decision, replacing the former `**facts` assembly convention. No net overall
Simple or Brief improvement is claimed merely from introducing types. The existing tuple streams
and these frozen leaf values remove mutable syntax dictionaries from this analyzer's domain
report. Warnings retain their existing flat mutable dictionaries; this is not a promise of complete
report immutability or a migration of other analyzers.

Scoped post-slice review covers visitor selection, declaration/binding context, unsupported scopes,
stream ordering/limits, parsed-file projection, registered analyzer serialization, and existing
whole-envelope/rejection tests. No further required fix was found. All three changed paths were
tracked; untracked-file dispositions: none. One owned support session was used, with no parallel
one-shot server. It is closed through its client context/finally cleanup and the process table
verified empty before staging.

Final exact-state commands:

```shell
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -o addopts= -q -p no:cacheprovider --basetemp=/private/tmp/otter-kr-observation-values-final
.venv/bin/python -m ruff check --no-cache .
.venv/bin/python -m ruff format --check --no-cache .
git diff --check
```
