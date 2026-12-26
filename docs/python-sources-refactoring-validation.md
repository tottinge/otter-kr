# Extract shared Python source collection

Historical slice record: the full sequence is complete through `a61a25c`.
Descriptions of remaining work and workspace state below apply only to their
recorded checkpoints. See the [completion validation](python-sources-completion-validation.md)
for the final design and verification. The before/after Mermaid diagrams are retained.

Baseline: `a05ca58da0e36fb8c6fef9d1f7b9386481badcad`. This is the first
behavior-preserving slice of the source-collection refactoring. The diagrams show
module dependencies in this slice; arrows mean “imports or uses,” not runtime
execution order. Labels describe responsibilities, not additional classes.

## Preflight

Concept: tracked Python source parsing and qualified function discovery.

The complexity analyzer owns `_collect_tracked_python_trees`,
`_collect_tracked_functions`, `_CollectedFunction`, and `_FunctionCollector`.
Structural measurements and function/class profiling use these declarations.
Class profiling subclasses the collector to recognize qualified class names;
captured-source profiling also uses it without enumerating repository files.
Function profiling legitimately continues to use complexity's metric calculation.

The current representation makes multiple analyzers depend on private source
infrastructure inside one peer analyzer. This is an ownership/coherence concern;
the moved algorithms are already shared, so this slice does not claim to remove
duplicated parsing algorithms across the repository.

Smallest change: extract those four declarations into `python_sources.py`, expose
them without leading underscores, and redirect their existing callers. Retain
`PythonSource` as the owner of captured bytes, identity, decoding and parsing.
Keep complexity calculations and analyzer-specific observations in their owners.

Expected gain: Developed and Coherent through an explicit shared source boundary;
Clear and Easy are review judgments about where maintainers should look. The
tradeoff is one module and a shared visitor contract, including class profiling's
existing inheritance. No caching, configuration framework or new processing layer
is introduced. No new behavior is admitted and no strict red TDD cycle is claimed.

Existing behavioral tests cover ordinary/nested function identity, methods,
ordering, parse diagnostics, target selection, captured bytes, ambiguous matches,
class profiling and snapshot callers. A first test command referenced nonexistent
profile test filenames and collected no tests; the corrected focused baseline
passed **329 tests** against unchanged production code.

## Before

```mermaid
flowchart TD
    SC["Structural measurements"] --> CF
    FP["Function profiles"] --> CF
    CP["Class profiles"] --> CF
    FP --> CM
    subgraph COMPLEXITY["python_complexity.py"]
        CM["Complexity calculation and reports"] --> CF
        CF["Private tree and function collectors; qualified names"]
    end
    CF --> FILES["TrackedFileSource / GitCliFileSource"]
    CF --> PS["PythonSource: captured bytes, identity, decoding, parsing"]
    NP["Neighborhood and test analyzers: separate parsing loops"]
```

The separate parsing loops are shown as context. They are not users of the
complexity module's collectors at this baseline.

## After

```mermaid
flowchart TD
    CM["python_complexity.py: calculations and reports"] --> SOURCES
    SC["Structural measurements"] --> SOURCES
    FP["Function profiles"] --> SOURCES
    CP["Class profiles"] --> SOURCES
    FP --> CM
    SOURCES["python_sources.py: tree and function collection; qualified names"]
    SOURCES --> FILES["TrackedFileSource / GitCliFileSource"]
    SOURCES --> PS["PythonSource: captured bytes, identity, decoding, parsing"]
    NP["Neighborhood and test analyzers: separate parsing loops"]
```

The new module owns `collect_tracked_python_trees`, `collect_tracked_functions`,
`CollectedFunction`, and `FunctionCollector`. Consumers retain report sorting,
serialization, metric rules and match selection. The remaining function-profile
arrow to complexity represents the metric calculation, not source collection.

## Behavior boundary

Preserve tracked-file enumeration order, qualified names and method classification,
coordinates, source bytes, warning text and target filtering. Targeted reads keep
the existing regular-file/path checks and unreadable-file warning; untargeted
read errors keep propagating. Diagnostics and report schemas do not change.

