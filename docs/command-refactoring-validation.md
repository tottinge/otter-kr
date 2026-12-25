# Command refactoring validation

## Validation verdict

**Accepted by the user for commit and push.** The stronger validation supports
the Command direction across the affected design overall. The user accepted the
documented malformed-input exception-message difference; strict response
equivalence is not claimed. This is a qualified design assessment, not a blanket claim that all
virtues improve. The saved baseline remains the comparison and rollback reference.

## Experiment boundary

Baseline: `6b6adfcd4d81256a098fefb15d5cadaa53b682ca` in otter-kr. The baseline
was clean and committed before this session. The candidate is one uncommitted
experiment on `refactor/command-validation`; main remains at the baseline.
This record supports human review of recommendation #1, the Command refactoring.
It does not implement the other four recommendations or certify every consumer
validation scenario.

## Intended representation change

The clients are operation specifications and typed tool handlers. They already
know the analyzer's arguments and repository requirements. `RepositoryCommand`
binds those distinctions, and `_run_operation` invokes `execute()` once instead
of recovering a calling convention from query fields. Repository resolution stays
lazy so admission precedes discovery and execution. Explicit failure strategies
preserve the former reject-versus-propagate policy for unclassified `ValueError`;
known query, repository, and access exceptions retain their prior classification.

The snapshot boundary remains the single owner of its validated-Git requirement.
The first pass duplicated it across two typed handlers; scoped review corrected
that before retaining the candidate. The registry no longer needs partial/lambda
adapters around analyzers to accommodate the runner's calling conventions.

The external tool schemas, annotations, report envelopes, query echoes, bound
validation, capture ordering, unavailable-source behavior, and error distinctions
are compatibility constraints. No target source is executed during measurement.
This is characterization-backed refactoring; no new-behavior red test is claimed.

## Responsibility-by-responsibility replacement accounting

This reevaluation applies otter-skills `79ebc1a` to the same baseline and
unchanged Command candidate. The earlier review charged added syntax without
adequately accounting for the incumbent mechanisms it replaced. That comparison
was incomplete. The following map precedes the revised design judgment.

| Responsibility | Incumbent mechanism | Candidate replacement and remaining cost |
| --- | --- | --- |
| Bind analyzer arguments | Optional `term`/`query_object`/bounds protocol; five partial construction sites; two lambda adapters; four runner invocation alternatives | Producers bind actual arguments through `prepare`; one common partial facility and `_invoke`; one `execute` contract. Adds carrier allocation and binding/execute indirection. |
| Resolve repository context | Forward root and `requires_git_repository`; interpret flag in runner | Bind root and resolver, execute lazily. Repository construction remains; default Path resolver adds a generic call. Snapshot boundary keeps ownership of its Git requirement. |
| Choose generic ValueError policy | Forward boolean and branch in runner | Carry named reject/propagate policy. Adds two policy functions and a policy call; known-error classification remains at the envelope boundary. |
| Admit requests and echo metadata | Admission in specs/helpers; optional query fields also determine invocation shape | Retain admission and reporting owners; bind execution arguments independently. Some extra field reads express those distinct mappings. Metadata dictionaries remain. |
| Forward invocations across boundaries | Root/analyzer/flags/query object plus partial/lambda conventions in helper signatures | Carry one prepared invocation, with reporting metadata separate. Eighteen preparation sites replace existing invocation paths and information flow. |

This is consolidation rather than a wrapper around the old protocol: the runner's
invocation interpreter is removed. Five scattered partial construction sites become
one common binding facility; two lambda adapters disappear. Twelve domain-specific
lambda sites elsewhere remain. Admission flags and reporting dictionaries are not
all eliminated, nor should independent reporting/execution mappings be conflated.

The net **+14 call sites** reconcile as 18 preparation sites plus six other added
calls, less ten removed calls: removed calls include three of four direct
`analyzer` alternatives, two `self.analyzer` adapter calls, four of five partial
sites, and direct `GitRepository` construction. The exact callee-by-callee attribution is in
the machine-readable record; the reconciled inventory below is authoritative.

