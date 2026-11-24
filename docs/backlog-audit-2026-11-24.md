# Backlog reconciliation — 2026-11-24

This is the current roadmap reconciliation, checked against `4c56e52` (version 0.2.0),
source, test contracts, and Git history. The September audits remain historical evidence.
The purpose is to make implemented structural complexity and evidence for semantic analysis
visible alongside the earlier research capabilities, without inventing an approved next slice.

## Reconciled status

| Area | Current disposition | Evidence |
| --- | --- | --- |
| KR-001–041 | Previously shipped; no status reversal in this reconciliation | Existing backlog entries and September acceptance audits |
| Carrier guards KR-042–049 | Shipped | `tests/test_python_carrier_guards.py`, `tests/test_python_carrier_guard_characterization.py` |
| Variable clusters KR-042b | Shipped, including caller-supplied clusters of 2–8 names | `tests/test_python_variable_cluster.py`; `65fd248`; query validation in `operation_registry.py` |
| KR-050–051 | Complete; September active labels are historical | `docs/dogfooding/kr050-git-characterization.md`, `docs/dogfooding/kr051-reference-replay.md`, executable corpus tests |
| KR-052–053 | Complete | Neighborhood/topology characterization and `docs/dogfooding/kr053-topic-family-replay.md` |
| KR-054 | Complete, including compact identity/shape and usefulness comparison | `docs/dogfooding/kr054-duplicate-evidence.md`, `tests/test_python_duplicates.py` |
| KR-055 external field rules | Initial and follow-on shapes shipped; further shapes remain possible | `tests/test_python_external_field_rules.py`; comparison, arithmetic, field-call, format, test-link and bounded-history admissions |
| KR-056 primitive density | Shipped | `2f8964d`, `6f28bd1`, `tests/test_python_primitive_density.py`, typed frontend tests |
| KR-057 structural complexity | Three measures shipped with explicit syntax boundaries | `tests/test_python_structural_complexity.py`, typed frontend tests; admissions from `413002e` through `465d617` |
| KR-058 function/class profiles | Exact, batch, and class profiles shipped with bounded source observations | `54f7c60`, `bf9c632`, `6c0fb69` and follow-ons; profile tests in `tests/test_mcp_frontend.py` |
| KR-059 object lifecycle | Shipped, including composite links and optional bounded history | `39d1cfa` through `22dcef8`, `tests/test_python_object_lifecycle.py`, frontend/composite tests |

KR-056–059 are retrospective identifiers for already implemented capabilities, not claims
that new behavior was delivered by this documentation change. The duplicate KR-042 identifier
is resolved by calling the variable-cluster sequence KR-042b; carrier guards retain KR-042.
Historical commits need not be rewritten.

## Structural complexity and semantic analysis

The recent feature history is substantially structural/profile work. Operand, operation, and
path counts are distinct measures; the older cyclomatic/nesting report does not describe all
of them. Profiles compose those measurements with primitive density, decision sites, comparisons,
attribute access, and comprehension structure. Class profiles add direct declared-field access
by methods. README counting rules remain the detailed usage contract.

Carrier guards, explicit variable clusters, external field rules, and lifecycle observations
also support semantic reasoning about rules and ownership. Primitive density reports syntactic
annotation categories, not resolved domain types. Lifecycle transitions describe source order,
not runtime behavior. A consuming human or agent owns semantic interpretation, hypotheses,
and any proposed refactoring. These development directions remain within ADR 0001 and ADR 0006.

## Remaining choices and acceptance boundaries

The backlog now exposes continuing work rather than implying that only KR-055 remains:

- **Structural syntax coverage:** select one syntax/measure pair and specify its counting rule.
  Current diagnostics include lambda operands; `while`, `with`, and `match` operations;
  loop `else`, `try` with `else`/`finally`, `except*`, `break`/`continue`, and asynchronous
  control flow in paths. These examples do not imply every measure rejects the same syntax.
- **Profile and semantic evidence:** choose a concrete missing observation from a consumer
  question. Current profiles and field-rule/lifecycle reports do not establish semantic ownership,
  whole-program dataflow, runtime dispatch, or invariant enforcement.
- **Consumer validation:** select a bounded study of the newer structural/profile evidence.
  Earlier completed dogfooding does not prove the usefulness of every later observation.
  Retain query, revision, diagnostic/truncation information, and raw packets separately from
  consumer hypotheses if this study is undertaken.

No new delivery priority or implementation slice was selected during reconciliation. Each next
admission still needs preflight scope/callers, a focused contract, red/green evidence where
applicable, fast-suite verification, and review before commit.

## Documentation slice evidence

- **Preflight:** clean working tree at `4c56e52`. Scope: backlog, current audit pointer,
  README navigation, and the refactoring catalog that consumes the capability descriptions.
  Source and tests were inspected; no production behavior or tool schema changed.
- **Classification:** documentation reconciliation. No red result is claimed. The existing
  tests establish the implementation baseline rather than testing new documentation behavior.
- **Baseline:** `./full_test` passed (422 tests, Ruff lint/format and diff checks). Focused
  structural, primitive-density, lifecycle, variable-cluster, external-field and MCP frontend
  tests passed (220 tests).
- **Final verification:** `./full_test` passed (422 tests, Ruff lint/format and diff checks).
  Local Markdown links/anchors, unique backlog identifiers, cited file paths, and the complete
  diff were checked before staging. Execution results accompany the staged review.
- **Test-refactor decision:** no test or production refactor is needed for this documentation slice.
- **Post-slice review:** README, backlog, audit siblings, catalog hand-offs, analyzer boundaries,
  and typed frontend callers were checked. Corrected stale cluster bounds and the backlog's
  support-server startup wording to match AGENTS.md. No additional documentation follow-up
  was found within this scope; the capability/study choices above remain explicit future work.
