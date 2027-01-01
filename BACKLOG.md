# Otter KR research backlog

This backlog turns `knowledge-representation-specification.md` and
`potential_specifications.yaml` into small, demonstrable research capabilities.
The product boundary is an evidence-only FastMCP server: deterministic tools report
observations, while an LLM using testing or refactoring skills interprets those observations and
chooses actions. The server never makes judgments, names concepts, recommends refactorings, or
assigns virtue scores.

The north star is grounding craftsmanship: make code and its history understandable enough for
humans and agents to make well-founded design, testing, and refactoring decisions. Generative
skills own interpretation and change; this server owns inspectable evidence. See [ADR
0006](docs/adr/0006-grounding-before-generation.md).

The repository now admits the implemented evidence operations through operation-specific typed
MCP tools. The generic `research` entry point remains as a compatibility router while clients
migrate. Historical slice descriptions below retain their original acceptance language; new
work should extend the typed surface and preserve the compatibility envelope.

Durable architectural decisions live in [`docs/adr/`](docs/adr/); this file tracks iteration-sized
admissions and validation work.

## Current work and remaining decisions

Structural complexity and evidence for semantic analysis are ongoing development directions.
The shipped baseline includes operand/operation/path measures, primitive density, exact function
and class profiles, carrier guards, variable clusters, object lifecycle, and external field rules.
“Semantic analysis” here means giving a human or consuming agent the observations needed to
reason about rules, ownership, and representation. The server does not infer semantic identity or
make design judgments.

| Area | Shipped baseline | Remaining work to select |
| --- | --- | --- |
| Structural complexity (KR-057) | Distinct operands, operation occurrences, structural paths, and per-measure diagnostics | Admit one unsupported syntax shape for one measure, with an explicit counting contract |
| Function/class profiles (KR-058) | Exact and batch profiles, class fields/methods, bounded control/access/call/return/annotation sites, ordinary and annotated assignments, and raw receiver attributes | Select further assignment forms or another missing observation from a consumer question; syntax does not establish dataflow or enforced type guarantees |
| Semantic-analysis evidence (KR-042b, KR-055, KR-056, KR-059) | Clusters, external field rules, annotation density, lifecycle and existing carrier guards | Extend one observable rule or relationship shape when a consumer question demonstrates the gap |
| Consumer validation | General dogfooding and regression corpus | Independent reviewer/provider-effect trials remain open |
| Incoming call syntax | Bounded from-imports, alias call candidates, bindings, and excluded-scope locations, with per-file captured-byte identity | Qualified module calls and additional syntax scopes need separately bounded admissions; content identity is not runtime target resolution or an atomic snapshot |

`python_design_snapshot`
captures one exact function from a tracked working-tree file or a regular blob at a resolved
Git commit, with content identity and the same profile measurements from the captured bytes.
Malformed revisions and unavailable source remain explicit, including immutable provenance for
missing committed paths. `python_design_snapshots` admits an explicit batch of 1–16 distinct
targets from the working tree or one resolved commit, retaining request order, per-target failures,
and coverage. Each selected file is captured and parsed once; historical batches resolve the
revision once for the entire scope. `python_compare_design_snapshots` now compares complete
batches of 1–16 distinct targets with matching repository/target-set identity and supported measurement
contracts, preserving source provenance and reporting individual structural count deltas offline.
Targets match by exact identity, with results in baseline order. Incomplete or inconsistent scopes
reject as a whole. `python_compare_design_scopes` separately admits different complete selections:
exact matches retain individual deltas, while targets selected only on one side retain that
side's counts and provenance without a counterpart or delta. Selection differences do not prove
code addition/removal, rename identity, or overall complexity reduction. Partial/incomplete report
comparisons and explicit cross-selector correspondence remain later admissions to select.

The remaining choices in the table are not a newly prioritized delivery order.
KR-050–054 are complete. KR-055 is one continuing evidence area, not the entire remaining backlog.
The detailed boundaries below distinguish shipped admissions from possible extensions.

## Reference implementation notes: `../gitminer-dash`

`../gitminer-dash` is a source of executable examples, not an authority over this project's
contract. Useful evidence-layer patterns to carry forward are:

- `insights.models.AnalysisSnapshot`: versioned, period-bounded snapshots with normalized paths;
- `insights.models.EvidenceRef`: small typed references (`kind`, `value`) that let a consumer cite
  observations without re-scanning the repository;
- `insights.snapshot_builder`: load a bounded commit window, sort deterministically, and retain a
  bounded set of commit references per file;
- `algorithms.file_changes`: per-file commit count, average changed lines, total change, and
  percent size change as separate observations;
- `algorithms.affinity_calculator`: ignore single-file commits, sort pair keys, accept iterators,
  and inject the weighting function for isolated tests;
- `repository_context`: explicit repository path plus bounded `since`/`until` history walks;
- `insights.evidence_builder`: attach canonical source references to ranked observations.

Do not carry over `insights.llm_client`, prompt construction, narrative generation, advisory
labels such as `coupling_pressure`, or UI-facing judgments. Those belong in the consuming LLM
workflow, not in this MCP evidence layer.

## Shared contract and rules

Every new tool must:

- accept an explicit repository root (and any other inputs) on every call; no repository context
  or analysis state may survive between calls;
- return machine-readable evidence with stable ordering, relative locations, counts, warnings,
  and provenance for each observation;
- never import, execute, modify, or infer semantic concept identity from target code;
- report unsupported inputs through a stable rejection (`unsupported_language`,
  `not_a_repository`, `repository_access_failed`, `invalid_query`, or `not_implemented`) rather
  than silently widening scope;
- preserve the current Python-only boundary until another language is explicitly admitted;
- carry a report version before its output is consumed by composite tools.

The shared path is:

`MCP request -> explicit repository root -> repository guard -> language adapter -> deterministic evidence -> structured report`

The first cross-cutting slice establishes only the MCP boundary and stable rejection envelope.
It performs no repository, filesystem, AST, or Git work. Later slices progressively admit those
operations one evidence shape at a time.

Repository access follows the boundary in [ADR 0003](docs/adr/0003-hexagonal-git-adapter.md): research tools depend on small, capability-shaped
Python protocols; the initial infrastructure adapter satisfies those protocols by invoking the Git
executable with argument arrays. Report/domain types do not import the adapter, and the adapter does
not import MCP handlers. New Git needs first become an explicit port, then an adapter operation,
then a tool admission. Import-cycle checks are part of the architecture acceptance criteria.

## Delivery sequence