The net **+34 attribute sites** comprise 18 `.prepare` references, 11 net additional
request/query field reads, and five Command member accesses; other specification
field/policy changes net to zero. Incumbent information also arrived through local
parameters and forwarding, so attribute growth alone does not measure new work.
These counts charge actual syntax and expose new indirection; they do not establish
14 new operations of the domain or 34 new responsibilities.

## Evidence procedure

The initial bounded review packet covered server, registry, and their dispatch
and registry tests, since Unix time `1767225600`, limit 20. History and dependency
summaries were truncated; cited source, existing caller evidence, and contract
checks supplied the concrete review boundary.

Using an in-process MCP client, capture the same named scope at the baseline
revision and in the candidate working tree. Submit both unaltered reports to
`python_compare_design_snapshots`. Preserve a full-scope rejection when measurements
are unavailable. Select targets with all three counts on both sides, recapture
that explicit subset through the tool on each side, and compare those reports.
Do not edit failed reports into apparently complete evidence or default diagnostics
to zero. Record introduced code separately and read the changed callers.

The [machine-readable record](evidence/command-refactoring-validation.json) retains
source identities, scope selectors, full rejections, successful comparisons, and
unavailable measures. Raw capture payloads and session scripts are retained locally
under `/private/tmp/otter-kr-command-validation-6b6adfc/`.

## Structural observations

There are 16 named core targets and 8 named typed/compatibility callers, captured
in separate bounded requests. Twenty targets have complete before/after comparisons:
13 core targets and 7 callers. These are coverage facts, not a design score.

| Target | Operands before → after | Operations before → after | Paths before → after |
| --- | --- | --- | --- |
| `_run_operation` | 43 → 38 | 32 → 22 | 11 → 6 |
| `_run_bounded` | 11 → 10 | 4 → 5 | 2 → 2 |
| `_run_snapshot` | 15 → 16 | 8 → 10 | 2 → 2 |
| `CompactDuplicateOperationSpec.execute` | 12 → 13 | 14 → 16 | 2 → 2 |
| `BoundedTermOperationSpec.execute` | 14 → 14 | 19 → 20 | 2 → 2 |
| `BoundedOperationSpec.execute` | 9 → 10 | 7 → 11 | 1 → 1 |
| `BoundedPathOperationSpec.execute` | 22 → 22 | 29 → 30 | 2 → 2 |
| `BoundedPairOperationSpec.execute` | 22 → 22 | 28 → 31 | 2 → 2 |
| `LineOriginsOperationSpec.execute` | 18 → 19 | 21 → 23 | 2 → 2 |
| `VariableClusterOperationSpec.execute` | 13 → 13 | 26 → 26 | 4 → 4 |
| `VariableClusterOperationSpec._execute_occurrence` | 15 → 16 | 16 → 19 | 2 → 2 |
| `VariableClusterOperationSpec._execute_cluster` | 20 → 20 | 22 → 25 | 2 → 2 |
| `LifecycleOperationSpec.execute` | 22 → 22 | 35 → 39 | 3 → 3 |
| `create_server.research` | 37 → 37 | 8 → 8 | 1 → 1 |
| `create_server.research.run` | 7 → 6 | 4 → 3 | 1 → 1 |
| `create_server.python_design_snapshot` | 28 → 28 | 22 → 22 | 4 → 4 |
| `create_server.python_design_snapshots` | 29 → 29 | 24 → 24 | 4 → 4 |
| `create_server.python_function_profile` | 21 → 22 | 14 → 16 | 2 → 2 |
| `create_server.python_function_profiles` | 15 → 16 | 10 → 12 | 1 → 1 |
| `create_server.python_class_profile` | 23 → 24 | 15 → 17 | 2 → 2 |

`_run_operation` falls from 11 structural paths to 6, but several callers gain
operations for explicit binding. Its local improvement is not evidence that the
whole affected design has fewer operators or operands. No per-function totals are
presented as whole-system complexity.

The new Command owner has five measured functions. `prepare` and `_invoke` have
unavailable operation counts because positional unpacking (`Starred`) is outside
the current measurement admission. Their available operand/path observations and
all other introduced-owner profiles are included in the record; introduced code
is not treated as absent or assigned a zero baseline.

