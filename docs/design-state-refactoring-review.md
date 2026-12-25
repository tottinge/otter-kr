# Design-state evidence: cumulative refactoring review

Baseline: `d152577` in otter-kr. Scope: the snapshot and comparison feature series,
its source/profile/Git collaborators, transport, and tests. This is a review of the
resulting design across those owners, including code outside the latest diff.
It does not claim a whole-repository review or a design-quality score.

## Evidence and constraints

The bounded `git.review_packet.files` query covered `python_design_snapshot.py`,
`python_snapshot_comparison.py`, `python_function_profile.py`, `python_source.py`,
`git_files.py`, and `server.py`, from Unix time `1767225600`, with limit 20.
The packet reported HEAD; the inspected baseline was `d152577`. Its overall history
and dependency summary were truncated. Direct source and caller inspection filled
those specific gaps; no inference depends on a complete history or import graph.

The baseline suite passed 526 tests. The external tool schemas, query echoes,
error codes and validation order, source provenance, single versus batch error
boundaries, request ordering, one commit resolution per batch, and one capture/parse
per selected file are compatibility constraints. Target code is never executed.
These refactoring steps characterize and preserve behavior; they are not feature
admissions and do not claim a new-behavior red test.

## Findings and target design

### [P3] Give requested snapshot state one owner

- **Location:** baseline `server.py:1168–1221` and
  `python_design_snapshot.py:75–157`; comparison revision validation at
  `python_snapshot_comparison.py:159`.
- **Virtues under pressure:** Unique, Developed, Easy, Coherent, and Simple.
- **Observation:** both transport handlers validate revisions and select a
  source-specific analyzer. Four entry points express the cross-product of
  source state and capture cardinality. Comparison also validates revision text.
- **Inference:** adding or changing a source policy requires coordinating the
  transport and capture implementations; revision validity can diverge.
- **Action:** a `SnapshotState` value object owns revision validity and a factory
  binds the existing callable capture Strategy. Both cardinalities use
  that binding. Transport expresses the requested operation without choosing
  a source-specific analyzer; comparison reuses revision validity.
- **Why necessary:** remove distributed source-selection and validity rules while
  retaining the existing source readers and their distinct error/provenance rules.

A larger Strategy hierarchy would add forwarding without replacing another live
variation: callbacks already provide the required reader interface. Keeping the
callbacks under one state owner introduces one type, replaces four entry points
with two operations, and removes both transport selection branches. This improves
ownership and coordination; it is not a claim that adding a type alone is simpler.

**Run 1 implemented:** shared state ownership and reader binding. Characterization
covers successful, missing-definition, parse-failure, unavailable-source, and
validation-order behavior for both single and batch tools. Their shared test
transport setup is factored; assertions remain at the evidence boundary.

### [P3] Isolate shared function identity and selection from their consumers

- **Location:** baseline `python_function_profile.py:34`,
  `python_design_snapshot.py:27`, and `python_snapshot_comparison.py:10–22`.
- **Virtues under pressure:** Coherent, Developed, and Easy.
- **Observation:** exact function identity lives in the profile analyzer; bounded
  selection lives in the capture implementation. The offline report adapter
  imports both implementation modules to reuse those rules.
- **Inference:** these shared concepts have broader ownership than their current
  module boundaries communicate, coupling offline validation to analysis/capture.
- **Action:** give function identity and selection a pure shared home, migrate
  internal imports, and preserve existing import compatibility where appropriate.
- **Why necessary:** changes to selectors should have one clear owner without
  requiring consumers to depend on the mechanisms that profile or capture them.

This is a candidate for the next verified run. Relocation alone will not establish
an improvement: review whether grouping and serialization also belong to that
owner before adding forwarding methods or duplicating schema rules.

### [P3] Keep supplied-report unit tests independent of source capture

- **Location:** baseline `tests/test_snapshot_comparison.py:116–136` and its
  parameterized report-validation cases.
- **Virtues under pressure:** Simple, Easy, and Coherent in the verification design.
- **Observation:** the fixture initializes a Git repository, commits source, and
  invokes MCP for each report-validation case, although those cases compare only
  supplied observations. Separate end-to-end tests already exercise real captures.
- **Inference:** unrelated capture infrastructure adds cost and potential failure
  modes to deterministic validation tests.
- **Action:** use fresh deterministic supplied-report fixtures for pure comparison
  cases; retain real single/multiple-target capture-to-comparison transport tests.
- **Why necessary:** keep fast feedback at the domain boundary and distinguish
  comparison failures from capture/transport failures without shared mutable fixtures.

This remains a later run. Preserve independently specified expected counts and
input immutability checks; do not calculate expected values using production code.

## Refactoring checkpoints

Keep each run green and review its resulting representation against the prior
state. Preserve the single/multiple-target collection contract in comparison;
retain the explicit limitations on partial evidence, inferred identities, totals,
and design judgments. Obtain human review at each commit checkpoint and reassess
the next run rather than accumulating unrelated cleanup.