### Foundation

#### KR-001 — Start a stateless reject-everything skeleton *(shipped in `bab9577`)*

- **Source:** both specifications; statelessness, portability, and evidence-layer constraints.
- **Admits:** MCP startup, command registration, and an explicit `repository_root` parameter on
  research requests.
- **Observable result:** every research request returns the same structured `not_implemented`
  rejection; the response includes no repository-derived evidence.
- **Still rejected:** all filesystem access, repository validation, AST analysis, Git history,
  language analysis, semantic concepts, and every research capability.
- **Acceptance:** calls are independent and order-independent; no process-global repository
  context is retained; the server starts cleanly; unsupported requests have stable JSON shape;
  the existing `names` implementation is disabled or unreachable from the admitted MCP surface.

#### KR-002 — Make evidence reports versioned and provenance-bearing *(shipped in `7c1845b`)*

- **Source:** `output_contract`, `evidence_packet_example`, and Principle 2 (one authoritative
  representation).
- **Admits:** the stable report/rejection envelope around the reject-everything skeleton.
- **Observable result:** each rejection has a schema version, operation, supplied query metadata,
  and deterministic error code, without repository-derived facts.
- **Still rejected:** all analysis facts and repository access.
- **Acceptance:** stable ordering and JSON serialization are tested; every future tool can reuse
  the envelope without introducing session state; bounded reports preserve enough provenance for a
  consumer to cite evidence without requesting the same raw facts repeatedly.

### Current-state evidence (no history required)

These slices answer “what exists now?” and can run on a copied source tree.

#### KR-003 — Inventory Python files and parse health *(shipped in `ffb104a`)*

- **Admits:** Python file inventory for one Git repository context, using Git's tracked-file list
  as the source of file identity.
- **Observable result:** sorted tracked Python files, byte/line counts, module classification, parse
  status, and syntax-error locations.
- **Still rejected:** symbols, imports, Git history, untracked files, and non-Python files.
- **Acceptance:** Git's own path/ignore knowledge is not duplicated; unreadable and invalid tracked
  files become warnings, not lost evidence; the file-source port is replaceable in unit tests.

#### KR-004 — Search Python names *(shipped in `efcf123`)*

- **Admits:** exact and lexical-family identifier search for Python source.
- **Observable result:** definitions, parameters, assignments, and references with path, line,
  column, role, and parse failures.
- **Still rejected:** ownership claims, semantic concept identity, call-graph meaning, and other
  languages.
- **Acceptance:** existing five-test contract remains green.

#### KR-005 — Report direct Python imports and dependency edges *(shipped in commit `2b57868`)*

- **Admits:** statically visible `import` and `from ... import ...` edges.
- **Observable result:** source module, target module, imported names, relative-import level, and
  unresolved-import warnings.
- **Still rejected:** runtime imports, package installation metadata, call-graph edges, and cycles
  inferred across unresolved modules.

#### KR-006 — Report function-level complexity pressure *(shipped in commit `170914d`)*

- **Admits:** Python functions and methods in one repository.
- **Observable result:** deterministic nesting, branch, line, and cyclomatic-style counts with
  function locations.
- **Still rejected:** language-specific execution-cost claims, performance diagnosis, and a global
  “badness” judgment.

#### KR-007 — Find repeated literals and constants *(shipped in commit `4227845`)*

- **Admits:** repeated non-trivial literals in Python code, grouped by normalized value and source
  locations.
- **Observable result:** counts, locations, and literal-kind provenance.
- **Still rejected:** automatic extraction, semantic equivalence, and strings whose repetition is
  intentionally incidental.

#### KR-008 — Find repeated parameter and field groups *(shipped in commit `149b67e`)*

- **Admits:** repeated ordered parameter or attribute groups visible in Python AST structure.
- **Observable result:** grouped signatures/field sets, participating functions, and occurrence
  locations.
- **Still rejected:** a proposed value-object type or claim that a group is one concept.

#### KR-009 — Find duplicate helpers and near-duplicate algorithms *(shipped in this slice)*

- **Admits:** exact structural helper duplication within Python source.
- **Observable result:** candidate pairs/groups, normalized structural fingerprints, and locations.
- **Still rejected:** semantic clone claims, automatic merging, and cross-language similarity.

#### KR-010 — Map enum/type discriminations *(shipped in this slice)*

- **Admits:** Python `Enum` declarations and explicit comparisons/lookups involving one selected
  type.
- **Observable result:** all observed branches, lookups, and locations for that type.
- **Still rejected:** exhaustive semantic coverage claims and pattern matching in other languages.

#### KR-011 — Map tests to a selected symbol *(shipped in this slice)*

- **Admits:** naming- and import-based relationships between Python tests and one symbol.
- **Observable result:** candidate tests, matched evidence, and explicit “no mapping found” output.
- **Still rejected:** runtime coverage claims, proof of execution, and test-quality judgment.

#### KR-011b — Broaden symbol-to-test import evidence beyond `from ... import ...` *(shipped in `d21695e`)*

- **Admits:** additional static import shapes for one selected symbol, beginning with plain `import`
  plus attribute use, without changing the evidence-only contract.
- **Observable result:** separate citeable evidence for the newly admitted import shape, with stable
  path and source locations.
- **Still rejected:** dynamic imports, wildcard imports, re-export inference, and runtime coverage
  claims.

#### KR-011a — Establish capability-shaped Git evidence ports *(shipped in this slice)*

- **Admits:** the smallest typed repository capabilities needed by the first history slice,
  beginning with bounded commit metadata and patch retrieval.
- **Observable result:** tools declare their repository needs through protocols; a Git-command
  adapter fulfills those protocols and turns exit status, stderr, and unavailable data into
  structured evidence or rejection.
- **Still rejected:** direct Git subprocesses in MCP handlers, a single catch-all repository
  interface, and library-specific objects leaking into report schemas.
- **Acceptance:** a fake adapter can drive tool unit tests; the real adapter is covered by a small
  integration suite; dependencies point inward from adapters to ports; import-cycle checks and
  deterministic argument construction pass.

### Git-history evidence

These slices answer “what changed together, and how often?” They require a Git repository and a
bounded commit window. They must preserve file identity across renames before co-change scores are
trusted.

#### KR-012a — Freeze the co-change weighting contract *(shipped in this slice; see [ADR 0002](docs/adr/0002-normalized-cochange-affinity.md))*

- **Decision:** use `1/C(N,2)` per pair, where `C(N,2)` is the number of unique file pairs in the
  commit. Each eligible commit contributes one total pair-affinity mass.
