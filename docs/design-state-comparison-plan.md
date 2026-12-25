# Progressive admission plan: design-state evidence

Status: Slices 0–2 are implemented through the typed `python_design_snapshot` entry point.
Slice 3 adds `python_design_snapshots` for explicit working-tree batches; Slice 4 admits the same
scope at one resolved commit. Comparison Slice 0 establishes the captured-report entry point;
Comparison Slice 1 admits complete matching single-target batch reports, and Comparison Slice 2
extends admission to complete matching scopes of 1–16 targets. Existing profile and review-packet
contracts and the compatibility router's operation set are unchanged.

## Target and responsibility

Help a consumer compare the system's internal design before and after a change and at each
intermediate step. The consumer evaluates the incumbent and alternatives across the Eight Code
Virtues, chooses the more virtuous target, and reaches it through small, working, tested steps.
The cumulative diff may be large. otter-kr supplies deterministic observations and provenance;
it does not choose patterns, assign virtue scores, execute target code, or certify tests as green.

The immediate capability is reproducible, explicitly bounded source snapshots using the existing
function-profile measurements. Historical review packets currently omit Python source evidence
for an explicit revision; that existing packet boundary is unchanged. Historical function snapshots
are supplied by the separate typed snapshot entry point.

## Admission boundary

- **Admits:** one source-state and target shape at a time, beginning with a tracked current-tree
  Python function identified by relative path and qualified name.
- **Default reject:** the existing version-1 rejection envelope with `error.code = not_implemented`
  for valid but non-admitted source cases and `invalid_query` for malformed selector values.
  Source availability checks belong to the later source admissions.
- **End-to-end path:** typed MCP entry -> validated source/target selector -> bounded source read
  -> existing profile observations -> source-identified result or structured rejection.
- **Compatibility:** the additive typed-only `python_design_snapshot` entry point preserves
  existing profile, review-packet, and compatibility-router contracts. It takes `repository_root`,
  `path`, `qualified_name`, and optional `revision`; the live MCP schema is authoritative.

## Slice 0 — Start closed (completed; working-tree case admitted by Slice 1)

- **Admits:** nothing useful through the new snapshot entry point.
- **Behavior:** a well-formed snapshot request receives the stable unsupported response;
  malformed requests receive the established validation response.
- **Someone invokes:** a client calls the new typed entry point with a valid repository and
  an exact function selector, then tries a non-admitted source selector.
- **Observable result:** structured reasons that distinguish invalid and unsupported requests.
- **Independent demonstration:** MCP contract checks exercise both requests end to end.
- **User/stakeholder value:** consumers can integrate with a bounded, explicit rejection path
  without mistaking absent evidence for a successful empty snapshot.
- **Acceptance checks:** no source import or execution, no repository edits, no silent widening;
  existing tools remain green; typed discovery and compatibility behavior are explicit.
- **Still rejected:** every useful source-state snapshot and automatic design judgments.

## Slice 1 — One exact function in the tracked working tree (implemented)

- **Admits:** one exact existing function in one tracked current-tree Python file.
- **Behavior:** return its profile, relative source coordinates, content identity, measurement
  contract version, requested scope, and coverage/diagnostics. Identify actual analyzed bytes;
  a commit SHA alone cannot identify edited working-tree content.
- **Someone invokes:** a client snapshots a named function, makes a local branch change, and
  snapshots that same target again.
- **Observable result:** two distinguishable source states with comparable observations and
  explicit measurement failures. The client can retain both reports without server-side sessions.
- **Independent demonstration:** a disposable tracked fixture returns stable evidence for unchanged
  bytes and changed identity/counts after an edit, without creating a commit.
- **User/stakeholder value:** a reviewer can inspect a local step against its baseline instead
  of inferring design quality from the patch size.
- **Acceptance checks:** meaningful red-green tests protect source identity and existing profile
  semantics; missing or ambiguous targets and parse/measurement diagnostics remain explicit;
  unsupported measures never become zero; focused and complete fast suites stay green.
- **Result contract:** `source` identifies captured file bytes with a content SHA-256 and byte
  count; `measurement_contract_version` is `1`; `profile` preserves existing function-profile
  observations and diagnostics. Untracked source returns `untracked_source`; missing, unreadable,
  or symlinked tracked source returns `source_unavailable`. Only captured bytes are parsed.
- **Still rejected:** historical source states, multi-target requests, untracked targets,
  automatic target discovery, whole-system totals, semantic identity, and design verdicts.

## Slice 2 — The same target at one immutable revision (implemented)

- **Admits:** an exact function selector at one Git commit, resolved to immutable source identity.
- **Behavior:** read the selected committed source without checkout or target execution, using
  the same measurement contract as Slice 1. Missing/deleted targets remain explicit observations.
- **Someone invokes:** a client snapshots one function at a baseline commit and in the working tree.
- **Observable result:** source-identified evidence from both states, with limits kept visible.
- **Independent demonstration:** a fixture has committed baseline bytes and modified working-tree
  bytes; the results differ appropriately and the repository remains unchanged by the queries.
