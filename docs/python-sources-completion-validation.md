# Complete Python source collection and reassess

Baseline: `9f37f4c`. This completes the recommendation begun in
[the earlier slice record](python-sources-refactoring-validation.md). The remaining
consumer migration is one coherent completion batch, with incremental verification
inside that batch and one complete-state human review before committing.

## Preflight and behavior boundary

One owner is needed for tracked-file enumeration, captured working bytes, UTF-8
decoding, newline handling and AST parsing. The remaining consumers are repeated
groups, duplicate helpers, external field rules, carrier guards, identifier names,
lexical/structural/behavioral neighborhoods, lifecycle, variable occurrences,
review context and inventory. Working snapshots and import-graph file enumeration
and composite representation-inventory file enumeration also use the same acquisition boundary. No analyzer's domain evidence rules are
part of this change, and no new behavior is admitted.

| Consumer contract | Behavior to preserve |
| --- | --- |
| Structured warnings | Existing code/path/message fields and caller ordering |
| Native failures | Original UnicodeError/SyntaxError text, coordinates and scanned-file counts |
| Source excerpts | Universal-newline text used by lifecycle and variable evidence |
| Inventory | Failed-file records, original byte counts, byte-based line counts, syntax details and read errors |
| Review context | Skip failed name sources while retaining dependency warning behavior |
| Path filters | Filter before reading; guards may read symlinks, strict profile/snapshot targets reject them |
| Snapshot identity | Original bytes/digest and existing regular-file admission/error translation |

The existing focused baseline passed 125 tests. Before production edits, 26 new
cross-consumer cases passed against the incumbent, covering the contracts above.
A temporary finite probe captured 36 complete incumbent reports from 12 consumers
across LF/CRLF/CR with valid code, malformed code, invalid UTF-8 and null bytes.
This is characterization-backed refactoring; no strict red TDD cycle is claimed.

## Design before

Arrows mean imports/uses, not execution order. Diagram nodes group responsibilities;
they do not all represent classes.

```mermaid
flowchart TD
    COMMON["Previously migrated analyzers"] --> COLLECT["Shared tree/function collection"]
    COLLECT --> SOURCE["PythonSource: bytes, identity, warning-based parse"]
    REMAIN["Remaining analyzers"] --> LOCAL["Local file enumeration, reading, decoding and AST parsing"]
    LOCAL --> ADAPT["Local diagnostics, excerpts and inventory records"]
    COLLECT --> FILES["TrackedFileSource / GitCliFileSource"]
    LOCAL --> FILES
    SNAP["Working snapshots"] --> READ["Local byte reading and admission checks"]
```

## Design after

```mermaid
flowchart TD
    ENUM["tracked_python_files: provider order"] --> FILES["TrackedFileSource / GitCliFileSource"]
    COMMON["Structured-warning analyzers"] --> COLLECT["Shared tree/function collection"]
    COLLECT --> ENUM
    COLLECT --> SOURCE["PythonSource: capture, identity, decoding, parsing and common warning format"]
    SPECIAL["Native-failure, excerpt and inventory consumers"] --> ENUM
    SPECIAL --> SOURCE
    SOURCE --> PARSED["ParsedPythonSource: captured source + normalized text + AST"]
    SOURCE --> ERRORS["Native UnicodeError / SyntaxError"]
    SPECIAL --> ADAPT["Existing report adapters, filtering and domain rules"]
    ADAPT --> PARSED
    ADAPT --> ERRORS
    SNAP["Working snapshots: existing strict admission"] --> SOURCE
```

`PythonSource.read` owns working-file acquisition. `PythonSource.parsed` produces
one successful parsed value retaining captured bytes, normalized text and AST;
it raises native parse/decode errors so existing adapters can keep their contracts.
`PythonSource.parse(warnings)` remains the structured-warning adapter, using one
common warning formatter. No callback configuration, error-policy flags, cache or
universal report schema is introduced. Parsed values add a small object allocation
and a dependency on an explicit shared representation.