- **Source history:** the earlier draft specified a per-commit factor of `1/N`;
  `../gitminer-dash/algorithms/affinity_calculator.py` currently uses
  `2/(N*(N-1))`, which normalizes total pair mass instead.
- **History evidence:** `gitminer-dash` used `1/N` in its original October 2025 implementation
  (`9a91618`), then changed to `2/(N*(N-1))` in February 2026 (`f7d1284`). The later tests changed
  a two-file pair from `0.5` to `1.0`, while preserving `1/3` for each pair in a three-file
  commit. The commit message does not record a fuller rationale.
- **Admits:** one two-file commit and one three-file commit as executable contract examples.
- **Observable result:** pair scores, excluded single-file commits, sorted pair keys, and the
  exact weighting formula are visible in the report metadata.
- **Still rejected:** silently mixing formulas, interpreting the score as semantic coupling, and
  changing the formula through a UI or LLM prompt.
- **Acceptance:** write two-file, three-file, and broad-commit golden examples; expose the formula
  and invariant in report metadata; make the weighting function injectable for isolated tests.

#### Formula comparison

For a commit touching `N` files, there are `C(N, 2)` unique pairs:

| `N` | Earlier draft `1/N` per pair | Total mass | Adopted `1/C(N,2)` per pair | Total mass |
|---:|---:|---:|---:|---:|
| 2 | 0.5000 | 0.5000 | 1.0000 | 1.0000 |
| 3 | 0.3333 | 1.0000 | 0.3333 | 1.0000 |
| 4 | 0.2500 | 1.5000 | 0.1667 | 1.0000 |
| 10 | 0.1000 | 4.5000 | 0.0222 | 1.0000 |

The earlier specification captured “larger commits contribute less to each individual pair,” but
its total contribution grew as `(N-1)/2`. It therefore still let a broad mechanical change create
more aggregate affinity than a focused change. The adopted Gitminer revision incorporates
pair-count normalization, which makes commit size neutral in total mass and progressively dilutes
each pair as the commit widens.

The normalized formula does **not** by itself incorporate the other protections named in our
specification: source-file filtering, explicit time bounds, rename identity, merge/bulk-change
classification, or any confidence/minimum-observation rule. Those remain separate evidence
dimensions and must not be smuggled into the weighting formula.

#### KR-012 — Establish Git history context and bounded walks *(shipped in this slice)*

- **Admits:** one repository’s commits since an explicit `--since`/equivalent time boundary.
- **Observable result:** repository root, commit count, source-file filter policy, and a stable
  rejection when Git or the requested window is unavailable.
- **Still rejected:** scores, blame-based ownership, and unbounded history by default.

#### KR-013 — Rank current hotspots *(shipped in this slice)*

- **Admits:** file-level change frequency and churn within the bounded history.
- **Observable result:** ranked files with commit count, average changed lines, total size/diff
  change where available, recent commit references, and time-window provenance.
- **Still rejected:** causal claims, code-quality ratings, and function-level ownership.
- **Reference sample:** `gitminer-dash/algorithms/commit_frequency.py`,
  `algorithms/file_changes.py`, and `insights.snapshot_builder.py`.

#### KR-014 — Calculate global weighted co-change intimacy *(shipped in this slice)*

- **Admits:** commits touching at least two source files, weighted by the adopted `1/C(N,2)`
  formula for a commit with `N` source files.
- **Observable result:** descending file pairs, scores, commit counts, and the files excluded by
  policy.
- **Still rejected:** static dependency claims and semantic coupling claims.
- **Reference sample:** `gitminer-dash/algorithms/affinity_calculator.py`; its normalized formula
  is deliberately subject to KR-012a rather than copied implicitly.

#### KR-015 — Scope co-change to one file *(shipped in this slice)*

- **Admits:** a focus file and its ranked historical partners.
- **Observable result:** the same weighted score plus per-partner context, using the global algorithm
  without changing its meaning.
- **Still rejected:** arbitrary multi-file filters and semantic ownership.

#### KR-016 — Scope co-change to one file pair *(shipped in this slice)*

- **Admits:** an explicit pair of files.
- **Observable result:** pair score, contributing commits, and window/filter context.
- **Still rejected:** pairwise scores for an unbounded set and conclusions about why the files change
  together.

#### KR-017 — Preserve file identity across renames *(shipped in this slice)*

- **Admits:** Git rename detection during the existing history walk.
- **Observable result:** canonical file identity and scores that do not split at a path rename.
- **Still rejected:** content-semantic identity and rename inference outside Git evidence.

#### KR-017a — Emit bounded, citeable history snapshots *(shipped in `875efeb`)*

- **Admits:** one bounded history window projected into a versioned snapshot.
- **Observable result:** schema version, normalized period, total commits, per-file counts, and a
  bounded list of recent commit references.
- **Still rejected:** narrative summaries, recommendations, and unbounded raw commit payloads.
- **Reference sample:** `gitminer-dash/insights/models.py` and `insights/snapshot_builder.py`.

#### KR-018 — Report branch constructs added across commits *(shipped in `3e5a632`)*

- **Admits:** branch or conditional constructs added in successive commits for one Python file.
- **Observable result:** added-construct counts, locations, text, commit identities, and explicit
  first-parent/skipped-commit evidence.
- **Still rejected:** a refactoring recommendation or assertion that growth is harmful.

#### KR-018a — Report temporal and commit-message distributions *(shipped in `1764992`)*

- **Admits:** commits grouped into explicit calendar windows and syntactically recognized commit
  message categories.
- **Observable result:** complete weekly rows (including empty weeks), min/max/average counts,
  raw message category, normalized category, and unknown-category counts.
- **Still rejected:** productivity claims, intent certainty, and narrative explanations.
- **Reference sample:** `gitminer-dash/algorithms/weekly_commits.py` and
  `algorithms/conventional_commits.py`.

### Cross-evidence neighborhoods

These slices combine already-shipped evidence categories. They must preserve edge provenance and
must not turn deterministic association into concept identity.

#### KR-019 — Grow an exact/lexical neighborhood *(shipped in `618383a`)*

- **Admits:** one seed identifier, using exact-name and lexical-family passes only.
- **Observable result:** nodes, weighted edges, discovery pass, and ranked neighbors with reasons.
- **Still rejected:** structural, historical, and behavioral edges.

#### KR-020 — Add structural neighborhood edges *(shipped in `d45e3aa`)*

- **Admits:** repeated co-occurrence, shared files, imports, and explicit AST adjacency around an
  existing seed.
