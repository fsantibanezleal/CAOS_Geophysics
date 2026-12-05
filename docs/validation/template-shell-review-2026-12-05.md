# CAOS template and shell adoption review: 2026-12-05

## Scope and decision

This records the product-local review of CAOS_PRODUCT_TEMPLATE 0.15.017 and
CAOS App Shell 0.26.4 for the approved CAOS_Geophysics replacement. The product
continues to target one application origin on the ML VPS. GitHub Pages remains
withdrawn. This review does not authorize promotion, release activation, or
host cutover.

The shared template checkout reports 0.15.017 at `46b2abcbe79eddebf304498f9c3977413e84bbad`;
the shared shell checkout reports 0.26.4 at
`e26616e0e6deb85c10437b7adecb0071d4059a3a`. The product now pins shell 0.26.4
and installs executive schema 2.1.0. `.template-version` remains at 0.15.015
until the applicable adoption and release gates pass; the product does not
claim full template adoption or byte-for-byte template equivalence.

## Changes on the product branch

At review base `8f411d0`, the branch contains:

- The 0.26.4 shell pin and gate version, with updated package lock and the
  current `minimatch` security override.
- The decoded-source control-character guard, published-method notebook
  metadata checks, and SDD schema 2.1.0 handling, including explicit notes for
  unquantified causal weights.
- Regression coverage and a correction to malformed saved LaTeX escapes in
  the M13 learned-picking notebook.
- An SDD scanner correction so the ordinary token `SHA-256` is not treated as
  a detached requirement ID.

The source, tests and SDD changes are committed and pushed on
`task/geophysics-client-first-completion`; PR #151 remains draft.

## Validation evidence

| Check | Result | Boundary |
|---|---|---|
| Notebook structure | Pass, 66 notebooks | EN/ES mirrors, metadata, order, annotations and saved outputs. |
| Content standards | Pass | No forbidden control characters, em dashes or emoji in tracked content. |
| Focused adoption/readability tests | Pass, 9 tests | Notebook source and template schema regressions. |
| Focused shell contract test | Pass, 6 tests | Exact installed shell metadata and route contract. |
| SDD token regression | Pass, 2 tests | `SHA-256` exclusion and requirement-ID detection. |
| Dependency audit | Pass, 0 vulnerabilities | `npm audit --audit-level=low`. |
| Production build | Pass | This is build evidence only. |
| Method matrix | Pass, 13/13 declarations | The checker reports `scientific_acceptance=false`. |
| Documentation matrix | Pass | 13 method chapters and 66 bilingual notebooks are structurally linked; this is not a scientific review. |
| Single-origin policy | Pass | Source/build configuration only; no live release verification. |
| Full frontend unit suite without external custody bindings | 457 passed, 29 skipped, 36 failed | Failures are fail-closed requirements for retained joint/magnetic originals and actual API/browser custody receipts. This invocation is not a passing full-suite result. |
| `check_sdd.py` | Fail | 49 feature files have no current-format requirement rows; 15 physical-worker-accounting IDs remain outside rows; five feature folders lack `requirements.md`. |
| SDD convergence, release mode | Fail | The SDD digest is stale. Updating that digest alone exposed another stale evidence hash (`GravityDensityView.tsx`); the ledger needs source-bound reassessment, not hash substitution. |

The retained joint-survey inputs are available under the external validation
workspace and the repository fixture-binding runner was prepared, but the first
attempt overlapped the shell capture run. Its performance evidence is therefore
discarded and must be rerun sequentially after the shell run. The two M04
selected-final/browser custody controls are still unavailable at their recorded
external paths; no substitute data or receipt was generated.

The CAOS shell 0.26.4 visual run is in progress. Its captures must be reviewed
and its final report recorded here before this adoption can pass. Product visual
acceptance across each scientific case remains separate from the shared-shell
gate.

## Scientific and release boundary

The convergence ledger currently records 3 requirements passed, 15 unresolved,
and R-008 failed. R-008 covers the M01-M13 scientific acceptance matrix; a
13-row structural method list is not a solver validation. The approved CPU2
terminal-certificate implementation and the frozen negative M04/M12 evidence
remain subject to their complete source-bound scientific gates. Public visitor
calculations, user-supplied data workflows, protected multi-account/project
operations, actual VPS capacity, TLS, rollback and exact deployed-artifact
identity remain independent acceptance requirements.

No release was staged or activated in this review. The canonical delivery
remains the existing ML VPS hostname; the current release and two rollback
releases must be preserved at cutover. No Pages deployment, SMTP service or
off-host backup is in scope.