## Verification, scoped review and reassessment

The 26 cross-consumer characterization cases pass against both the incumbent
and the shared implementation. Together with existing tests, the main focused
selection passes **151 tests**. An additional **9 graph/composite-inventory tests**
pass before and after routing the final inventory enumeration call through the
shared helper. Existing tests and expected results remain unchanged.

All **36 complete reports** in the finite comparison probe match the incumbent,
including native/structured failures, null-byte diagnostics, inventory metadata,
multiline source excerpts and review context. This supports the change on that
corpus; it is not exhaustive proof. The retained behavioral tests cover the
important policy distinctions without asserting private helper calls. No further
test refactoring is warranted in this batch.

A source-wide audit finds one `ast.parse` call and one working-file `read_bytes`
call, both in `python_source.py`, plus one tracked-file enumeration call in
`python_sources.py`. JSON reading in `provider_contract.py` and Git patch/output
decoding are unrelated to Python source collection and remain separate. Compared
with `9f37f4c`, direct AST parsing call sites fall **13 to 1** and calls to the
tracked-file provider fall **16 to 1** across the same source-module set. These
are syntax-site counts, not parse-per-request or timing measurements.

Scoped review covers every migrated caller and its neighboring report adapters:
file ordering, counts, warning ordering, native errors, byte metadata, source
excerpts, pre-read filtering, strict snapshot/profile admission, committed bytes,
identity digests, graph nodes and composite inventory selection. Domain collectors
and metric helpers keep their implementations. No further production change is
warranted to finish this recommendation.

The final complete prescribed verification runs after this record is finalized,
so its result can be included in the commit review without changing the tested
workspace afterward:

```sh
UV_CACHE_DIR=/private/tmp/otter-kr-uv-cache UV_NO_SYNC=1 PYTHONDONTWRITEBYTECODE=1 ./full_test
```

### Reassessment

Recommendation 1 is implemented across all source consumers. Decoding, universal
newline normalization, native AST parsing and common warning formatting have one
owner; source enumeration and tree/function collection have an explicit shared
home. Source failures and report shapes retain their existing domain boundaries.
The remaining per-consumer loops select evidence or adapt a public report contract;
they no longer independently implement source decoding/parsing. No universal
runner or additional source abstraction is justified by this review.

The improvement favors Unique and Coherent through single ownership, Developed
through parsed source retaining its text/AST/bytes relationship, and Brief through
removing local preprocessing. The tradeoffs are a shared dependency and a small
parsed-value allocation. Passing tests supports Working; neither fewer source
sites nor the extra type proves faster execution or easier future work.

The other original recommendations are separate from source collection and still
have evidence in the current code:

| Candidate | Current evidence | Smallest next investigation |
| --- | --- | --- |
| Operation catalog | `server.py` separately declares `OPERATION_REGISTRY` and `_TYPED_TOOL_DESCRIPTORS` alongside wrappers | Gather dispatch and descriptive metadata without losing explicit typed signatures |
| Structural neighborhood | One function still owns imports, co-occurrence, adjacency and shared-scope passes | Separate the evidence rules while retaining their weights/order |
| Carrier predicate | Extraction still returns a five-element tuple forwarded into normalization/grouping | Introduce the already-evidenced predicate value |
| Batch test mapping | Variable clusters and external rules still call `find_tests_for_symbol` in loops despite the batch API | Reuse existing `find_tests_for_symbols` and preserve result order |

This is a targeted reassessment of those candidates, not a fresh exhaustive
repository review. The operation catalog is the next recommendation to consider;
no work on the other recommendations is mixed into this completion batch.

### Commit boundary

All 17 modified production modules belong to this source-collection completion.
The two untracked paths are explicitly classified **add**:
`tests/test_remaining_python_sources.py` and this report. There are no ignore or
delete decisions, no test expectation rewrites, and no support server was started.
The complete green state will be staged for review; commit and push are not
performed without the user's instructions. The before/after Mermaid blocks were
checked against imports and responsibilities; no graphical renderer was run.