- **Observable result:** structural edges are added with separate provenance and weights.
- **Still rejected:** Git intimacy and call-graph claims.

#### KR-020a — Add direct `from`-import target edges *(shipped in this slice)*

- **Admits:** an absolute `from module import Seed` declaration as a distinct structural edge from
  the selected seed to its import target module.
- **Observable result:** repeated declarations aggregate under the `import target` reason with a
  deterministic weight and module occurrence count.
- **Still rejected:** plain imports, relative-import resolution, re-export inference, and repeated
  non-import co-occurrence.

#### KR-020b — Add plain-import alias target edges *(shipped in this slice)*

- **Admits:** an explicit `import module as Seed` declaration as import-target evidence.
- **Observable result:** the structural neighborhood reports the imported module under the existing
  `import target` reason through both the domain API and MCP operation.
- **Still rejected:** unaliased plain imports, relative-import resolution, re-export inference, and
  repeated non-import co-occurrence.

#### KR-020c — Resolve relative `from`-import target edges *(shipped in this slice)*

- **Admits:** relative `from` imports of the seed when their package target resolves within the
  tracked repository path.
- **Observable result:** single- and multi-level imports, including package initializers, reuse the
  canonical import resolver and report a normalized module target through the MCP operation.
- **Still rejected:** imports escaping the tracked package boundary, re-export inference, and
  repeated non-import co-occurrence.

#### KR-021 — Add historical neighborhood edges *(shipped in `5773aa8`)*

- **Admits:** bounded co-change relationships for a seed’s files.
- **Observable result:** historical edges and scores are distinguishable from structural edges.
- **Still rejected:** semantic clustering and agent-authored interpretation.

#### KR-022 — Add behavioral neighborhood edges *(shipped in `251a6bd`)*

- **Admits:** statically visible calls, shared field manipulation, and selected enum/type behavior.
- **Observable result:** behavioral edges with evidence locations and edge reasons.
- **Still rejected:** dynamic dispatch certainty and inferred business concepts.

#### KR-022a — Report graph topology and bridge observations *(shipped in `d6b02c7`)*

- **Admits:** an already-built weighted file graph with an explicit algorithm, seed, and filtering
  parameters.
- **Observable result:** node/edge counts, average degree/edge weight, deterministic community IDs,
  cross-community edge totals, and bridge ratios/scores with their formulas.
- **Still rejected:** calling a file a bottleneck, architectural layer, or design problem.
- **Reference sample:** `gitminer-dash/algorithms/graph_statistics.py`,
  `insights/bridge_metrics_report.py`, and `algorithms/community_flow.py`.

### Topic change history (hunk-family ancestry)

This is a separate history capability from co-change affinity. Its seed is one topic commit, not
a file or term. The output is a graph or ordered family of prior change evidence. It may help a
consuming debugging/refactoring skill investigate where a defect was introduced, but the MCP must
never claim that a commit caused a defect.

`gitminer-dash/insights/fixback_scanner.py` provides useful starting mechanics: unified-diff hunk
extraction, line-number-independent fingerprints, first-parent diffs, merge exclusion, bounded
history, and explicit overlap evidence. It is narrower than this capability: it compares adjacent
file touches, favors short-term fix-like follow-ups, and hashes complete patch bodies. It does not
walk a topic backward through a recursive hunk family or establish line ancestry.

#### KR-023 — Validate and describe one topic commit *(shipped in `5355606`)*

- **Admits:** one commit reference in one Git repository.
- **Observable result:** commit identity, parent identities, timestamp, message, changed paths,
  change types, and unified-diff hunk ranges/content references.
- **Still rejected:** any prior-commit matching, defect claims, and merge traversal unless an
  explicit policy is supplied.
- **Acceptance:** initial commits, missing commits, binary files, renames, and merge commits have
  explicit evidence/status rather than silent fallback.

#### KR-024 — Extract stable topic hunk evidence *(shipped in `1be7348`)*

- **Admits:** the topic commit's textual hunks for supported text files.
- **Observable result:** file identity, old/new ranges, added/deleted/context lines, normalized
  hunk body, and a deterministic fingerprint that excludes diff headers and line numbers.
- **Still rejected:** semantic equivalence, AST identity, and claims that matching means causation.
- **Acceptance:** identical edits at different line numbers match; changed context, duplicate hunks,
  encoding failures, and binary patches remain distinguishable or explicitly uncertain.

#### KR-025 — Walk backward through first-parent history *(shipped in `98e19fb`)*

- **Admits:** prior commits touching files represented by the topic hunks, within an explicit
  commit/time/depth budget.
- **Observable result:** an ordered candidate stream with commit identity, parent, path, diff hunk
  evidence, and the traversal policy used.
- **Still rejected:** merge-parent expansion, unbounded history, and recursive family matching.
- **Acceptance:** traversal stops at the root, honors depth and time bounds, skips or reports merges
  according to policy, and never follows an unrelated file silently.

#### KR-026 — Match topic hunks to prior hunks *(shipped in `6662617`)*

- **Admits:** exact normalized hunk-body matches between the active topic family and one prior
  candidate commit.
- **Observable result:** match records containing topic hunk ID, prior hunk ID, file identities,
  shared fingerprint/context, line ranges, commit distance, and match method.
- **Still rejected:** approximate matches, semantic matches, and “introduced defect” conclusions.
- **Acceptance:** no-match candidates are represented; duplicate fingerprints do not collapse
  unrelated locations; every match is traceable to both diffs.

#### KR-027 — Add line/context overlap matching *(shipped in `d18c332`)*

- **Admits:** a second deterministic matcher for hunks whose exact bodies changed but whose line
  context or mapped ranges overlap.
- **Observable result:** exact-match versus context-match method, overlap counts, normalized context,
  and the raw ranges used to calculate the match.
- **Still rejected:** a single opaque score with no components and semantic judgment about likely
  cause.
- **Acceptance:** the report preserves separate evidence for exact, context, and range matches so
  an LLM can choose how much trust to place in each.

#### KR-027a — Trace topic preimage lines to prior origins *(shipped in `f82abcf`)*

- **Admits:** deleted or replaced lines from the topic hunk, resolved against the topic commit's
  first parent using Git blame or an equivalent line-origin operation.
- **Observable result:** prior origin commit, path, line range, source revision, and the exact
  preimage text used for the lookup.
- **Still rejected:** origin claims for newly added lines with no preimage, merge-parent ambiguity,
  and any assertion that the origin introduced a defect.
