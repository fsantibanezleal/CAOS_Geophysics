# Dependency-ordered full M04 continuation tasks

This is an executable design task graph, not a method acceptance ledger.
The input/geometry foundation, bounded inverse, candidate selection/freeze,
sealed evaluation and local bundle export/import now have executable evidence
on the authored S2-A control. That control has a negative held-out result and
does not satisfy independent-acquisition, field, linked-view, hosted or full
M04 acceptance. No placeholder code is requested.
The product holds scientific definitions and implementation; private execution,
coordination and release records remain in management.

## Current implementation checkpoint: 2026-12-06

`run_magnetic_survey.py` exposes prepare, validate, calibrate, evaluate, verify,
export, import and local `view` projection. The retained solver-backed S2-A L2
bundle has been exported,
reopened from a separate write-once store, and imported through the actual local
CLI with the generation hash preserved. Its sealed outer result remains
negative. A fresh current-source 24-cell candidate matrix completed at product
commit `9205c6c`; nine of 16 candidates were eligible, and the frozen rule
selected `beta-1000-l2`. A development-only final refit converged to the exact
same model SHA-256 as the previously frozen model. Sparse candidates beyond
beta 0.01 mostly hit the unchanged wall cap. The already-consumed outer result
was not rescored. The current verifier rejects its old matrix because the
calibration source hash changed; exact same-model reuse and that boundary are
recorded in `validation.md`. This remains a negative synthetic generalization
result, not method acceptance. See the current-source evidence section there
for candidate scores, failure counts, hashes and fit times.

Still open: owner-supplied independent data controls and rights, sparse-selected
end-to-end bundle, interrupted-write/durability limits, exact nonlinear
total-field lane, independent field eligibility, typed hosted job integration,
linked result views, the full 13-method acceptance matrix, and product-level
release gates. These gaps keep the M04 method and the release unaccepted.

## Current implementation checkpoint : 2026-11-12

The source-bound sparse inner-surrogate path and sealed-fold IRLS driver are
implemented in `magnetic_optimizer_adapter.py` and `magnetic_calibration.py`.
Focused controls show the actual SimPEG frozen weights, objective, gradient,
Hessian and original quadratic operands agree; a two-parameter inner solve
converges through the registered M02 solver. On 2026-11-11, two S2-A
528-cell linear-TMI fold-0 diagnostics used a 600-second fit allowance and a
1024-phase ceiling, exceeding the bound M02 solver's reviewed 120-second and
512-phase policy. The prior-start run completed all eight epsilon stages, but
it is not method evidence. A second run began from a certified same-beta L2
solution and failed at epsilon `0.00625` with `zero_free_direction`; a repeat
under concurrent frontend-build load stopped at `wall_cap`. These over-budget
runs are retained only as diagnostics and do not pass a candidate fold.

A protocol-correct replay then used the certified same-fold, same-beta L2
initialization under the production 120-second fit deadline and 512-phase cap.
The L2 fit converged in 41.828 s. Sparse IRLS used its full 120.328 s allowance:
epsilon values 0.1, 0.05 and 0.025 converged, then epsilon 0.0125 stopped at
`wall_cap`. It used 12 conditioning phases and remained below the recorded
allocation ceiling. This is a valid resource-limit failure receipt, not a
candidate pass; see `validation.md` and the matching evidence summary.

The sparse-fold API requires a converged, certified same-beta L2 starting model.
The source-bound 16-candidate/three-fold S2-A matrix has now recorded all 24
beta/fold outcomes. Ten candidates completed every fold; six were excluded by
recorded `resource_cap`, `wall_cap`, or same-fold L2-start failures. Recomputed
pooled validation selection chose `beta-1000-l2`, score
`1038.2769621173156`. The final development-only refit then converged on the
216 presealed rows, with normalized projected KKT `8.173766766465541e-17`; its
model was frozen before outer evaluation. Exact artifact hashes and run details
are in `validation.md`.