Four existing targets lack complete comparisons: `OperationSpec.execute` acquires
an operation diagnostic for positional unpacking; `ReviewPacketFilesOperationSpec.execute`
has baseline lambda/f-string diagnostics; `CarrierGuardsOperationSpec.execute`
has baseline lambda diagnostics; and the typed structural-complexity tool has a
pre-existing f-string operation diagnostic. Full reports reject explicitly. A
smaller supported scope succeeds, but does not substitute for reading the excluded
functions or the introduced owner.

## Behavioral verification and review

The baseline suite passed 538 tests. Characterization added checks for explicit
argument binding versus echoed metadata, empty terms, failure-policy behavior,
known query errors taking precedence over generic policy, lazy discovery after
admission, and report serialization. Existing registry tests now execute prepared
Commands rather than asserting the old argument-forwarding protocol. Expected
analyzer inputs, policy effects, and public results remain independent assertions.

All 49 public tool input schemas and annotations match the baseline exactly.
The candidate passes 546 tests with
`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider`.
Ruff lint/format, whitespace, evidence consistency, and relative link checks pass;
repeat the complete check after staging adds the new module to Git's tracked-file
view before presenting the final snapshot.
Tests use disposable repositories and in-process clients. This session starts no
stdio support server and does not terminate pre-existing connected servers.

## Direct behavioral comparison

The baseline package was extracted from the committed source into a temporary
location; candidate and control packages ran in separate processes with the same
dependencies and hash seed. All used the same disposable repository: three fixed
Git revisions and three tracked Python files. Neither version wrote to that fixture
during tool invocation. Probe results were compared as JSON, not against newly
rewritten expectations.

There are **345 identical-input cases** covering all 49 tools, compatibility-router
operations, missing repositories, missing required arguments, missing/invalid bounds,
missing terms, and variable-cluster/lifecycle alternatives. **344 results match
exactly. All 291 structured responses match exactly.** All 54 exception categories
match; one exception message differs. All nominal-request cases match, including
83 successful responses. This is finite fixture evidence, not exhaustive proof.

The exception is `research` → `git.review_packet.files` with both time and limit
omitted. Both versions have an inherited admission defect and return `ToolError`.
The baseline reports missing keyword-only arguments in its lambda adapter; the
candidate reaches the analyzer and reports a `NoneType` comparison error. Changing
the execution boundary exposed a different failure cause. This must not be silently
counted as exact equivalence, even though the request is malformed and neither
version provides the intended structured rejection.

An additional **28 differential probes match exactly**, covering resolver versus
analyzer failures, both ValueError policies, known query and repository errors,
access failures, runtime failures, exception identity, and effect order. Candidate
Command construction performs no repository resolution before execution.

The detailed study, mismatch, scope census, and exercise recipes are included in
the machine-readable record. Complete raw case results and worker scripts remain
under the local session-artifact directory identified above.

## Whole-scope census and extraction control

To include syntax that the current operation counter rejects, an independent AST
inventory traversed all three affected production modules in full, including nested
functions, declarations, and the introduced module once. These are exact syntax-site
counts, not distinct semantic operands, execution-path counts, the version-1
measurement contract, or a complexity score.

| Syntax site | Baseline | Command candidate | Change |
| --- | ---: | ---: | ---: |
| If statements | 49 | 44 | -5 |
| Conditional expressions | 7 | 7 | 0 |
| Boolean operator sites | 33 | 32 | -1 |
| Comparison operator sites | 63 | 59 | -4 |
| Call sites | 525 | 539 | +14 |
| Attribute sites | 320 | 354 | +34 |
| Name-reference sites | 1974 | 2036 | +62 |
| Lambda expressions | 14 | 12 | -2 |
| Function definitions | 90 | 95 | +5 |
| Class definitions | 23 | 24 | +1 |

A negative control extracted the legacy invocation selection into a helper without
changing its decisions. All 345 public-response probes match the baseline exactly.
The control reduces `_run_operation` from 11 structural paths to 7, but leaves all
49 module-wide if statements and adds a call site. The new helper has its own five
structural paths; those per-function paths are not summed into a whole-system total.

