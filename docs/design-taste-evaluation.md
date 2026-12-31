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