- **Acceptance:** line shifts, repeated text, deleted files, and unavailable blame data produce
  explicit origin candidates or discontinuity records; the report distinguishes line origin from
  hunk-text similarity.

#### KR-028 — Expand a matched hunk family backward *(shipped in `bcbada0`)*

- **Admits:** when a prior match is found, that prior hunk becomes an active family member and the
  walk continues toward its parent.
- **Observable result:** a bounded ancestry graph with parent/child match edges, family member
  commit IDs, hunk IDs, traversal depth, and termination reason.
- **Still rejected:** unlimited graph search, cross-file semantic propagation, and causal labels.
- **Acceptance:** family expansion is deterministic, deduplicated, budgeted, and preserves branches
  where multiple prior hunks match the active family.

#### KR-029 — Resolve path changes in a hunk family *(shipped in `9d28b36`)*

- **Admits:** Git rename/copy evidence while following an active hunk family across paths.
- **Observable result:** path transition records, old/new path identities, rename evidence, and
  explicit discontinuities where identity cannot be established.
- **Still rejected:** content-only guesses presented as Git identity and silent family breaks.

#### KR-030 — Emit a topic family-history report *(shipped in `0afa5d6`)*

- **Admits:** the complete evidence graph from one topic commit under the selected policies.
- **Observable result:** topic metadata, family members ordered by ancestry, match edges, unmatched
  hunks, skipped commits, budgets, and provenance sufficient for a consumer to inspect every link.
- **Still rejected:** “this commit introduced the bug,” blame assignment, refactoring advice, or
  testing conclusions.
- **Acceptance:** a consuming debugging skill can cite a prior commit and hunk without rescanning
  raw Git history; incomplete evidence is visible in the report.

#### KR-031 — Cache and compare topic histories *(shipped in `7e6a02b`)*

- **Admits:** repeat requests for the same repository revision, topic commit, matching policy, and
  budget.
- **Observable result:** deterministic cache key, schema/policy version, cache hit/miss evidence,
  and identical family output for identical inputs.
- **Still rejected:** stale results after repository revision or policy changes.

### Composite evidence packages

#### KR-032 — Project a seed evidence report *(shipped in `6e69957`)*

- **Admits:** a user-supplied seed plus an existing evidence neighborhood.
- **Observable result:** a report that organizes matching nodes, edges, locations, counts, and
  provenance under the supplied seed without asserting what the seed means.
- **Still rejected:** concept identity, LLM reasoning, recommendations, and unsupported evidence
  re-derivation.

#### KR-033 — Inventory representation signals *(shipped in `9b9c721`)*

- **Admits:** a bounded composite of hotspots, duplication candidates, branch growth, repeated
  groups, and ownership-related observations already available from prior tools.
- **Observable result:** raw counts, ranked locations, repeated structures, and links back to source
  evidence. Categories describe the measurement, not whether the code is good or bad.
- **Still rejected:** pressure judgments, virtue scores, automatic refactoring, and design advice.

#### KR-034 — Generate a review evidence packet *(shipped in `6c2a630`)*

- **Admits:** a selected set of changed files or a commit range.
- **Observable result:** one deterministic, machine-readable packet for an agent or reviewer,
  including relevant names, dependencies, tests, history, and pressure signals.
- **Still rejected:** approval/rejection of the change and invented semantic conclusions.

#### KR-035 — Generate change-oriented evidence for one term *(shipped in `7076657`)*

- **Admits:** one term mapped through the existing neighborhood and signal inventories.
- **Observable result:** evidence organized by names, ownership observations, multiplicity,
  coupling, history, and existing representations, with every item traceable to source data.
- **Still rejected:** proposing or applying a refactor, claiming that one design is correct, or
  making any virtue judgment.

## Dogfooding and characterization

The MCP is an evidence layer, so dogfooding must test both whether an observation is correct and
whether a consumer can use it without the server smuggling in a conclusion. A single repository
cannot answer all of those questions. Use three deliberately different corpus classes:

1. **Planted-history fixtures** — tiny temporary Git repositories whose commits, renames, merges,
   repeated hunks, and defect/fix relationships are known exactly. These are the executable oracle
   for correctness and boundary behavior.
2. **Mature/reference repositories** — the default set is `gitminer-dash`, `quizzology`,
   `OpenModelica`, `otter-kr`, and `langchain-ai/deepagents`, covering long history, medium
   application structure, parser-warning edge cases, self-hosting, and a larger multi-package
   Python project. These test scale, path diversity, real merge practices, and whether reports
   are viable to inspect.
3. **Blind discovery targets** — repositories selected without tailoring queries to expected
   answers. The default set is also used for discovery unless a slice needs a distinct target such
   as `boxed/mutmut`; the consumer records hypotheses separately from MCP output and may not edit
   the evidence report.

Do not choose between a well-known codebase and pure discovery: calibrate on planted fixtures,
triangulate on mature references, then run blind discovery. Treat every interpretation as a
hypothesis until it is supported by citeable evidence. For each run, retain repository revision,
tool/report versions, query parameters, elapsed time, warnings, and the raw evidence packet.

### KR-036 — Build a planted Git characterization corpus *(shipped in `d2a30bd`)*

- **Admits:** a versioned fixture suite covering empty and initial repositories, focused two-file
  commits, broad commits, repeated edits, moved files, merge commits, binary files, deleted files,
  and a topic fix with a known preimage commit.
- **Observable result:** fixtures expose expected commit IDs, paths, hunk fingerprints, ancestry
  edges, and affinity values as test oracles.
- **Still rejected:** assumptions based only on output that “looks reasonable” in a real project.
- **Acceptance:** each fixture states its invariant in prose and executable assertions; fixtures
  are deterministic to regenerate and include negative cases where no relationship exists.

### KR-037 — Characterize current-state Python evidence *(shipped in `7ed7c58`)*

- **Admits:** the current-state tools against the fixture corpus and a clean checkout of this
  project.
- **Observable result:** inventory, parse failures, names, imports, structure, and test mappings
  agree with independently checked AST/CLI facts and preserve stable ordering/provenance.
- **Still rejected:** treating this repository's shallow history as evidence for history tools.
- **Acceptance:** compare selected results with independent scripts or standard-library AST walks;
  record false positives, false negatives, unreadable-file behavior, and runtime/resource bounds.

### KR-038 — Triangulate Git-history evidence on mature references *(shipped in `69489d9`)*

- **Admits:** bounded history, hotspots, affinity, and topic-history reports for the default
  dogfooding set pinned to immutable revisions.