The one-time sealed outer evaluation ran after the model freeze and was verified
without rescoring. On the 72 held-out S2-A linear-TMI rows, outer RMS was
`19.912051132289964 nT` and `phi_d=114189.05672493984`, versus development
RMS `1.2575176242136095 nT`. This is a severe synthetic held-out generalization
failure for the frozen model; no retuning or reselection followed it. T43's
matrix, selection, development refit, freeze and sealed evaluation stages are
implemented, but scientific acceptance remains open pending independent
acquisition and negative-regime controls. Resource upper-profile acceptance,
real field eligibility, local user-data bundle/re-import, hosted adapter,
linked UI/course gates and full method acceptance also remain open. S2-A is an
authored acquisition control, not provider field data. Earlier
120-second/512-phase failures remain historical records in `validation.md`; no
cap or scientific threshold was changed to obtain the selected fit.

## T41: source/protocol and geometry foundation

Requirements MI-401..404, MI-413.
Fully review these seven files, closed schemas and source semantics. Test-first
byte/token/depth/duplicate/descriptor/count attacks and physical eligibility.
Implement magnetic_survey_json.py and magnetic_survey.py only after that review.
Freeze geometry-only S2 fixture before any magnetic values; assert full inventory,
exact twelve units/fold memberships, buffer equality and ID/hash determinism.
Preserve P04 source/tests and all original private data.

Deliver owned source/tests/wiki explanations together, exact tested commit and
private real execution receipts. No engine needed for parsing/planning.
A metadata PASS is not numerical/field/upper-profile acceptance.

## T42: accepted core boundary and physical likelihood

Requirements MI-405..408.
Bind the reviewed M02 mathematical core's ACTUAL accepted source pin/export/
epoch/result stops/precision/budgets to algorithms section5. This is a mandatory
dependency amendment, not a request to reimplement its private gravity problem.
Current unbound null fields must reject before the engine.
Resolve both linear and nonlinear GN lanes explicitly; linear acceptance alone
cannot authorize exact-magnitude inversion.

Read-only verify existing runtime/source/native/transitive pins, no install.
Test-first real SimPEG component/J composition, independent Choclo unit-SI,
nonlinear direction/adjoint, Decimal80 tiny norms, full-covariance principal
whitening, regularization topology/units and independent BVLS controls.
Implement magnetic_inverse.py and magnetic_optimizer_adapter.py through the
accepted core; no fallback/copy/ignored failed convergence. Wiki documents actual
runtime/algorithm/limits in same scientific unit.

## T43: actual L2 and sparse calibration

Requirements MI-408..412.
The complete S2-A beta/penalty/fold candidate matrix, development selection,
final-development refit, immutable freeze and one-time sealed outer score are
recorded in `validation.md`. Do not rerun or tune against that outer partition.
Execute all frozen beta/penalty/fold candidates through accepted optimizer.
Add actual SimPEG Sparse unscaled weights, positive epsilon schedule, fixed beta,
true sparse objective and refreshed final certificate. Null/tiny near-zero,
lower/upper release and alternate starts must genuinely converge or fail.
Continue with independent acquisition and method-acceptance controls. Preserve
the actual predictions, residuals, metrics and receipts; do not represent this
single failed held-out synthetic generalization result as method acceptance.

## T44: independent acquisition, resolution and resource controls

Requirements MI-412..413.
Add magnetic generation only after geometry fixture sealed. Use Choclo independent
off-grid heterogeneous bodies and six frozen regimes, both scalar and vector
quantity lanes. Preserve remanent/wrong-field inability-to-discriminate outcomes,
sparse-worse-than-L2 comparisons, null and insufficient geometry.
Measure declared small/nominal/upper native controls only within separately
accepted containment authority. Maintain accepted M02 stop/cap thresholds.
Publish hash-bound scientific artifacts, no field truth/geological certainty.

## T45: remaining owner-data controls and durability

Requirements MI-414..415.
The bounded CLI and solver-backed S2-A L2 bundle export/import path are
implemented. Complete this task with independent owner-supplied control files,
negative/cap/non-success exit evidence, sparse-selected end-to-end bundle
coverage, interrupted Windows/local generation tests and honest filesystem
limit documentation. Ensure worked wiki commands use absolute paths and run the
same public CLI contract. No HTTP/default license/correction guesses. Follow
with the owner-scoped hosted persistence integration review. Off-host
restore/mail are not owner-tested-stage prerequisites under product SDD section8.