- **User/stakeholder value:** a baseline survives later edits without a second live checkout.
- **Acceptance checks:** invalid revisions, missing source, unsupported syntax, and unchanged
  revisions are tested; query results never mix current-tree and historical bytes.
- **Result contract:** `source.kind` is `commit`; `commit_sha` is the resolved immutable commit
  and `blob_oid` identifies the selected regular blob. Both source cases use measurement contract
  version `1`. `invalid_revision` distinguishes a failed commit resolution; `source_unavailable`
  preserves the resolved commit and path in `error.source` when the requested file is unavailable.
- **Still rejected:** batches, inferred rename/move identity, automatic scope expansion,
  cross-function aggregation, semantic equivalence, and quality scores.

## Slice 3 — An explicit working-tree scope (implemented)

- **Admits:** 1–16 distinct exact function targets in the working tree, through the typed
  `python_design_snapshots` entry point. The selectors are relative Python paths and qualified names.
- **Behavior:** retain one ordered result or rejection per requested target, including missing,
  ambiguous, or unparseable definitions. Capture and parse each selected file once.
- **Someone invokes:** a client lists an affected owner, sibling, and caller in one batch request.
- **Observable result:** the echoed scope, per-target source identities and profiles or errors,
  and requested/captured/profiled target counts. No unsuccessful target silently disappears.
- **Independent demonstration:** an interleaved selection spans two files and an unavailable target;
  all rows retain request order. If a file changes after capture, its sibling profiles still use
  the same captured bytes. Unselected source is not parsed.
- **User/stakeholder value:** reviewers can consider affected code outside the diff with a bounded,
  explicit evidence request rather than repeatedly inspecting isolated changed functions.
- **Acceptance checks:** admitted bounds and duplicate rejection, mixed and all-failed coverage,
  one capture/parse per file, explicit parse diagnostics, typed discovery, and unchanged single-target
  behavior pass focused and full-suite checks. Cross-file capture makes no atomic-state claim.
- **Still rejected at this slice:** historical batches (admitted by Slice 4), automatic scope
  discovery, design comparisons, inferred rename identity, aggregate complexity, and quality scores.

## Slice 4 — The same explicit scope at one commit (implemented)

- **Admits:** the existing 1–16 distinct target batch with optional non-empty `revision`.
- **Behavior:** resolve one immutable commit for the entire request, then capture and parse each
  selected regular blob once. Preserve every target's position, source identity or error, and coverage.
- **Someone invokes:** a client requests the affected owner/caller scope at a baseline revision,
  then requests that same scope in the working tree after a verified change.
- **Observable result:** historical rows share the resolved commit and the same measurement contract
  as current rows. Missing file errors retain the commit; a failed resolution rejects the request.
- **Independent demonstration:** move the requested branch immediately after resolution. Both
  selected files still come from the original commit, with one resolution for the batch.
- **User/stakeholder value:** consumers can compare an explicit design scope against a reproducible
  baseline without another checkout or repeated revision resolution.
- **Acceptance checks:** branch movement, edited/deleted current source, all-unavailable scope,
  per-file capture/parsing, request order, invalid/empty revisions, and unchanged prior admissions
  pass focused and full-suite verification. No target code is executed or repository state edited.
- **Still rejected:** automatic scope discovery, stored-report comparison, inferred semantic or
  rename identity, aggregate complexity, and quality scores.

## Comparison admission boundary

- **Admits:** captured-report pairs one shape or measurement field set at a time; the first
  complete bounded scope shape is admitted through Comparison Slices 1–2.
- **Default reject:** a version-1 rejection with `not_implemented`, distinct from a comparison
  result or a no-change verdict. Missing or incorrectly typed arguments follow MCP schema validation.
- **End-to-end path:** typed `python_compare_design_snapshots(before, after)` -> object input schema
  -> typed report validation -> explicit rejection or provenance-preserving structural comparison.
- **Responsibility:** compare supplied observations without reopening repositories, executing
  target code, certifying authenticity, assigning virtue scores, or choosing a design.

## Comparison Slice 0 — Start closed (completed; first case admitted by Slice 1)

- **Admits:** no useful comparison case. Both arguments are required report objects.
- **Behavior:** all object-pair requests return `not_implemented`; no deltas or no-change claims
  are emitted. Rejections use an empty `query` to avoid copying both report payloads.
- **Someone invokes:** a consumer captures a before/after batch report pair and passes both
  envelopes to the new typed entry point.
- **Observable result:** a stable rejection that cannot be mistaken for an empty comparison.
- **Independent demonstration:** actual captures have changed source identities; comparison still
  rejects explicitly. Discovery exposes only `before` and `after`, with read-only annotations.
- **User/stakeholder value:** clients can integrate with a clear comparison contract while useful
  cases remain closed, without treating missing implementation as evidence of unchanged design.