- **Observable result:** every sampled score and history edge can be reproduced with direct Git
  commands or a small independent checker; rename and merge policies are visible in the report.
- **Still rejected:** using an LLM's narrative agreement as proof of correctness.
- **Acceptance:** sample focused, medium, and broad commits; verify the adopted `1/C(N,2)` invariant,
  first-parent bounds, path identity, and topic-family termination; discrepancies become fixtures
  or explicit limitations.

### KR-039 — Run a blind discovery study *(shipped in `1ae16ee`)*

- **Admits:** a fixed query budget over reference repositories, with the analyst initially blinded
  to expected hotspots or known refactor targets.
- **Observable result:** timestamped evidence packets, analyst questions, cited observations, and
  a separate log of hypotheses, interpretations, and actions.
- **Still rejected:** server-generated labels such as “bad design,” “root cause,” or “refactor
  candidate.”
- **Acceptance:** a second analyst can reproduce the packet from the recorded inputs; each claim is
  marked as directly observed, derived by the consumer, or unresolved; unsupported findings are
  counted rather than silently discarded.

### KR-040 — Evaluate evidence usefulness and operational viability *(shipped in `975aab6`)*

- **Admits:** repeat runs and independent review of the same packets across corpus classes.
- **Observable result:** correctness discrepancies, coverage of intended cases, reproducibility,
  latency, memory/size, warning rates, and reviewer-rated traceability are reported as raw measures.
- **Still rejected:** collapsing the measures into one quality score or allowing reviewer preference
  to alter MCP evidence.
- **Acceptance:** define stop/go thresholds before the run; reruns at the same revision are byte
  stable; changed revisions invalidate caches; every discovered gap gets a backlog item with a
  concrete admission boundary.

### KR-041 — Maintain a regression corpus from dogfooding *(shipped in `1aa4ef9`)*

- **Admits:** every confirmed discrepancy, surprising edge case, and useful blind-discovery query
  as a minimized fixture or golden evidence packet.
- **Observable result:** future changes replay the corpus and show added, removed, or changed
  evidence with explicit report-version and policy metadata.
- **Still rejected:** silently blessing an output because a human found it persuasive once.
- **Acceptance:** the corpus runs in `full_test`; failures identify the evidence contract that
  changed; real repositories are pinned by immutable revision rather than a moving branch.

### Seed-scoped carrier-guard evidence (misplaced-semantics observation)

These slices observe field-predicated access/modification of one named carrier. They never label
"misplaced semantics," recommend refactors, or rank smells. Queries are seed-scoped (`term` =
carrier identifier). Restart the otter-kr MCP from the current tree before each dogfood run.

#### KR-042 — Admit seed-scoped carrier-guard evidence *(shipped in this slice)*

- **Admits:** `python.carrier_guards` for one carrier identifier across tracked Python files.
- **Observable result:** `enclosed_branch` and pure single-exit `early_exit` occurrences with
  predicate `{expression, field, operator, value}`, `exit_kind`, carrier effects
  (`attribute_store`, `mutative_call`, `attribute_load`), stable ordering, and parse warnings.
- **Still rejected:** judgment labels; non-identifier carriers; `match`/`case`; multi-statement
  guard bodies; `isinstance`; repo-wide discovery.
- **Acceptance:** unit and MCP contract tests green; missing `term` rejects with `invalid_query`.

#### KR-043 — Normalize predicate polarity for clustering keys *(shipped in this slice)*

- **Admits:** report-only `predicate_normalized` so complementary operators can share a cluster key
  without rewriting control-flow meaning (`effect_when` is the relation on the effect path).
- **Observable result:** each occurrence carries raw predicate and a deterministic normalized key
  `{carrier, field, value, effect_when}`.
- **Still rejected:** collapsing sites into one inferred rule.

#### KR-044 — Multiplicity rollup by normalized shape *(shipped in this slice)*

- **Admits:** grouped summary over one carrier's occurrences (counts, path spread, effect-role
  tallies).
- **Observable result:** `groups[]` with `predicate_normalized`, occurrence/path counts, paths,
  `effect_role_counts`, and `occurrence_refs`.
- **Still rejected:** ranked smell scores or badness weights.

#### KR-045 — Richer early-exit and else-guard shapes *(shipped in this slice)*

- **Admits:** multi-statement pure-exit guard bodies and `else_exit` when the else arm is only
  exits and the then arm carries carrier effects.
- **Observable result:** `control_shape` values `early_exit` and `else_exit` with `exit_kind`;
  polarity still reflects the effect path.
- **Still rejected:** treating arbitrary dual-mutate if/else as a guard.

#### KR-046 — Additional predicate forms (seed-scoped) *(shipped in this slice)*

- **Admits:** `isinstance(carrier, …)` predicates (chosen from dogfood frequency on otter-kr),
  including unary `not` and early-exit polarity normalization to `isinstance`/`not_isinstance`.
- **Observable result:** `predicate.operator`/`effect_when` use `isinstance`; `field` is empty.
- **Still rejected:** `in`/truthiness/`match` until separately admitted; full dataflow.

#### KR-047 — Optional file/path bound for tighter bundles *(shipped in this slice)*

- **Admits:** optional repository-relative `path` bound on `python.carrier_guards` (analyzer also
  accepts a `paths` tuple).
- **Observable result:** report `path_bound` lists the bound; only matching tracked files contribute.
- **Still rejected:** absolute paths, `..` segments, and implicit session-wide context.

#### KR-048 — Composite hook for carrier guards *(shipped in this slice)*

- **Admits:** a minimal link from seed/term composites into carrier-guard evidence when the seed is
  an identifier.
- **Observable result:** `python.seed_evidence` and `python.term_change_evidence` carry a distinct
  `carrier_guards` report; non-identifier seeds leave that field empty without rejecting the
  composite.
- **Still rejected:** auto-running guards for every composite or interpreting results in-server.

#### KR-049 — Characterize carrier-guard evidence in the regression corpus *(shipped in this slice)*

- **Admits:** planted fixtures for enclosed, early-exit, and rollup contracts, plus a pinned
  dogfood note when useful.
- **Acceptance:** characterization runs under `full_test`.

### Completed acceptance follow-ups

KR-050–054 closed the acceptance and study gaps identified by the September reconciliation.
Their completion does not establish acceptance of later structural/profile capabilities or every
possible syntax shape. New evidence admissions follow the current-work table above.

#### KR-050 — Complete characterization replay artifacts *(completed in this slice)*

