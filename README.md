# otter-kr

Deterministic source-repository evidence for coding agents, exposed through FastMCP.
The evidence layer answers what exists in a repository; the calling agent remains responsible
for interpretation and engineering judgment.

## Current capability

Operation-specific stateless tools expose deterministic Python and Git evidence operations. The
legacy `research` tool remains as a compatibility router for clients that cannot yet select typed
tools directly. Current Python evidence covers tracked-file inventory and parse health, names, imports, tests, complexity,
repeated literals and groups, structural duplicates, type discriminations, exact/structural/
historical/behavioral neighborhoods, graph topology, seed-scoped carrier guards, and external
field affinity. Composite operations project seed evidence, term-change evidence, representation
inventories, and review
packets without adding design judgments.

Git evidence covers bounded history, snapshots, hotspots, normalized co-change at global/file/pair
scope, branch additions, temporal and commit-message distributions, topic commits and hunks,
first-parent topic walks and families, rename identity, and line origins. Reports retain explicit
query bounds, stable ordering, source locations, warnings, and provenance. Unsupported or invalid
requests return structured rejections rather than widening the analysis silently.

The product remains Python-only and evidence-only: it does not import or execute target code,
infer semantic concepts, assign quality scores, or recommend refactorings. The detailed admission
boundaries and remaining research work live in [BACKLOG.md](BACKLOG.md#current-work-and-remaining-decisions).
Structural complexity and evidence for semantic analysis remain development directions: function
and class profiles, primitive density, carrier guards, variable clusters, object lifecycle, and
external field rules provide observations for the consuming human or agent to interpret.

### Python identifier and attribute uses

`python_names` accepts `repository_root` and `term` and reports lexical-family matches in
tracked Python source. Alongside definitions and ordinary name occurrences, it includes
attribute uses such as `neighborhood.observe_source(...)`. Attribute load, store, and delete
contexts have kinds `attribute_reference`, `attribute_assignment`, and `attribute_delete`.
A method call's callee is an attribute reference; that kind also includes non-call reads.
Locations use one-based lines and zero-based AST columns at the start of the attribute
expression, including its receiver. Augmented assignment has a store context.

These observations do not resolve receiver types, dispatch, or definition identity. Two
same-named attributes may be unrelated. Existing identifier kinds remain unchanged, and
the compatibility `research` operation `python.names` returns the same evidence.
Historical neighborhoods derive their seed paths from these occurrences, including files
whose only matching use is an attribute. This does not establish semantic coupling.

### Imported-name call candidates

`python_imported_call_sites` accepts `repository_root`, an absolute import `module`, an imported
`name`, and `paths` containing 1–16 distinct normalized repository-relative Python files.
It selects direct module-body absolute `from module import name [as alias]` declarations and
reports calls whose callee is that local name. The imported module is never loaded or resolved
to a file; it may be external to the repository. This typed-only operation leaves the
compatibility router unchanged.

Each parsed file has four independently bounded streams: `matching_imports`, `call_candidates`,
`binding_sites`, and `scope_gaps`. Each retains at most 16 source-ordered sites with a total and
truncation flag. Import display limits do not limit which aliases are investigated. Call sites
include their enclosing function/class declaration's name and location; `null` denotes module
syntax. These are syntactic enclosures, not resolved Python namespaces or runtime call targets.

Binding sites record parameters, store/delete contexts, other imports, definitions, global/nonlocal
declarations, exception targets, and pattern captures matching the selected spellings. They are
observations, not shadowing or name-lookup verdicts. Calls remain candidates even when such sites
exist. Class/function headers, lambdas, and comprehensions are excluded from call collection;
encountered excluded expressions mentioning selected aliases have gap locations. Gaps are not
an exhaustive list of Python binding or dynamic-dispatch limitations. Conditional/relative/star
imports and attribute calls do not select additional candidates in this admission. Absence of
candidates or binding sites never proves absence of callers or shadowing.

`coverage` counts requested and parsed files. File rows retain request order; `not_parsed` rows
have no invented zero counts. Inspect warnings and unavailable rows even with a top-level `ok`.
Only selected tracked regular Python sources are read. Evidence uses working-tree source;
it is not an atomic multi-file or historical snapshot.
Each parsed row includes `source` with its relative `path`, raw `byte_count`, and
`content_sha256`. The identity and syntax observations derive from one captured byte sequence;
the file is not reopened to hash it. Newline/text normalization for parsing does not change the
reported raw-byte identity. Parsed files without matching candidates still have source identity;
`not_parsed` rows do not. This supports checking whether reused evidence still refers to the same
bytes, without certifying a Git revision, authenticity, name resolution, or runtime call targets.

### Source-identified design-state snapshots

`python_design_snapshot` accepts an absolute `repository_root`, a repository-relative Python
`path`, a dotted `qualified_name`, and an optional non-empty `revision`. Without a revision, it
captures one tracked regular file's bytes and returns the selected function's existing profile
measurements. It never imports or executes target code.

A successful report includes `measurement_contract_version`, a `source` record identifying the
canonical repository root, relative path, byte count, and `content_sha256`, and a `profile` with
measurements, match status, warnings, and per-measure diagnostics. Identity and measurements use
one captured byte sequence, including uncommitted edits; no commit is required. Unchanged bytes
and query inputs give deterministic evidence. The identity covers that file, not the whole system.
The measurement contract starts at version `1`; counting or diagnostic semantic changes require
an explicit version decision before old and new reports can be treated as comparable.

Missing or ambiguous definitions and parse failures remain explicit profile observations, with
no invented counts. Untracked files return `untracked_source`; deleted, unreadable, or symlinked
tracked files return `source_unavailable`. Malformed selector values return `invalid_query`;
required fields and types follow the MCP schema. Repository access failures use existing errors.

With `revision`, the tool resolves the requested commit-ish once and reads the exact regular
file blob from that immutable commit. The `source` record has `kind = commit`, the resolved
`commit_sha`, and `blob_oid`, alongside the same byte identity and profile contract used for
working-tree snapshots. Historical evidence does not read current source or require a checkout;
it remains available when that file has changed or disappeared locally. Paths are matched literally.

A revision that cannot resolve to a commit returns `invalid_revision`. A missing or non-regular
file at that commit returns `source_unavailable`, with the resolved commit and path retained in
`error.source`. Missing function definitions and parse/measurement diagnostics stay in the profile,
just as they do for working-tree source. Queries do not modify the working tree or index.

For a baseline comparison, call the tool with `revision` set to the baseline commit or ref, then
call it with the same path and qualified name and omit `revision`. Check the resolved source
identity, measurement contract, and coverage before comparing the profiles. Repeat the current
query after each small, working, tested step; the consumer still assesses the resulting design
across the virtues and includes affected owners and callers in its investigation.

This is a typed-only entry point, like the existing profile tools; the compatibility router's
admitted operations are unchanged. Automatic design judgments, inferred rename identity,
and whole-system totals are not admitted.

### Bounded snapshot batches

`python_design_snapshots` takes an absolute `repository_root` and a `targets` list of 1–16 distinct
`{path, qualified_name}` selectors, plus an optional non-empty `revision`. Select affected owners,
siblings, and callers explicitly; the tool does not discover or widen the scope. Without a revision,
it captures working-tree bytes. With a revision, it resolves one commit for the entire batch and
reads only that commit's regular blobs, even if a branch moves during the request.

The result echoes the requested scope and returns one `snapshots` row per target in request order.
Each row identifies its target and has either `status = ok` with `source` and `profile`, or
`status = rejected` with an `error`. Files are captured and parsed once per batch, so sibling
functions share the same file identity. Working-tree capture across different files is not an
atomic repository snapshot; historical rows all refer to the same resolved commit. Unavailable
committed files retain that commit in `error.source`. An invalid revision rejects the whole batch
with `invalid_revision`, rather than producing rows from another state. Queries do not execute
target code or edit the repository.

`coverage` reports `requested_targets`, `captured_targets`, and `profiled_targets`. Captured means
source bytes were available; profiled means one matching definition was found. Profile warnings,
ambiguities, and unsupported measurements remain explicit. A top-level `ok` means the batch was
processed, even when every row is rejected; inspect the rows and coverage. Unavailable targets
are never dropped, and duplicate selectors are rejected before capture. Schema validation rejects
empty or oversized requests and malformed selectors.

These counts describe evidence coverage, not overall design quality. The consumer evaluates the
resulting design across the virtues, including affected code outside the diff; do not add per-function
operand or path counts and present the sum as whole-system complexity. To compare an affected
scope, call the batch tool with a baseline `revision`, then repeat the same targets without a
revision after each verified step. Inspect coverage and source identities before interpreting
measurement changes; missing targets do not establish that complexity was removed.

### Captured-report comparison

`python_compare_design_snapshots(before, after)` compares two captured `python.design_snapshots`
batch reports containing the same set of 1–16 distinct targets. Both reports must have complete
coverage, a found function with no profile warnings for every target, all three structural counts,
and measurement contract `1`. Repository identity and exact path/qualified-name pairs must match.
The two requests may list targets in different orders; comparison rows follow the `before` request.
Within each report, rows must follow its own request order. Each query root must exactly equal its
captured absolute source root; reports captured through root aliases remain unadmitted.
Working-tree and committed sources can be compared in either direction.

For each target, the result preserves each side's source identity and function location, reports individual
`operands`, `operations`, and `paths` counts, and gives signed `after - before` deltas.
Zero deltas describe those observations only. There is no aggregate complexity, virtue score,
or judgment about whether the resulting design is better.

Incomplete, malformed, duplicate, empty, and oversized scopes return `not_implemented`; supported shapes
with mismatched scope or measurement contracts return `incompatible_scope` or
`incompatible_contract`. Conflicting observations for the same content identity return
`inconsistent_evidence`. Unavailable measurements never become zero counts or no-change claims.
Targets from one file must share one source identity within a report, and committed reports must
refer to one resolved commit. One unusable target rejects the whole comparison without partial
deltas. Missing or incorrectly typed arguments follow normal MCP schema validation.

Comparison works offline on supplied observations: it does not reopen repositories, recalculate
profiles, or certify report authenticity. Both success and rejection envelopes have an empty
`query`, avoiding duplication of report payloads.

`python_compare_design_scopes(before, after)` admits different selections using the same
complete-report, repository-identity, measurement, and offline-validation rules. Each side must
still select 1–16 distinct targets. Its `scope` preserves `before_targets` and `after_targets`
in request order. `comparisons` contains only exact path/qualified-name matches, in baseline
order, with the same individual counts, provenance, and signed deltas as the strict tool.
`before_only` and `after_only` retain each unmatched target's source identity, function location,
and observed counts in that side's request order. All three are lists, including when empty;
the union can contain up to 32 targets. An unusable unmatched row rejects the entire operation.

Use this when an extraction or other representation change needs different selected owners on
each side. A target selected only before might still exist after: selection membership does not
establish addition, removal, movement, or a rename. Exact matches do not prove semantic identity
either. Unmatched observations have no invented counterpart, zero substitute, or delta. The
result states these limitations and does not total complexity or decide whether the refactoring
improved the design. Consumers choose the affected scope and account for retained, replaced,
and added responsibilities. The original strict comparison still rejects unequal target sets.

### Python structural complexity

Call `python_structural_complexity` with a `repository_root` and a `measure`. The report
gives a count and source location for each tracked Python function and method.
Each nested function is measured in its own row. Docstrings, decorators, defaults, and
signature annotations are outside the measured body.

- `operands` counts distinct declared parameters, body names, maximal attribute chains, and
  typed literal values. An expression-rooted chain such as `items[0].name` contributes
  the chain and its receiver inputs, `items` and `0`. A lambda receives a function diagnostic.
- `operations` counts occurrences of assignments, arithmetic, Boolean and comparison
  operators, calls, attribute and subscript lookups, and collection displays.
  Augmented assignment contributes two operations. Each attribute hop contributes
  one. A collection display and a constructor call each contribute one operation
  in addition to any operations in their children. Control flow such as `if` and
  `return` contributes through its expressions and bodies. Ordinary `try` statements
  likewise contribute through their clauses. A `raise` contributes through its exception
  and cause expressions. A comprehension contributes one operation at the enclosing
  scope. A synchronous `for` contributes through its target, iterable, body, and
  `else` clause once as written. Other unadmitted syntax produces a function diagnostic.
- `paths` starts at one for straight-line code, ending a route at a return,
  an explicit raise, or fall-through. An `if` has two alternatives even with a compound condition.
  A loop contributes a zero-iteration and a populated alternative. A comprehension
  contributes one continuation at the enclosing scope. Two successive simple loops give three structural
  paths, and two nested loops give four. Each reachable sequential region adds
  its alternatives beyond the first, and each loop doubles the count for its body.
  An iterable expression contributes its alternatives before that loop's choice.
  A `try` with ordinary `except` clauses counts its body and each handler as
  structural alternatives. A following statement is reachable if any of those
  clauses can fall through. The measure does not resolve exception types or
  infer which expressions can raise. A conditional expression outside a comprehension
  adds two alternatives, with any choices in its condition counted before those alternatives.
  Loop `else`, `try` with `else` or `finally`, and `except*`
  produce a function diagnostic.

### Python function and class profiles

Pass an absolute `repository_root`, a repository-relative path to a tracked Python file,
and a dotted `qualified_name`. Use names such as `Class.method` or `outer.inner` for
nested definitions. These examples use the otter-kr checkout as the target repository.

```json
[
  {
    "tool": "python_function_profile",
    "arguments": {
      "repository_root": "/absolute/path/to/otter-kr",
      "path": "src/otter_kr/review_packet.py",
      "qualified_name": "collect_review_packet"
    }
  },
  {
    "tool": "python_function_profiles",
    "arguments": {
      "repository_root": "/absolute/path/to/otter-kr",
      "targets": [
        {"path": "src/otter_kr/server.py", "qualified_name": "_run_operation"},
        {"path": "src/otter_kr/python_graph.py", "qualified_name": "build_python_import_graph"}
      ]
    }
  },
  {
    "tool": "python_class_profile",
    "arguments": {
      "repository_root": "/absolute/path/to/otter-kr",
      "path": "src/otter_kr/evidence_graph.py",
      "qualified_name": "EvidenceGraph",
      "limit": 4
    }
  }
]
```

- A function profile includes its source span, cyclomatic complexity, primitive density
  from parameter annotations, and structural measures for operands, operations, and paths.
  It also reports locations for explicit `if` predicates, comparisons, and attribute reads
  and writes in the function body. Each site list shows up to 16 entries, with a total
  count and a truncation flag. Comprehension sites include source spans, counts of
  generators and filters, and flags for conditional results and nested comprehensions.
  These observations describe the comprehension's internal structure alongside the
  enclosing operation and path counts.
  The additive `call_sites` stream reports each lexical call's source span, normalized callee
  expression, and supplied argument forms (`positional`, `starred`, `keyword`, `keyword_unpack`).
  Named keywords retain their names. Calls and arguments are listed by source position; this
  is not execution order or argument-to-parameter binding. Calls sharing a start position
  retain outer-before-inner traversal order. Calls in comprehensions are included as syntax;
  nested definitions and lambda bodies, decorators, defaults, and signature annotations are excluded.
  The stream retains at most 16 calls and 16 supplied arguments per call, with total counts
  and independent truncation flags. Normalized callee and argument expressions retain up to
  256 characters with `expression_truncated`; truncation may leave an incomplete expression.
  Expressions are normalized syntax, not original source text, and do not resolve target
  definitions, receiver types, or runtime dispatch. Function batches, class method profiles,
  and design snapshots include the same stream. Structural measurement contract `1` is unchanged.
  The additive `return_sites` stream reports explicit return statements in source order,
  retaining up to 16 sites with a total count and truncation flag. Each site has its statement
  span and a `value` expression using the same normalization and 256-character bound as calls.
  A bare return has `value = null`; `return None` retains the expression `None`. Functions
  without explicit returns have no return sites; no implicit fall-through site is invented.
  Nested definitions are excluded. Sites after an earlier return or inside `finally` remain
  lexical observations: the stream does not determine reachability, actual outcomes, runtime
  result types, async/generator semantics, or guard paths. All five profile/snapshot consumers
  retain this evidence, including captured committed source. Existing measurements are unchanged.
  The additive `annotation_sites` stream preserves the selected definition's explicit parameter
  and return annotations in source order. Each row has an annotation-expression span, normalized
  `expression`, and `expression_truncated`. Parameter rows have `kind = parameter`, `name`, and
  `parameter_kind` (`positional_only`, `positional_or_keyword`, `var_positional`, `keyword_only`,
  or `var_keyword`); return rows have `kind = return`. The combined stream retains at most
  16 sites with a full total and truncation flag, independently of other streams; expression
  text has the same 256-character bound. A return annotation can be omitted by that site limit.
  Unannotated definitions have an empty list; unannotated parameters get no inferred row.
  Explicit `self`/`cls` annotations are included. Local/nested annotations, type comments,
  and type-parameter declarations are excluded, though uses of their names remain syntax.
  Annotation expressions are never evaluated and names/aliases are not resolved. This does
  not establish effective runtime types, checker results, decorator effects, or enforcement.
  The existing density metric still uses its own parameter-only policy excluding `self`/`cls`;
  return annotations and clipped site counts do not change it. All five profile/snapshot
  consumers preserve these sites, including historical captures; measurement contract `1`
  and existing body/measurement semantics are unchanged.
  The additive `assignment_sites` stream preserves ordinary `=` assignment statements from
  the lexical body. Each site has its statement span, a normalized right-hand `value`, and
  `targets` containing `target_count`, `truncated`, and expression `items`. Retain up to 16
  source-ordered statements and 16 top-level targets per statement, with independent bounds;
  each target/value expression uses the existing 256-character bound and truncation flag.
  Chained targets stay in written order. Tuple/list unpacking remains one target expression;
  its components are not inferred bindings. Attribute and subscript targets remain syntax.
  Annotated assignments, augmented assignments, and walrus expressions are not separate sites
  in this admission. Nested definitions and lambda bodies are excluded; their whole expressions
  can still appear as assignment values. Conditional and unreachable ordinary statements remain
  lexical observations. No dataflow, resolved producer, object identity, evaluation order,
  reachability, or runtime mutation effect is inferred. All five profile/snapshot consumers
  preserve the stream, including historical captures, without changing existing measurements.
  The separate `annotated_assignment_sites` stream preserves body declarations such as
  `result: Token = build()`. Each row includes its statement span, normalized `target` and
  `annotation`, and optional initializer `value`. No written initializer is `value = null`;
  explicit `= None` retains an expression record. `simple_name` preserves the parser's bare-name
  target flag: parenthesized names, attributes, and subscripts are false. This is a syntactic
  distinction, not a design-quality judgment. Up to 16 source-ordered sites are retained with
  total/truncation; each target, annotation, and initializer has the independent 256-character
  expression bound. Ordinary assignments and signature annotations retain their separate policies.
  Nested definitions/classes are excluded. Body annotation expressions may also appear in lexical
  call/access evidence; that does not establish that they execute. No type resolution, enforcement,
  target evaluation, dataflow, or runtime write effect is inferred. A declaration without an
  initializer is not treated as an assignment of a value. All five consumers preserve the stream,
  including historical captures. Existing measurement and return-evidence meanings are unchanged.
- A batch accepts 1–16 targets, parses each selected file once, and returns one profile per
  target in request order. Check each profile's `match_status` for missing, ambiguous,
  or unavailable definitions.
- A class profile includes its source span and primitive density for annotations in the
  class body. It profiles direct methods in source order, with a default limit of 8
  and a maximum of 16. Each method includes up to 16 observed read or write sites
  for directly annotated fields accessed through the receiver's name. Check
  `methods_truncated` and each method's field-access truncation flag.
  Each method also has `receiver_attribute_accesses` for direct attribute reads, writes,
  augmented writes, and deletes through its first positional parameter's name, including
  attributes without class-body annotations. It retains up to 16 source-ordered sites with
  a total count and truncation flag independent of `field_accesses`. The legacy declared-field
  view keeps its existing read/write semantics, and annotation density still counts only
  class-body annotations. A receiver lookup may refer to a field, property, or method;
  the stream does not classify it or infer object identity, aliases, invariants, or ownership.
  Other objects, deeper attribute hops, nested definitions and lambda bodies are excluded.
  Recognized `staticmethod` and `builtins.staticmethod` methods are excluded; decorator aliases
  are not resolved. Class methods report syntax through their first receiver without asserting
  that it is an instance. Empty evidence does not establish that a class has no state.

A structural measure returns a diagnostic when its syntax rules cannot produce a count.
Other measurements in the same profile can still be available. These are per-definition measures:
adding distinct operand counts or structural path counts does not establish a whole-system total.
Compare consistent scopes, including affected existing code, extracted owners, and callers; a lower
count in the changed function may only show that machinery moved elsewhere. Primitive annotation
density is syntactic evidence, not proof of a developed design. Consumers assess the resulting
system across the virtues and choose a target design and small, working, tested steps toward it.
For a change review, use
`git_review_packet_files` with the changed paths, a history start timestamp
(`since_unix_time`), and a `limit` to get file-level context. Then use
`python_function_profiles` to inspect the changed definitions and follow their source
locations. Check the packet's history and dependency truncation flags when using that
context to support a finding.

## Evidence layer for refactoring skills

otter-kr is intended to provide citeable, deterministic evidence for
[otter-skills](https://github.com/tottinge/otter-skills) and other refactoring skills. It reports
facts such as locations, counts, relationships, and history; an LLM or human uses those facts to
make and validate design decisions. The MCP deliberately does not replace the reasoning,
representation, testing, or refactoring skills that consume its evidence.

The [refactoring situation catalog](docs/refactoring-catalog.md) maps the current
evidence operations to hypotheses and otter-skills hand-offs without turning
heuristics into automatic smell labels.

## Develop with uv

Install the pinned environment and run all checks:

```shell
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Generate the provider contract directly from the live MCP schemas when a client cannot use
runtime tool discovery:

```shell
uv run otter-kr-contract > /tmp/otter-kr-contract.json
```

This is generated output, not a second interface definition. Do not hand-edit a provider guide's
tool names or fields; consume this contract or connect the provider directly to the MCP server.
Provider projects may keep curated workflow examples as JSON tests and validate them with
`uv run otter-kr-contract --validate-examples provider-examples.json`; unknown tools, fields, and
missing required arguments then fail in CI.

Run the stdio server:

```shell
uv run otter-kr
```

An MCP client can launch it from any directory with an entry like this (replace the path):

```json
{
  "mcpServers": {
    "otter-kr": {
      "command": "uv",
      "args": [
        "--directory",
        "/absolute/path/to/otter-kr",
        "run",
        "otter-kr"
      ]
    }
  }
}
```

Prefer the operation-specific tools, such as `python_inventory`, `python_names`, and `git_history`.
Each typed tool names its required inputs directly: `python_names` requires `term`, while bounded
Git tools require `since_unix_time` and `limit`. The compatibility `research` router accepts the
same admitted operations and fields for older clients.

For `python.variable_cluster`, supply either `term` or `terms`; omitting both returns
`invalid_query` through either transport. An unadmitted operation name sent to `research`
returns `not_implemented` with the admitted names in `error.correction.valid_operations`.

## Design boundary

Repository analysis lives in framework-independent modules under `src/otter_kr`. The MCP server
only validates transport inputs and presents structured results. Language is explicit in each
report, leaving room for analyzers for other languages without changing the evidence contract.
