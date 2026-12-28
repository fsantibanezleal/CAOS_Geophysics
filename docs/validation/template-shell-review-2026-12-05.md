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
| Single-origin policy | Pass | Source/build configuration keeps the approved single VPS origin; live legacy version is recorded separately below. |
| Canonical ML VPS response, 2026-12-05 | HTTPS root and `/data/v2/catalog.json` return 200; catalog version is `0.04.001` | The hostname still serves the legacy release. This is evidence that the replacement has not been deployed, not cutover acceptance. |
| Full frontend unit suite without external custody bindings | 457 passed, 29 skipped, 36 failed | Fail-closed requirements for retained joint/magnetic originals and actual API/browser custody receipts. Not a passing full-suite result. |
| Retained joint-fixture suite | 85 passed, 4 skipped, 1 timed out; maximum-size case passed in isolation | With one Vitest worker, all 24 matrix cases completed and the 624-candidate count passed; all four runtime profiles completed. The only timed-out case had retained its old 30 s limit; after raising it to 180 s, the maximum-size fixture passed alone (1 passed, 19 unrelated tests skipped). The late-header assertion also passed alone (28.34 s); the earlier four digest calls were not reproduced. Missing external evaluation/abort/M04 controls remain skipped. No single all-green invocation of this full suite is recorded, and none of these custody imports is scientific acceptance. |
| Shell 0.26.4 measured visual gate | Pass, 1,684 measured states, zero findings | 223 captures; report at `E:\_Datos\CAOS_Geophysics\validation\shell-gate-20261205-shell0264-final-r1\gate-report.json`. Manual capture review found a Focus context-width defect not caught by the gate's wrapper-level viewport measurement. |
| Focus interpretation viewport regression | Pass, 1 Playwright test | The actual evidence panel now occupies at least 80% of the viewport at 1440x1000. Production build passes with the targeted Focus-only override. |
| CPU2 terminal certificate current-source replay | Pass, 1 locked synthetic fold on 2026-12-05 | Independent sparse-weight, projected-KKT and strict-convexity assertions pass; JUnit and source hashes are recorded in [the replay report](cpu2-certificate-replay-2026-12-05.md). This is not full M02 acceptance. |
| Local velocity result contract | Pass, 21 Vitest tests | Added machine-readable requirements and per-requirement adversarial checks. The Playwright viewport/read-lifetime gate is defined but not rerun because the retained producer result generations are absent from the documented external data roots. |
| `check_sdd.py` | Fail | 47 feature requirement files still have no current-format rows; five feature folders lack `requirements.md`. The physical-worker-accounting rows and local velocity result rows now parse; worker accounting remains allow-listed and planned. |
| SDD convergence, release mode | Fail | The SDD digest is stale. Updating that digest alone exposed another stale evidence hash (`GravityDensityView.tsx`); the ledger needs source-bound reassessment, not hash substitution. |

The retained joint-survey inputs were exercised sequentially after the shell
run; the result above is not a pass. The two M04 selected-final/browser custody
controls remain unavailable at their recorded external paths; no substitute
data or receipt was generated.

Capture review identified that shell 0.26.4's `.caos-cw-context` 92ch cap also
constrained scientific figures in Focus. A product-local, Focus-only override
now releases figure width and keeps explanatory prose at the shell's
`--measure-text`. The targeted viewport-area regression passes. The shared shell
measurement and its general 0.26.4 defect remain separate from product visual
acceptance across every scientific case.

## Scientific and release boundary

The convergence ledger currently records 3 requirements passed, 15 unresolved,
and R-008 failed. R-008 covers the M01-M13 scientific acceptance matrix; a
13-row structural method list is not a solver validation. The approved CPU2
terminal certificate is implemented, and its focused current-source replay
passes. The November report records the original24 matrix, but its three JUnit
files and external archive manifest were absent from their recorded paths in
this review, so that larger matrix was not reverified here. Neither result
closes complete M02 or M01-M13 scientific acceptance. The frozen negative
M04/M12 evidence remain subject to their complete source-bound scientific gates. Public visitor
calculations, user-supplied data workflows, protected multi-account/project
operations, actual VPS capacity, TLS, rollback and exact deployed-artifact
identity remain independent acceptance requirements.

No release was staged or activated in this review. The canonical delivery
remains the existing ML VPS hostname; the current release and two rollback
releases must be preserved at cutover. No Pages deployment, SMTP service or
off-host backup is in scope.