- **Admits:** deterministic fixture identifiers, negative relationship cases, and versioned replay
  metadata for the planted Git corpus.
- **Observable result:** each fixture can be regenerated and independently checked without relying
  on incidental temporary-directory names or human interpretation.

#### KR-051 — Reproduce mature-reference and blind-study packets *(completed in this slice)*

- **Admits:** pinned packets and independent checks for the selected mature repositories, with fixed
  query budgets and raw operational measures.
- **Observable result:** sampled scores, history edges, warnings, elapsed time, and analyst claims
  are separately replayable and citeable.

#### KR-052 — Close neighborhood acceptance evidence *(completed in this slice)*

- **Admits:** the remaining structural, historical, behavioral, and topology acceptance cases in
  KR-020 through KR-022a, one evidence shape per slice.
- **Observable result:** edge provenance, filters, formulas, and locations are independently
  reproducible without turning association into concept identity.

#### KR-053 — Close topic-family acceptance evidence *(completed in this slice)*

- **Admits:** the remaining end-to-end characterization cases across KR-023 through KR-031 in
  dependency order.
- **Observable result:** every family member, match, path transition, termination, cache decision,
  and uncertainty remains citeable under explicit budgets and policies.

#### KR-054 — Compact duplicate evidence *(completed; progressive admission)*

- **Purpose:** reduce token cost and improve human readability without weakening stable duplicate
  identity or source citations.
- **Admission boundary:** duplicate-group representation, from verbose normalized AST fingerprints
  toward compact identity and structural shape evidence.
- **Default reject:** no silent change to the existing `python.duplicates` response; unsupported
  detail modes remain rejected until explicitly admitted.
- **Slice 0 — Measure current cost** *(gpt-5.6-luna)*: characterize serialized fingerprint sizes,
  occurrence citations, and current duplicate-group contracts across planted fixtures and the five
  dogfood repositories.
- **Slice 1 — Admit digest identity** *(gpt-5.6-sol; implemented in this slice)*: add a stable short digest alongside the
  existing fingerprint, with regression tests proving grouping and citations are unchanged.
- **Slice 2 — Admit compact structural shape** *(gpt-5.6-sol; implemented in this slice)*: report bounded shape facts such as
  helper kind, statement count, parameter count, call count, and branch count; keep raw identity
  evidence available.
- **Slice 3 — Admit an explicit compact operation** *(gpt-5.6-terra; implemented in this slice)*: expose a stateless
  `python.duplicates.compact` operation with a closed schema and stable rejection for unsupported
  detail requests; preserve `python.duplicates` unchanged.
- **Slice 4 — Compare agent usefulness** *(gpt-5.6-astra; implemented in this slice)*: replay the compact and full forms on
  mature and blind targets, recording token size, candidate selection, grounding citations, and
  whether the resulting refactoring hypotheses are actionable.
- **Quality gate:** stop or revise the plan if compact output saves tokens but loses the ability to
  identify occurrences, distinguish unrelated structures, or support source validation.

### KR-042b — Report variable-cluster evidence *(shipped across `d3a1b2b`–`bbfab2d`)*

- **Admits:** bounded Python variable names and, later, explicitly supplied name clusters.
- **Default reject:** unsupported languages, empty clusters, untracked files, dynamic or ambiguous
  constructs, and analysis modes not yet admitted.
- **Observable result:** citeable occurrences, reads, writes, guard context, construction sites,
  aliases, tests, history links, unresolved cases, and deterministic provenance. The report is
  evidence only; a consuming LLM may hypothesize an object or invariant.
- **Still rejected:** semantic object identity, automatic cluster discovery, invariant claims,
  object generation, and refactoring recommendations.

The original variable-cluster plan reused KR-042, already assigned to carrier guards. KR-042b
now identifies the cluster work; historical commits and notes retain their original identifier.

#### KR-042b admission order

1. **Closed skeleton:** admit no useful requests; establish the operation and rejection shape.
2. **One exact name:** report tracked-file occurrences, scopes, coordinates, and AST roles.
3. **Reads and writes:** classify loads, assignments, augmented assignments, deletes, and bindings.
4. **Guard context:** report enclosing conditions and nesting without claiming protection semantics.
5. **Explicit two-name cluster:** report shared scopes, guards, writes, and independent locations.
6. **Construction evidence:** report initialization and constructor-like assignments.
7. **Aliases and boundaries:** report statically visible aliases and parameter/return movement;
   preserve unresolved dynamic cases.
8. **Tests and history:** link cluster locations to test candidates, co-change, and hunk history.
9. **Bounded multi-name cluster:** admit caller-supplied clusters of 2–8 names under explicit
   budgets; retain unresolved edges and reject unconstrained whole-program inference.

Priority favors the simplest high-learning evidence first: exact occurrences, reads/writes, guard
context, and an explicit two-name cluster precede construction, aliases, tests/history, and bounded
multi-name summaries.

### KR-055 — Report external field-affinity evidence *(initial and follow-on shapes shipped)*

- **Purpose:** expose structural evidence that multiple external functions access the same fields
  on an explicitly identified class or dataclass, without calling that evidence misplaced
  semantics.
- **Operation:** `python.external_field_rules`, queried by an explicit carrier name.
- **Admitted:** class/dataclass declarations, annotated carrier-parameter bindings, direct field
  reads/writes/deletes, deterministic occurrence citations, pairwise field-affinity rollups, and
  repeated direct comparison, arithmetic, zero/one-positional-argument field-call, and single-field
  f-string format rules normalized by their structural operands, plus positive links to existing
  test-mapping evidence and a separate bounded-history operation filtered to observed paths.
- **Still rejected:** semantic ownership, boundary classification, confidence scores, candidate
  refactorings, untyped alias inference, indirect dataflow, multi-argument or keyword calls,
  unbounded history evidence, normalization, presentation ownership, or derivation rule shapes.
- **Evidence boundary:** the report describes repeated external field use; the consuming LLM or
  skill decides whether a rule has one coherent owner.
- **Next slices:** consider additional rule shapes one at a time, without widening into semantic
  ownership or refactoring recommendations.

### KR-056 — Report primitive annotation density *(shipped in `2f8964d`, renamed in `6f28bd1`)*

- **Admits:** `python.primitive_density` over tracked Python files, with function-parameter and
  class-body annotation observations, per-node/file counts, ratios, locations, and warnings.
- **Observable result:** primitive/generic versus specialized annotation counts; an empty counted
  set has a null ratio. Classification is syntactic, not resolved type identity.