This extraction relocates existing declarations mechanically using AST source
spans and token-level identifier replacement. Before writing, the extraction
script compares the moved declaration bodies and signatures after renaming. A
separate post-extraction check compares all 44 top-level declarations across the
four existing consumer modules and the new module against the committed baseline.
Those complete AST comparisons include decorators and nested bodies, ignore source
coordinates, and normalize only the four renamed identifiers. All 44 match.

## Verification and scoped review

The same focused selection passes **329 tests** after extraction. The complete
fast suite passes **628 tests** with:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider
```

The direct virtual-environment commands avoid dependency resolution and cache
writes; they run the pytest and Ruff checks used by the repository scripts.
`ruff check --no-cache .`, `ruff format --check --no-cache .`, and
`git diff --check` pass. Ruff organized the two changed import blocks; no metric,
parsing or visitor logic changed. No existing tests or expected results changed,
and no new tests were needed for this mechanical extraction with existing
behavioral coverage. There is no red result for new behavior.

Scoped review covers all four consumers, the moved declarations, captured-source
profiling, class-collector inheritance, target filtering and error branches,
qualified-name construction, report ordering and serialization. No references to
the four old private names remain in production or tests. The new module depends
only on the existing file-source boundary and PythonSource; it does not import an
analyzer. The remaining function-profile dependency on complexity is intentional.
No additional production change was warranted in this slice.

Working is supported by unchanged declaration ASTs and the green suite. The
representation improvement is the explicit ownership of source collection and
qualified-name discovery outside a peer analyzer. The maintenance work removed is
having to locate or borrow private infrastructure from complexity when working on
another consumer. This is an ownership/dependency improvement, not a reduction in
parsing work, a runtime optimization, or proof of faster future changes. The added
module and existing visitor inheritance remain the principal indirection costs.

The Mermaid blocks were reviewed against the imports; no graphical renderer was
run. Both diagrams intentionally simplify analyzer-internal calls.

## Scope after the first slice

At this checkpoint, neighborhood and test analyzers retained their own source
loops and diagnostic contracts. Later slices and the completion batch migrated
those consumers while preserving their distinct outputs.

The new production module and this report are intended additions. No commit or
push is part of this change. No support server is started for this slice.


## Second slice: test mapping uses shared source collection

Baseline: `21cf583`. The first extraction was committed before this slice began.
The following diagrams preserve the next step separately for the experience report.

Preflight: `find_tests_for_symbols` repeats file enumeration, decoding, AST parsing
and the same decode/syntax warning policy already owned by PythonSource. Its
single-symbol wrapper and the frontend, review packet, variable-cluster and
external-field callers depend on the resulting test evidence. No new behavior is
admitted. Replace only that source loop with `collect_tracked_python_trees`;
retain symbol validation, batch behavior, parent mapping, import/name evidence,
report sorting and warning ordering in the test mapper.

The source boundary changes from text reading with universal newline translation
to captured bytes parsed by PythonSource. Characterization before production edits
protects LF, CRLF and CR evidence coordinates and missing tracked-file propagation.
The newline cases passed first; the missing-file case and existing mapper/caller
selection then passed **34 tests** against unchanged production code. This is
green-before/green-after characterization, not a strict red TDD cycle.
Existing cases independently protect decode/syntax warnings and report ordering.

```mermaid
flowchart TD
    CALLERS["Frontend, review packets, variable clusters, external-field rules"] --> MAPPER
    MAPPER["Test mapper: symbol validation, evidence and reports"] --> LOCAL
    LOCAL["Local enumeration, text decoding, parsing and warnings"] --> FILES
    EXISTING["Complexity, structural measurements, function/class profiles"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

```mermaid
flowchart TD
    CALLERS["Frontend, review packets, variable clusters, external-field rules"] --> MAPPER
    MAPPER["Test mapper: symbol validation, evidence and reports"] --> SHARED
    EXISTING["Complexity, structural measurements, function/class profiles"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

The second diagram describes this slice's resulting dependencies. Neighborhood
analyzers retain separate loops; their diagnostics differ and are outside this
slice. No new policy flags, wrappers or caches are needed for the test mapper.

Post-migration verification: the same focused selection passed **34 tests**;
`UV_CACHE_DIR=/private/tmp/otter-kr-uv-cache UV_NO_SYNC=1
PYTHONDONTWRITEBYTECODE=1 ./full_test` passed **632 tests**, Ruff lint/format,
and whitespace checks. The four added cases also ran against the incumbent before
migration. Existing expectations remain unchanged. No further test refactoring
was warranted: the new cases exercise observable evidence and error outcomes
through the mapper's public entry point, without asserting helper calls.

A temporary differential probe compared complete batch results against `21cf583`
for twelve cases: four source examples across LF, CRLF and CR, each accompanied
by an invalid-UTF-8 file. It includes aliases, multiple/repeated requested symbols,
nested async scopes, syntax errors and multiline strings. All results matched.
This is finite corroboration, not exhaustive proof; the four boundary cases are
retained as automated tests in `tests/test_python_tests.py`.

Scoped review covers mapper validation/error precedence, empty symbol batches,
file-source injection, shared collector defaults, warning text/sorting, parent
mapping, matching imports, evidence sorting and its direct callers. File read
errors still propagate; decode/syntax failures still produce warnings. Symbol
analysis and serialization remain in the mapper. No further change is required
in this slice. The import analyzer also has a potentially compatible source loop;
that is a separate follow-up, as are neighborhood diagnostic differences.

Representation improvement: the mapper no longer owns duplicate decode/syntax
warning construction or tracked-source parsing. Changes to those shared rules
now have one owner for this consumer. Unique, Coherent and Brief improve without
a new abstraction; the cost is one dependency on the source-collection module.
No reduction in per-request parse count or runtime speedup is claimed.

This slice changes the mapper, its behavioral tests and this design record. There
are no new untracked paths, ignore/delete decisions, support servers, commits or
pushes in this second slice.


## Third slice: import analysis uses shared source collection

Baseline: `b331f4f`. The test-mapper migration was committed before this slice.

Preflight: `import_python` owns another tracked-file enumeration, UTF-8 decode,
AST parse and warning loop. Its decode/syntax warning format and read-error
propagation match the shared collector. Direct consumers include graph analysis,
review context and the frontend; structural neighborhoods reuse its relative
import resolution. This slice replaces only source collection and retains module
identity, relative-import resolution, unresolved-import warnings, edge construction
and final sorting in the import analyzer. No new behavior is admitted.

Before production edits, characterize package-initializer import identity and
line numbers across LF/CRLF/CR while another tracked file has invalid UTF-8;
characterize propagation of a missing tracked file separately. Existing examples
protect tracked-only scope, ordinary import edges, unresolved relative imports,
syntax warnings and deterministic ordering. This is a characterization-backed
refactoring, not a new-behavior red/green TDD claim.

### Before import migration

```mermaid
flowchart TD
    CALLERS["Frontend, graph analysis, review context"] --> IMPORTS
    IMPORTS["Import analyzer: module identity, import edges and reports"] --> LOCAL
    LOCAL["Local file enumeration, decoding, parsing and source warnings"] --> FILES
    EXISTING["Complexity, profiles, structural measurements, test mapping"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

### After import migration

```mermaid
flowchart TD
    CALLERS["Frontend, graph analysis, review context"] --> IMPORTS
    IMPORTS["Import analyzer: module identity, import edges and reports"] --> SHARED
    EXISTING["Complexity, profiles, structural measurements, test mapping"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

The diagrams show the source-collection dependencies affected by this slice.
Structural neighborhoods still use the import analyzer's relative-target resolver;
they retain their own source parsing and distinct diagnostics. The relative-target
resolver itself is unchanged.

Verification: the new newline/decode-warning cases passed first against unchanged
production code. The missing-file case and existing import, review, neighborhood
and graph selections then passed **30 tests** before migration (22 and 8 in two
commands), and the same selection passed **30 tests** afterward. An initial test
command referenced a nonexistent graph test filename and collected nothing; the
corrected selection used `tests/test_evidence_graph.py`. No failing behavior test
is claimed. Existing expected results were not rewritten.

`UV_CACHE_DIR=/private/tmp/otter-kr-uv-cache UV_NO_SYNC=1
PYTHONDONTWRITEBYTECODE=1 ./full_test` passed **636 tests**, Ruff lint/format
and whitespace checks. A finite differential probe compared twelve complete
import reports against `b331f4f` across four source examples and LF/CRLF/CR, each
with an invalid-UTF-8 tracked file. Package identity, aliases, unresolved relative
imports, nested imports, multiline strings and source-warning reports matched.
The four new boundary cases remain in `tests/test_python_imports.py`.

Scoped review covers injected/default file sources, directory validation,
relative-path reconstruction, package initializer detection, source module names,
relative-target resolution, source versus import-specific warning ownership,
edge/warning ordering, report serialization and the graph/review/frontend callers.
The shared collector does not import the analyzer, so this adds no import cycle.
No further production or test refactoring is warranted in this slice. The new
tests describe observable reports and file-read failure, without locking down
collector calls or internal traversal.

Representation improvement: import analysis no longer maintains its own source
acquisition, decoding, syntax parsing or source-warning construction. Import
resolution and unresolved-import diagnostics retain their domain owner. Unique,
Coherent and Brief improve through reuse of an existing boundary; no policy flags
or new abstractions were introduced. Reading bytes instead of text is covered by
newline characterization, but this is not a claim of exhaustive equivalence or
runtime acceleration.

This slice changes only the import analyzer, its behavioral tests and this record.
All paths were already tracked; there are no add/ignore/delete dispositions.
No support server was started. This third slice remains uncommitted, and nothing
was pushed. Remaining neighborhood loops need attention to their distinct
parse-failure formats before migration.


## Fourth slice: repeated literals use shared source collection

Baseline: `62acd8b`. Import migration was committed before this slice began.

Preflight: `find_repeated_literals` has the same tracked-file enumeration,
decode/syntax warning policy and read-error propagation as the shared collector.
The direct production caller is the frontend's `python.literals` operation.
Replace only source collection; retain literal classification, trivial-value
exclusions, cross-file grouping, occurrence ordering and report serialization in
the literal analyzer. No new behavior is admitted.

Characterization before production edits protects multiline string values and
literal coordinates across LF/CRLF/CR alongside invalid-UTF-8 and invalid-Python
files; a separate example protects missing tracked-file propagation. This is
green-before/green-after characterization, not strict red TDD. Existing examples
protect repeated constants, trivial exclusions and tracked-only scope.

### Before literal migration

```mermaid
flowchart TD
    FRONTEND["python.literals frontend"] --> LITERALS
    LITERALS["Literal classification, grouping and reports"] --> LOCAL
    LOCAL["Local enumeration, decoding, parsing and source warnings"] --> FILES
    EXISTING["Complexity, profiles, structural measures, test mapping, imports"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

### After literal migration

```mermaid
flowchart TD
    FRONTEND["python.literals frontend"] --> LITERALS
    LITERALS["Literal classification, grouping and reports"] --> SHARED
    EXISTING["Complexity, profiles, structural measures, test mapping, imports"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

Verification: the multiline/newline cases passed first against unchanged
production code. After adding the missing-file case, the focused literal and
frontend selection passed **8 tests** before and after migration:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider tests/test_python_literals.py tests/test_mcp_frontend.py -k literal
```

`UV_CACHE_DIR=/private/tmp/otter-kr-uv-cache UV_NO_SYNC=1
PYTHONDONTWRITEBYTECODE=1 ./full_test` passed **640 tests**, Ruff lint/format
and whitespace checks. All four characterization cases remain automated in
`tests/test_python_literals.py`. Existing expectations are unchanged; there is no
new-behavior red result. Tests exercise public reports and the read-error outcome;
no further test refactoring was warranted.

Scoped review covers tracked-file injection, directory validation, literal
classification and trivial exclusions, grouping across files, occurrence ordering,
source warnings and their ordering, missing-file propagation, report serialization
and both typed/frontend routes. The shared collector supplies only parsed source;
`_LiteralCollector` and `_literal_info` remain unchanged. No additional production
change is warranted in this slice.

Representation improvement: the literal analyzer no longer owns a duplicate
source-reading/parsing loop or source-warning construction. Unique, Coherent and
Brief improve by reusing the established source boundary; no new abstractions or
policy flags are introduced. The source read changes from text to bytes, with
multiline literal values and coordinates protected across all three newline forms.
This is not a claim of exhaustive equivalence, reduced parsing work or speedup.

This slice changes only the literal analyzer, its behavioral tests and this
record. All paths were already tracked, so there are no add/ignore/delete
dispositions. No support server was started. This fourth slice is uncommitted,
and nothing was pushed. Other analyzers with the same warning contract remain
migration candidates; neighborhood/inventory consumers need separate treatment
of their distinct failure and metadata contracts.


## Fifth slice: type discriminations use shared source collection

Baseline: `5e590f0`. Literal migration was committed before this slice began.

Preflight: `find_type_discriminations` repeats tracked-file enumeration, UTF-8
decoding, AST parsing and the source-warning policy already owned by the shared
collector. Its direct production caller is the frontend's `python.discriminations`
operation. Replace that source loop only; retain type-name validation, enum/type
declaration detection, comparison and lookup collection, ordering and serialization
in this analyzer. No new behavior is admitted.

Characterization before production edits extends the existing complete enum,
comparison and lookup example across LF/CRLF/CR without changing any expected
fields. Separate cases protect decode-warning continuation and missing-file
propagation. Existing examples protect syntax warnings and sorting. This is a
characterization-backed refactoring, with no strict red TDD claim. Parameterizing
the full existing example avoids duplicating its independent report expectations.

### Before type-discrimination migration

```mermaid
flowchart TD
    FRONTEND["python.discriminations frontend"] --> ANALYZER
    ANALYZER["Type validation, declarations, comparisons, lookups and reports"] --> LOCAL
    LOCAL["Local enumeration, decoding, parsing and source warnings"] --> FILES
    EXISTING["Complexity, profiles, structural measures, tests, imports, literals"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

### After type-discrimination migration

```mermaid
flowchart TD
    FRONTEND["python.discriminations frontend"] --> ANALYZER
    ANALYZER["Type validation, declarations, comparisons, lookups and reports"] --> SHARED
    EXISTING["Complexity, profiles, structural measures, tests, imports, literals"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

Verification: the extended enum/report example passed three newline cases
against unchanged production code; the decode-warning case then passed separately.
After adding the missing-file case, the focused analyzer/frontend selection passed
**8 tests** before and after migration:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider tests/test_python_discriminations.py tests/test_mcp_frontend.py -k discrimination
```

Lint requested bytes literals instead of encoding constant fixture strings. The
fixture was simplified without changing expected results; the focused selection
passed again. The complete prescribed `./full_test` passes **644 tests**, Ruff
lint/format and whitespace checks, using the same contained environment as the
preceding slices. The final suite is rerun after the fixture and record updates
so the final workspace has complete verification. No behavior failure or strict
red result is claimed.

Scoped review covers type-name/directory validation order, injected/default
tracked sources, declaration/member detection, chained comparisons, dictionary
keys and subscripts, coordinate preservation, warning text/sorting, all three
evidence-stream sort orders, report serialization and typed/router frontend
callers. `_DiscriminationCollector` and all domain helpers remain unchanged.
The shared collector introduces no analyzer dependency or new policy flag.
No further production change is warranted in this slice.

Test-refactor decision: extend the existing full enum example rather than copying
its expected report into a second test. Only fixture construction changes to
control newline bytes; existing expected evidence is unchanged. The additional
cases exercise public reports and read-error propagation rather than private
collector calls. No further test refactoring is needed.

Representation improvement: this analyzer now shares source acquisition, decoding,
parsing and source-warning ownership with existing consumers. Unique, Coherent
and Brief improve; declaration, comparison and lookup rules keep their domain
owner. No runtime speedup or exhaustive equivalence is claimed. The diagrams
show the changed source dependencies and were checked against the imports.

All three changed paths were already tracked; there are no add/ignore/delete
dispositions. No support server was started or push performed. This fifth slice
is ready for human review and remains uncommitted. Primitive-density analysis is
the next compatible source-loop candidate; its file/node ordering and annotation
counts must remain unchanged.


## Sixth slice: primitive density uses shared source collection

Baseline: `3a35977`. Type-discrimination migration was committed first.

Preflight: `analyze_primitive_density` repeats source enumeration, UTF-8 decoding,
AST parsing and the common warning policy. Its direct source-analysis caller is
the frontend's `python.primitive_density` operation. Function/class profiling also
imports annotation measurement helpers from this module; those helpers are outside
the source-loop change and remain untouched. Replace only source collection;
preserve annotation classification, counts and ratios, qualified node names,
source coordinates, file/node ordering and serialization. No new behavior is admitted.

Before production edits, extend the existing count/ratio example across LF/CRLF/CR
and assert coordinates. Characterize injected file order, node order, sorted source
warnings and continuation past decode/syntax failures together; separately protect
missing tracked-file propagation. Keep independent expected counts and ratios.
This is a characterization-backed refactoring, with no strict red TDD claim.

### Before primitive-density migration

```mermaid
flowchart TD
    FRONTEND["python.primitive_density frontend"] --> DENSITY
    DENSITY["Annotation classification, file/node counts and reports"] --> LOCAL
    LOCAL["Local enumeration, decoding, parsing and source warnings"] --> FILES
    EXISTING["Existing shared-source consumers"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

### After primitive-density migration

```mermaid
flowchart TD
    FRONTEND["python.primitive_density frontend"] --> DENSITY
    DENSITY["Annotation classification, file/node counts and reports"] --> SHARED
    EXISTING["Existing shared-source consumers"] --> SHARED
    SHARED["python_sources.py: shared collection"] --> FILES["TrackedFileSource"]
    SHARED --> PS["PythonSource: decoding, parsing and diagnostics"]
```

Diagrams cover source collection; the existing function/class profile dependency
on density's annotation helpers is unchanged and omitted for this focused view.

Focused verification: the count/ratio example first passed all three newline
cases against unchanged production code. The ordering/warning example then passed
individually. After adding the missing-file example, the focused analyzer/frontend
selection passed **7 tests** before and after migration:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider tests/test_python_primitive_density.py tests/test_mcp_frontend.py -k primitive_density
```

Existing count and ratio expectations remain unchanged; coordinate assertions
extend the same independent example. No behavior failure or strict red result is
claimed. Tests use controlled file bytes and ordering from an injected source.
No further test refactoring is warranted; source collection implementation calls
are not asserted. Ruff lint/format and whitespace checks pass on this slice.
The complete prescribed suite is run after this record is finalized and before
staging, using the command below; its final result is included in the commit
review and associated commit message rather than requiring a later record edit.

```sh
UV_CACHE_DIR=/private/tmp/otter-kr-uv-cache UV_NO_SYNC=1 PYTHONDONTWRITEBYTECODE=1 ./full_test
```

Scoped review covers directory validation, injected/default source enumeration,
file and AST node ordering, qualified names and coordinates, primitive/specialized
classification, count/ratio derivation, decode/syntax warnings and warning sorting,
read-error propagation and serialization. The frontend is the source-analysis
caller; function/class profiles still use the unchanged annotation helpers.
`_DensityCollector`, `_annotation_kind`, `_parameter_annotations` and
`_measure_annotations` retain their implementations. No further production change
is warranted in this slice, and no import cycle or new policy flag is introduced.

Representation improvement: primitive density now shares source acquisition,
decoding, parsing and source-warning ownership with existing consumers. Unique,
Coherent and Brief improve while density rules retain their owner. Per-file source
parsing still occurs once; no speedup or exhaustive equivalence is claimed. The
main tradeoff is the dependency on the established source-collection module.

All three changed paths were already tracked; there are no add/ignore/delete
dispositions. No support server was started or push performed. This sixth slice
is prepared for human review without committing it. Repeated-group analysis is
the next compatible source-loop candidate; group membership and output ordering
must stay in that analyzer. Neighborhood/inventory consumers still have distinct
failure or metadata contracts requiring separate treatment.