- **Acceptance checks:** end-to-end captured-report invocation, required object schema, explicit
  rejection, no repository research, no copied report payload, and existing capabilities remain green.
- **Still rejected:** every actual comparison, incompatible or malformed report contents, partial
  evidence, automatic scope discovery, inferred identity, aggregate complexity, and quality scores.

## Comparison Slice 1 — One complete matching target (completed; widened by Slice 2)

- **Admits:** version-1 `python.design_snapshots` reports with exactly one target each, complete
  coverage, a found function, no profile warnings, and all three structural counts. Query roots
  must equal captured absolute roots; scope and supported measurement contract `1` must match.
  Source kinds may be working-tree or committed, in either direction. Target renames are not inferred.
- **Someone invokes:** a reviewer captures one target at a baseline commit and again after a
  verified step, then supplies both reports without a repository request.
- **Observable result:** matching scope, per-side source identity/function location/counts,
  and signed `after - before` deltas for operands, operations, and paths. No totals or quality verdict.
- **User/stakeholder value:** reviewers can inspect changes in captured observations while still
  assessing the resulting system design across all virtues and affected callers.
- **Guardrails:** malformed, incomplete, and multi-target reports return `not_implemented`;
  supported shapes with incompatible scope/contracts reject explicitly. Conflicting observations
  for identical content identities return `inconsistent_evidence`. Reports are supplied observations,
  not authenticated captures. No repository IO, target execution, or input mutation occurs.
- **Acceptance checks:** actual committed/working-tree capture comparison, positive and negative
  deltas, unchanged evidence with real zero counts, offline operation, explicit missing/diagnostic
  and malformed evidence rejection, incompatible scopes/contracts, conflicting same-content evidence,
  transport rejection envelopes, and unchanged existing capabilities.
- **Still unadmitted:** partial/multiple-target reports, root aliases differing from captured roots,
  inferred rename identity, aggregation, design preference, and virtue scoring.

## Comparison Slice 2 — A complete matching target set (implemented)

- **Admits:** matching sets of 1–16 distinct exact targets, retaining Slice 1's requirements for
  complete coverage, supported measurements, matching repository identity, and query/source roots.
  Each report's rows must match its own request order. The two requests may order targets differently.
- **Someone invokes:** a reviewer captures an affected scope at a baseline commit and again after
  a verified step, then compares the supplied reports offline.
- **Observable result:** one comparison row per target in baseline request order. Identity uses
  both path and qualified name, so equal names in different files remain distinct. Each row keeps
  provenance, locations, counts, and signed deltas; no cross-function totals or design verdict.
- **User/stakeholder value:** consumers can examine related functions across the affected scope
  after each step, including unchanged observations, without matching rows by array position.
- **Guardrails:** no missing or duplicate rows, invented zero counts, or partial results. Coverage
  must equal the full requested scope; functions in one file must share one capture identity, and
  historical scope must come from one commit. Incomplete/malformed scopes return `not_implemented`;
  supported reports with different target sets return `incompatible_scope`.
- **Acceptance checks:** actual captures across multiple files with reordered requests, mixed
  positive/negative/zero deltas, full source provenance, distinct same-name functions, empty/16/17
  target boundaries, duplicate/missing/reordered rows, inconsistent coverage/source/commit identity,
  subset/superset mismatches, offline operation, and whole-result rejection for one unusable target.
- **Still unadmitted:** partial evidence, inferred target renames, differing query/source roots,
  whole-system aggregation, preference judgments, and virtue scores.

## Later candidates — select after the early demonstrations

- Widen comparison shapes only after the first demonstration. Preserve individual measures and
  coverage; do not sum per-function distinct operands or structural paths and call the result
  whole-system complexity. Define any aggregation separately.
- Let consumers repeat a bounded comparison at each implementation step and against the original
  baseline. A static test mapping is not a test-run result; any supplied execution evidence needs
  separate provenance and must not imply that otter-kr executed the target.

Reassess value, uncertainty, and delivery constraints after each slice. Do not implement these
later candidates merely because they are listed here.

## Consumer validation

Use otter-skills' behavioral evaluations to determine whether the supplied evidence improves
agent decisions. Exercise a tiny green patch that adds divergent algorithms, a more virtuous
pattern-based design reached through small tested steps, an extraction that merely relocates
complexity, and an unnecessary pattern that worsens the design. Include affected existing code
and callers. These evaluations belong to the consumer; otter-kr tests protect the correctness,
coverage, provenance, determinism, and boundedness of the evidence those evaluations consume.


The [four-case consumer pilot](consumer-design-review-pilot.md) records an initial
in-session application of this procedure, including real Command/extraction controls,
synthetic divergent-patch and unnecessary-pattern cases, and explicit coverage limits.
It does not complete independent reviewer or provider-effect validation; those remain
open consumer work rather than a reason to widen the evidence API automatically.