## T46: full field/user-data/API/view/course vertical

Requirements MI-416..419.
Coordinate only through management with existing API/auth/jobs/frontend owners.
Bind sourceID/configHash/result bundle to existing typed contracts and native
admission; no competing server/auth/ownership. Local and replay lanes remain
truthfully labelled until online contained execution passes.
Rights/quantity/time/height/datum/uncertainty/source-fullness must clear the real
field gate; record unresolved acquisitions and parent full-survey obligations.
Complete linked map/line/residual/chi volume/slices/sensitivity/resolution/history/
applicable spectrum, EN/ES course/wiki, theme/native-profile/user-data parameter
reactivity, pointer navigation, original-row display and export flows.

## T47: full convergence and integration

Requirement MI-420 and ALL preceding gates.
Enumerate each exact named test/result/hash independently, including failures,
not-run, ineligible and unresolved dependencies. Compare full accepted M04 scope
to source, tests, field matrix, user-data local/API, durability, UI/course and
online/native profile. A bounded forward or synthetic inverse pass does not
close method/product/deployment. Merge/release/host cutover remain the separate
MAIN-owned product workflow; this task creates no deploy authority.

## Required unresolved binding decisions, not implicit defaults

1. Actual accepted M02 generic source/export and precision/stopping mapping,
including nonlinear exact-magnitude GN support.
2. Existing provenance typed correction-parameter retrieval for admitted M03
processed values, not merely a parameter hash.
3. Existing hosted job/result ABI, durability/ownership/native admission and
resource feasibility. Local design does not choose new auth/endpoints.
4. Full provider field rights/acquisition/offline coverage and appropriately
reported predictive comparisons. No field acceptance from authored S2.


## 2026-11-11 preflight reuse follow-up

A validated source-bound metric object and its allocation proof are now reused
within each active-face direction instead of being rebuilt before the native
solve. Focused controls and the M04 current-source suite pass. The production
512-phase cap still refuses the first sparse fold after 87 accepted steps. A
separate process-local 1024-phase diagnostic reaches four complete epsilon
values and times out during the fifth at the unchanged 120-second limit. The
results and exact identities are recorded in
[`validation.md`](validation.md#2026-11-11-active-face-preflight-reuse-performance-diagnostic).
This is not a sparse-method pass; optimize the repeated active-face work under
the existing caps before starting the candidate matrix.

## 2026-11-12 certified no-op line-search stop

The original physical optimizer now catches only the native
`zero_free_direction` failure raised for a zero direction or a rounded
no-displacement line-search trial. It can terminate at the unchanged recorded
state only when the source-bound original-objective terminal proof passes. The
outer solve still checks exact equality with its final recorded state and
re-evaluates the objective. A refused certificate retains the native failure;
it does not become convergence. The previous same-beta production replay
failure is superseded for this one fold by the exact-commit replay in
[`validation.md`](validation.md#2026-11-12-source-exact-same-beta-sparse-fold).

At that checkpoint, the fold was still only one of the required candidate
folds. The continuation below records the later complete matrix, selection,
final development refit, freeze and one-time sealed evaluation. Independent
acquisition remains open, so no method, field, hosted or release claim follows
from this S2-A result.

The current continuation adds a resumable 16-candidate/three-fold runner at
`scripts/run_m04_candidate_matrix.py`. It persists one source-bound receipt per
beta/fold, reuses the one same-beta L2 fit for the paired sparse candidate,
scores only the sealed validation rows, and refuses to aggregate a candidate
with any failed fold. `fit_l2_final_refit` and `fit_sparse_final_refit` select
the presealed final development rows through partition index `-1`; they do not
read outer rows. The complete matrix, selected refit, immutable freeze and
one-time outer evaluation have now run; the result was poor on the sealed rows.
At this dated checkpoint, an accepted result bundle and independent acceptance
were still open. The solver-backed local L2 bundle round-trip was later executed
on 2026-12-05/06; independent acquisition and M04 acceptance remain open.
