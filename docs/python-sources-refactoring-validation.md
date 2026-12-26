# Extract shared Python source collection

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

## Remaining scope

Neighborhood and test analyzers still have their own source loops and diagnostic
contracts. Migrating them individually is follow-up work. This slice establishes
a shared owner without choosing a universal error policy or changing those outputs.

The new production module and this report are intended additions. No commit or
push is part of this change. No support server is started for this slice.