The Command candidate instead removes five if statements from the affected modules
as a whole. Its branch reduction is therefore not merely an extraction. The extra
call, attribute, and name-reference sites mix explicit expression of existing work
with new construction and indirection. The replacement map accounts for both; neither
the runner's 11-to-6 change nor the syntax increases alone settle overall simplicity.

## Controlled changeability exercise

A held-out analyzer uses keyword-only `start_time` and `count`, while the public
query must continue to echo `since_unix_time` and `limit`. Both versions produce
identical data and query envelopes without changes to their shared runner. The
baseline needs an operation-specific signature adapter; the candidate binds those
keyword arguments through its existing Command preparation facility.

This demonstrates a modest local maintenance benefit and explicit separation of
execution arguments from reported metadata. It does not show that the incumbent
cannot support the change, prove general productivity gains, or establish that
Command is always the right pattern. The two actual recipes and outputs are saved
in the study record.

## Assessment across the Eight Code Virtues

| Virtue | Assessment and evidence |
| --- | --- |
| Working | Supported for exercised nominal requests and structured errors; strict response equality has one malformed-input exception. The 546-test suite also passes. |
| Unique | Invocation shape and repository selection are no longer reconstructed by the runner from flags and metadata. Execution arguments and query echoes are distinct roles, so their explicit mappings are not automatically duplicated policy. |
| Simple | Improved coordination structure: explicit binding and one execution contract replace the distributed call-shape protocol. Five if sites disappear; scattered binding adapters consolidate. Carrier construction, generic forwarding and execution/policy indirection are real costs. The attributed syntax growth does not negate the removed mechanism. Exact whole-system semantic operator/operand/path minima remain unmeasured. |
| Clear | Review judgment favors explicit producer bindings and one execution interface; readers must also understand the new owner and partial binding. No independent reader study is claimed. |
| Easy | Modest exercised benefit: the keyword-binding scenario avoids one signature adapter. Both versions already permit extension without shared-runner edits. |
| Developed | Improved: a prepared invocation carries repository context and failure policy as a named concept instead of runner call-shape switches. |
| Brief | More declarations and explicit preparation, but fewer adapter dialects and no invocation interpreter. Higher signal at the execution boundary; caller verbosity remains a cost. Declaration counts alone do not measure signal-to-noise. |
| Coherent | Improved: registry and typed callers use the same execution contract. Existing term-admission and echo policies retain their specification owners. |

**Recommendation:** prefer the Command design over the incumbent. It replaces
distributed invocation coordination and improves Simple, Unique, Developed and
Coherent, with modest exercised Easy evidence. Explicit construction and indirection
remain costs; the comparison now accounts for what they replace. The user explicitly accepted the documented malformed-bounds exception and
authorized committing this candidate. The preferred correction is explicit bounds admission
with a regression test, recorded as an intentional behavior fix rather than hidden
inside a supposedly exact refactoring.

This completes a bounded validation study, including an unsuccessful strict-equivalence
check. It does not certify every consumer-validation scenario, supply a scalar virtue
score, or replace human approval. The user subsequently authorized commit and push. No production code was changed during this additional
validation; the candidate and rollback boundary remain available for review.

## Result of evaluating the revised skill

The worked review now accounts for the incumbent mechanism before interpreting
syntax deltas, distinguishes consolidation from wrapping, credits removed mechanism,
and retains genuine costs and the behavioral mismatch. Call and attribute attribution
reconciles to the unchanged census. The earlier raw-delta-based Simple judgment and
declaration-based Brief judgment are corrected without altering production code,
measurements or behavioral expectations.

This passes the worked-case check for the revised guidance. It is an in-session
reevaluation against the saved earlier assessment, not a blind independent evaluator
trial or proof of consistent behavior across models and repositories. The skill's
31 repository tests and package checks establish packaging/instruction integrity;
this concrete review supplies the requested application evidence.

## Retain or abandon the experiment

The user approved retaining the entire candidate and authorized commit and push.
One reviewed commit keeps this session's complete state together.
For abandonment, preserve any later unrelated work, restore the session-owned
tracked paths from the baseline, and remove only the newly added Command module
and validation records. Returning to main then restores the saved baseline.
Do not use a broad destructive reset, rewrite existing commits, or silently fold
this experiment into the baseline.