- **Still rejected:** runtime type inference, an automatic primitive-obsession label, and claims
  that a specialized annotation proves a coherent domain type.
- **Evidence:** `tests/test_python_primitive_density.py` and the repository-only typed-tool
  contract in `tests/test_mcp_frontend.py`.

### KR-057 — Measure Python structural complexity *(shipped progressively)*

- **Admits:** `python.structural_complexity` / `python_structural_complexity`, with an explicit
  `operands`, `operations`, or `paths` measure for tracked Python functions and methods.
- **Observable result:** a located count or diagnostic per function, deterministic ordering, and
  parse warnings. Nested functions are measured independently; signature annotations, defaults,
  decorators, and docstrings are outside the measured body.
- **Shipped admissions:** distinct operands (`86ec982`), operation occurrences (`580dd8b`), and
  structural paths (`6916374`); subsequent slices admit keyword/dictionary unpacking, synchronous
  `for` operations, ordinary `try`/`except`, explicit raises, conditional-expression paths, and
  dynamic attribute-chain operands (through `465d617`). Comprehensions contribute one operation
  and one continuation in their enclosing scope; profiles expose their internal structure.
- **Still rejected:** interpreting structural paths as exhaustive runtime execution paths or
  counts as a quality score. Unsupported syntax yields a function diagnostic for that measure.
  Examples: lambda operands; `while`, `with`, and `match` operations; loop `else`, `try` with
  `else`/`finally`, `except*`, `break`/`continue`, and asynchronous control flow in paths.
- **Next admission choices:** pick one syntax/measure pair and define its count before widening;
  the examples above are current boundaries, not a promised implementation sequence.
- **Evidence:** `tests/test_python_structural_complexity.py` plus typed-tool acceptance and
  unsupported-measure tests in `tests/test_mcp_frontend.py`. Counting rules and examples are in
  [README.md](README.md#python-structural-complexity).

### KR-058 — Compose exact function and class profiles *(shipped progressively)*

- **Admits:** `python_function_profile` (`54f7c60`), `python_function_profiles` (`bf9c632`), and
  `python_class_profile` (`6c0fb69`), using a tracked relative Python path and qualified name.
- **Observable result:** function spans, cyclomatic counts, primitive annotation density, and
  independent structural measurements/diagnostics; bounded `if` predicates, comparisons,
  attribute reads/writes, and comprehension structure. Batches accept 1–16 targets, preserve
  request order, and parse each selected file once.
- **Class admission:** direct class-body annotation density and direct method profiles, with
  observed reads/writes of directly annotated fields through the receiver name. The method limit
  defaults to 8, maximum 16; site lists are bounded to 16 and report truncation.
- **Still rejected:** implicit target discovery, runtime dispatch, inherited-field resolution,
  semantic cohesion or ownership judgments. Missing, ambiguous, and unavailable targets remain
  explicit; one unsupported measure does not erase the other profile observations.
- **Evidence:** profile contract, decision/access/comprehension, target-status, and bound tests in
  `tests/test_mcp_frontend.py`; usage is in [README.md](README.md#python-function-and-class-profiles).

### KR-059 — Report seed-scoped object lifecycle evidence *(shipped through `22dcef8`)*

- **Admits:** `python.object_lifecycle` / `python_object_lifecycle` for an explicit carrier
  identifier: construction sites, field reads/writes/deletes, syntactic mutative calls, guard
  context, operation groups, source-order transitions, static aliases, and boundary links.
- **Observable result:** citeable occurrences, optional bounded history, and lifecycle evidence
  in seed/term composites (`ac1a504`).
- **Still rejected:** runtime lifecycle reconstruction, proof that a guard enforces an invariant,
  general dataflow or alias resolution, and inferred ownership or refactoring advice. Source-order
  transitions are observations rather than proof of execution order.
- **Evidence:** `tests/test_python_object_lifecycle.py`, lifecycle admission tests and composite
  contracts in `tests/test_mcp_frontend.py`.

## Backlog quality rules

Use the refactoring skills as review criteria, not as a reason to pre-build abstractions:

## MCP-assisted editing protocol

Every refactoring or TDD session should:

1. Check for an existing support server; reuse the owned session or start one only if none
   exists. Run at most one server and establish a narrow baseline query when MCP evidence is needed.
2. Record the repository revision and working-tree state represented by the evidence.
3. Re-query only after material edits, using bounded outputs relevant to the current change.
4. Stop the owned MCP in a cleanup/finally path before final verification and the atomic commit
   protocol; verify no otter-kr/FastMCP support processes remain and terminate any surviving child.
5. Optionally run one post-commit smoke query against the committed tree.

The MCP analyzes Git-known files only. Do not stage a new file solely to expose it to analysis;
use direct tests or a temporary tracked fixture when new-file evidence is needed. Process startup
is cheap, but full reports can be expensive in model context, so retain summaries rather than
repeating unchanged evidence.

- **Working:** each slice has unit and MCP contract checks before widening the admission.
- **Unique:** one report schema, one weight policy, one repository-context policy, and one source
  of truth for each deterministic fact.
- **Simple:** assess the resulting design's operators, operands, and paths overall, including
  existing code and callers. A small diff can add complication. One new evidence case per slice
  controls delivery risk; it is not a definition of design simplicity.
- **Clear/Easy:** names should distinguish observation (`cochange_score`) from interpretation
  (`candidate_concept` belongs to the consuming LLM, not this server); history windows and scope
  must be visible in results.
- **Frugal:** deterministic bounded reports should avoid repeated raw facts while retaining
  citeable provenance; context size is a design measure, not an excuse to omit evidence.
- **Verifiable:** each evidence item should identify its source revision and coordinates, plus a
  practical way to reproduce or inspect it with the MCP, Git, file reads, or another tool; consumers
  must be free to disagree with the report.
- **Developed:** give meaningful concepts, rules, and design roles an authoritative representation.
  Compare suitable pattern-based alternatives with the incumbent across the virtues; repeated data
  groups are one source of evidence, not a prerequisite for every type.
- **Brief:** derive composite reports from evidence rather than reprinting raw scans.
- **Coherent:** all tools use the same repository context, provenance, stable ordering, and reject
  vocabulary.

For every implementation slice, record observations and provenance in the server; keep inference
and action in the consuming LLM workflow. The server itself does not run the improvement test or
decide whether a representation is better. Prefer evidence that helps a skilled reviewer inspect
and challenge a proposed conclusion. Keep the default rejection path permanently useful for
unsupported languages, unknown query modes, and unavailable evidence.
