# Gather response metadata and outcomes

Baseline: `f759d20` on main, pushed before this refactoring. Scope: server response
projection, outcome helpers, their direct registry callbacks, and typed snapshot,
comparison, profile and structural-complexity handlers. This is characterization-backed
refactoring; no new production behavior or test-first bug fix is claimed.

## Establish the incumbent behavior

Direct callers of the old query/success/rejection helpers were inspected before
production edits. Registry admission supplies the existing rejection callback;
the runner distinguishes validation/repository errors from access failures; typed
handlers previously patched their custom queries onto completed responses.

Six characterization cases were added against the unchanged implementation. Five
protect override removal and replacement across success, query error, explicit
repository error, generic ValueError and access failure. One protects the complete
access-error payload. An initial expectation incorrectly included a command prefix
in the error message; inspection and the observed failure established that stderr
is the message and command details are separate. That expectation was corrected
before production edits. Dispatch/envelope checks then passed 26 tests.

The protected rules include omission of None, preservation of empty terms, tuple
terms serialized as lists, validation-only query overrides, explicit removal by
None overrides, error classification/propagation priority, report serialization,
and preservation of command/returncode/stderr details. Existing snapshot/comparison
and typed-tool tests protect their exact custom query and structured error shapes.

## Replacement accounting

| Responsibility | Incumbent mechanism | Resulting design and cost |
| --- | --- | --- |
| Project repository query fields | _query plus repeated positional forwarding through outcome helpers | ResponseContext.for_repository owns projection. One boundary factory retains the input vocabulary; outcomes carry the projected query. Adds a context instance and factory call. |
| Construct outcomes | Separate success/rejection helpers repeat operation/root, query assembly and envelope dictionaries | Context methods construct success via the existing EvidenceEnvelope and rejection via one shared shape. Required classification and diagnostic details remain explicit. Adds method dispatch. |
| Apply validation echoes | Runner builds an error-query dictionary and forwards its fields through helpers; other outcomes forward the original fields | Context applies overrides only for validation rejection, preserving omission/list rules. Adds a contextual projection on that error path; execution argument ownership stays with RepositoryCommand. |
| Preserve typed query shapes | Five returns patch a custom query into an already completed response | Typed profiles and snapshot execution pass their full ResponseContext to _execute_operation. No post-result patch is needed. Context construction replaces existing query coordination, not new tool behavior. |
| Serve admission callbacks | Registry calls raw-input rejection helpers | Small boundary adapters remain, delegating projection and envelope construction to the context. They retain operation-specific wording/corrections, not independent serialization policy. |

The old _query, _success, _not_a_repository and _repository_access_failed helpers
are removed. _run_operation remains the raw metadata admission adapter; the internal
execution helper takes Command and ResponseContext. Snapshot's single owner of Git
repository selection is preserved. Each typed handler still owns its operation-specific
query fields; the context carries and renders them rather than inventing a universal
query schema. The existing public EvidenceEnvelope remains the success-shape owner.

Across server, unchanged EvidenceEnvelope and new ResponseContext, complete AST syntax
counts change from 14 to 8 if sites and 40 to 17 dictionary expressions. Calls rise
398 to 414, attributes 111 to 139, functions 66 to 68 and classes 2 to 3. Added constructor,
factory and outcome method sites express pre-existing response paths and replace the
removed helper calls, forwarding and patching. They also introduce real allocation
and indirection costs. These observations include new code; they are not semantic
operand counts, total execution paths or a scalar virtue score.

The design improves Unique and Coherent through one projection/outcome contract,
Developed through a response concept, and Simple/Brief by removing repeated coordination
and envelope construction. Clear/Easy are review judgments grounded in the removed
forwarding and patching. New context construction and indirection remain tradeoffs.
The dictionary is not deeply immutable; no new immutability guarantee is claimed.

## Verification and review

An unchanged frontend test detected an indentation error in the migrated unsupported-
measure rejection. Production code was corrected; no existing expectation was weakened.
The focused dispatch/frontend/snapshot/comparison run passed 264 tests afterward.
The final full suite passes 580 tests with
`PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider`.
Ruff lint/format and git diff --check pass. Existing tests required no expectation edits.

A separate baseline package was extracted from f759d20 and exercised in a separate
process from the candidate. Both used the same disposable three-revision repository,
same dependencies and hash seed. All 345 identical-input public-tool cases match
exactly, including all 49 tools, compatibility operations, nominal requests and
invalid-input variants. This is finite fixture evidence, not exhaustive proof.
Raw scripts, case results and comparison.json are retained locally under
`/private/tmp/otter-kr-response-context-validation-f759d20/`.

Scoped review covered all old helper callers, raw admission adapters, validation
precedence, access diagnostics, typed custom queries and snapshot source failures.
No additional production change is proposed in this slice. No stdio support server
was started; in-process clients completed through their existing cleanup boundary.

Two new paths are intended additions: response_context.py and this validation record.
The other two paths modify server.py and dispatch characterizations. No ignored,
deleted or unrelated path is included. Commit and push require separate user approval.
