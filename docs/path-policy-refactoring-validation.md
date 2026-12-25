# Share repository-relative file admission

Baseline: `ed58049` on main. This is a behavior-preserving extraction of the identical
lexical file-path rule used by BoundedPathQuery.create, BoundedPairQuery.create and
ReviewPacketFilesOperationSpec.execute. Their direct execution callers and existing
admission tests were inspected before editing. No production bug fix or new-behavior
red test is claimed for this slice.

Before extraction, 36 characterization cases passed against the incumbent: 12 path
examples through each of the three boundaries. They distinguish empty/absolute paths,
backslashes and exact parent components from accepted ordinary names, ellipses, dot
components, repeated separators, surrounding whitespace, colon-containing paths and
embedded dots. Accepted spelling reaches the query/analyzer unchanged. These cases
record the existing lexical contract, not a universal filesystem containment policy.

The resulting _is_repository_relative_file_path function owns the four shared tests.
Each former predicate delegates to it; the duplicated algorithms are removed.
Collection iteration remains at the pair/list boundary. Missing paths, pair
identity, list count, caller-specific error messages and path-before-bounds ordering
retain their existing owners. CarrierGuardsQuery's normalization and FunctionTarget's
Python-file/canonical-spelling rules have distinct meanings and are unchanged.

This improves Unique and Coherent through one policy home, Simple and Brief by
removing three repeated primitive predicates, and Developed through a named admission
rule. Clear and Easy are review judgments: a lexical rule change now has one home.
The shared call is an added indirection serving the same existing responsibility.
A class is unnecessary here because no additional carried state or lifecycle needs
ownership. No broader path contract was silently tightened or normalized.

The focused registry/dispatch run passes 92 tests. The complete suite passes 616 tests
with `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -p no:cacheprovider`.
Ruff lint/format and git diff --check pass. Existing assertions required no changes.
Tests use prepared commands and a contained analyzer for the multi-file boundary;
this slice adds no repository filesystem access or subprocess activity to admission.

Scoped review covered all three former predicates, their direct callers, distinct
nearby path contracts, error wording and validation precedence. No further change is
proposed in this slice. No support server was started.

This validation record is the sole new path, intended for addition. Registry code and
its tests are the only other modified paths; no ignored/deleted or unrelated path is
included. The work remains on main and requires separate approval to commit or push.
