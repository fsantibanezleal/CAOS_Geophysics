# Prospective L2 gates, controls and evidence policy

Status: implementation and local testing exist; full M02/product acceptance is
open. The frozen thresholds and control designs below remain requirements.
They are not evidence that every gate passed. The current-source focused CPU
replay passed 183 tests (0 failures/errors/skips, 106.800 seconds); its external
JUnit SHA-256 is `78726d2315e9e5aaee359c9392e0384e2419d2842acf0cd06c652eb3db1978a6`.
The approved CPU2 terminal certificate now also passes a current-source,
independently reconstructed replay on the frozen candidate-6/fold-2 control;
see [the focused certificate record](../../../validation/cpu2-terminal-certificate-candidate6-fold2-2026-11-13.md).
The same independent check now passes on all six folds for beta candidates 5
and 6; see [the six-fold replay record](../../../validation/cpu2-candidate5-6-frozen-folds-2026-11-13.md).
The first complete current-source original24 calibration and held-out evaluation
passed for synthetic family 0 / condition 0. The remaining 23 cases then passed
the current-source CPU2 original24 matrix run; see the [complete matrix report](../../../validation/cpu2-original24-calibration-matrix-2026-11-13.md)
and the [single-case receipt](../../../validation/cpu2-family0-condition0-calibration-2026-11-13.md).
All 24 synthetic calibration controls now select and independently evaluate a
frozen result. The matrix is local software/synthetic evidence only; the broader
M02, field, API, browser, host and release gates remain open.
The retained 24-condition ordinary-L2 report is source-bound to commit
`64372916d2853db13b8b7595570bce4f31eba2f2` and must not be presented as a pass
for later source bytes. See [requirements](requirements.md) for the release
boundary.

## Frozen proposed tolerances and meanings

Existing accepted forward policy stays unchanged: Geoana versus Choclo rtol1e-7 /
atol1e-10 mGal; prediction/Jrho/state/units rtol1e-10 / atol1e-12 mGal; adjoint
relative1e-10; directional physical derivative relative1e-6; volume quadrature
relative1e-5, far-field relative1e-3. Mesh local fidelity1e-10 is separately
geometric metadata admission, NOT a prediction threshold. No modification of
accepted forward source, fixtures, scientific source gates or failed receipts.

New objective/gradient/Hessian-vector controls relative1e-6 over steps
1e-2,1e-3,1e-4 in normalized density directions; require at least two adjacent
steps meeting the gate, retain every step/error. Unhalved objective and model
volume/pairwise-stencil identity rtol1e-10 / atol1e-12 on tiny well-scaled controls.
Choclo finite-difference physical J factor .001 is independently checked.

Covariance precision/quadratic/Cholesky-versus-symmetric-root identities
rtol1e-10 / atol1e-12 on frozen condition<=1e4 controls. At the full admissible
condition<=1e8 envelope require normalized ||W C W.T-I||_inf <=1e-7 and
relative quadratic-versus-Cholesky <=1e-7, preserving original C and every
failure. These are distinct named conditioning gates, not dynamically widened
tolerances after failures. Covariance symmetry/row/unit/source bindings are exact;
eigenvalue sign/conditioning failure rejects without nugget/diagonal fallback.

Independent tiny bounded optimum: rho and predictions normalized errors <=1e-5
under the design's normalized KKT<=1e-5, plus bounds feasibility. BVLS half factor
and direct Choclo/pairwise R independently audited. Native termination alone
does not pass the optimizer gate. Tests include ill-conditioned/underdetermined
cases as literal diagnostics, not demand geological-model equality for all cases.

Trace decrease: allowed roundoff <=1e-12*max(1,abs(previous phi_engine)), measured
on the SAME fixed objective. Stop criteria are exactly design's normalized KKT,
three accepted relative changes, absolute-stationary exception, CG/LS/iteration/
wall caps. No success on returned vector, low WRMS, early line-search failure,
retuned beta, zero-jitter start or stale terminal model. Deadlines are cooperative,
not a hard preemption guarantee. Native source defaults are not our stop policy.

## Requirement-to-gate matrix

| Requirement | Named prospective control | Positive, negative and independent proof |
| --- | --- | --- |
| GL-001 | test_metadata_first_exact_contract | Real 5000-cell/2049-row arrays and oversized covariance reject with finite scans/copies/digests/count/engine denied; exact ndarray/native keys/scalar hooks reject before equality |
| GL-002 | test_source_frame_sign_and_processing | Upward-mGal/metre/kg/m3 accepted; wrong sign/unit, absent datum/correction and raw-absolute input reject; external raw declaration not false byte verification |
| GL-003 | test_masks_missingness_duplicates_and_order | Compact observations never masked/outer zero values; exclusions/reasons/permutation roundtrip; duplicate IDs/XYZ and unknown geometry reject without invented heights |
| GL-004 | test_real_engine_forward_and_geometry_identity | Genuine official fit engine observed; compare G/1000 to accepted forward J and independent Choclo; actual x-fast nodes/bounds/centres/volumes; width2/3 rejects including inactive, width4/decimal admits |
| GL-005 | test_covariance_whitening_hessian_and_marginals | Non-diagonal SPD and diagonal equivalence, off-diagonal Hessian-vector; nonsymmetric/indefinite/ill-conditioned/wrong squared-unit rejects; lower-triangular misfit Hessian mismatch retained as expected negative |
| GL-006 | test_objective_regularization_and_physical_derivatives | Independent nonuniform signed pairwise active-face R, constant/gradient reference and air gaps; objective factor2, physical gradient .001/Hessian .000001, explicit beta_engine=nfit*beta |
| GL-007 | test_bounded_l2_independent_bvls_and_kkt | Positive/negative/zero/reference starts; active bounds; independent Choclo G/pairwise R BVLS; infeasible/infinite/swap bounds reject; no production fallback |
| GL-008 | test_frozen_geometry_blocks_groups_buffers | Seed104729/group union/hash/ceil fifth/cyclic folds; buffers exclude near rows; order invariance; all-one group/infeasible mask/collinearity/oversized block indices reject |
| GL-009 | test_exact_candidates_scores_failures_and_refit | Eight candidates x3 real fits; no fold omission, tie chooses stronger beta, at least2 eligible; selected refit failure cannot choose another beta |
| GL-010 | test_sealed_outer_and_inner_value_leakage | Outer values/SD/truth absent from calibration; poison/permute outer leaves fit hashes; own-fold validation changes only score; evaluate forbids optimizer and recomputes model binding |
| GL-011 | test_pinned_stopping_null_and_terminal_state | Current cg_* names, fixed beta/alpha, actual official search/LS observed; stationary null beforeCG, nonstationary zero-free stall, cap/failedLS/nonfinite retained; terminal trace exact |
| GL-012 | test_rank_coverage_nullspace_and_nonclaims | Rank<a allowed with warning, rank0 rejection, fit-only physical sensitivity; separated depth/density near-null pair, regularized vs data uniqueness distinction, no field truth/posterior |
| GL-013 | test_native_result_identity_and_tamper | Exact keys/dtypes/None/private immutable arrays; source/model/units/masks/candidates/row/hash/trace tamper rejects; residual identity against independent validated stored prediction |
| GL-014 | test_preflight_caps_and_measured_local_envelope | Above-cap/projection rejects before allocation; serial CPU/thread/covariance/history limits; actual measured workflow plus wall failure retained, no host/GPU claim |
| GL-015 | test_no_io_hooks_runtime_or_legacy_mutation | File/network/subprocess writes denied after imports; no user callbacks/importpaths; loaded official version checks; external eight+existing20 hashes; accepted legacy/artifact bytes unchanged |
| GL-016 | test_complete_locked_l2_control_matrix | All 24 prospective source-disjoint ordinary controls including poor/null/model-sensitive outcomes; no erased errors/replaced seeds; prospective synthetic positives separate from field |
| GL-017 | test_candidate6_fold2_stationary_certificate | Exact stationary terminal state and weights, independent projected-KKT and strict-convexity proof; all six-fold candidate controls and full matrix remain separately required |

Full test paths are in requirements; the named functions now exist. The focused
183-test receipt covers the admission, ordinary solver, metric/resource and
selection controls. The separately reported 24-condition L2 replay is valid
only for the source revision named above. Some controls require retained
external evidence and are not included in those receipts. Small private
partition-solve tests do not establish public survey eligibility.

## Frozen small and ordinary authored control specifications

Tiny objective/bounds controls: nonuniform hx=(40,70), hy=(30,50,90), hz=(60,110),
origin(-140,-180,-260), sparse active full indices(0,2,3,7,11), rho
(400,-600,900,-300,1200) kg/m3; same four off-axis receivers as accepted prism
control. SD .01 mGal; correlated C=.0001*((.8 I)+.2 ones), explicit fixed background
(.002,-.003,0,.001) mGal. Bounds all[-1500,1500], start all0, reference
(10,-20,30,-40,50), density scale1000, lengths(80,90,70)m, beta candidates exactly
as contract. Separate tighter bounds[-250,250] exercise feasible active optimum.
These are small mathematical oracles, not heldout survey-quality cases.

Prospective external ordinary matrix: six families x four conditions = **24 L2
outcomes**, each retaining eight candidates x three folds plus selected refit when
eligible. No IRLS outcome count or claim that this replaces parent's future48/96.
Mesh fixed4x4x3, each width100m, origin(-200,-200,-300), all48cells active;
start/reference0, bounds[-1500,1500], density scale1000, lengths(100,100,100)m.
Receivers12x12: x/y=-550+100*i (i=0..11), z100; xfast station index i+12*j.
Partition group ID `line:j`; station ID `station:i:j`; block origin(-600,-600),
size(100,100), buffer25m, split seed104729. These geometry choices are authored
development controls, not a measured field correlation/CRS policy.

Continuous source prisms below are independent Choclo inputs, not inversion
cell vectors or saved production G. Bounds west,east,south,north,bottom,top;
densities kg/m3. Exact volume intersections produce volume-averaged synthetic
density truth only for separate evaluation, never a solver input.

| Family index | Prisms / physical purpose |
| --- | --- |
| 0 | (-85,45,-75,35,-135,-45), +450: off-grid off-axis compact positive |
| 1 | (-135,-25,-95,65,-155,-55), +400; (35,135,-45,105,-205,-95), -300: signed bipolar |
| 2 | (-155,165,-145,145,-220,-60), +125: diffuse body, no sparsity advantage claimed |
| 3 | (-175,185,-165,155,-285,-185), +300: deep broad body / weak depth information |
| 4 | No sources: exact null anomaly; separate noisy null and zero-gradient controls |
| 5 | (-125,-15,-125,-15,-105,-35), +250; (15,125,15,125,-275,-165), +500: two depth scales / model sensitivity |

Conditions: 0 credible diagonal noise SD=.005mGal; 1 correlated Gaussian noise
Cij=.005^2*(.8deltaij+.2 exp(-horizontal_distance/120m)); 2 same diagonal noise
with excluded index%7==0 and reason `control_gap`; 3 same diagonal noise plus
unmodelled background .00002*x mGal/m and +.05mGal at indices%29==0.
Background supplied to solver is zero with explicit synthetic convention. Condition3
is model/noise mismatch with all retained residuals, not silently cleaned or fitted.

Noise seeds: PCG64 seed=700001+100*family_index+condition_index for this locked
evaluation matrix; disjoint development controls use the same six explicitly
documented families but source bounds translated(+17,+13,0)m and seeds900001+100*f+c,
never reuse evaluation noise/values to choose the beta grid, prior or stops.
Generator version NumPy2.2.6, exact source specification and measured generated
array hashes must be recorded at first approved execution. No fixture/model/raw
array is generated by this docs task. PCG64 draws full source noise BEFORE masks/
splits so omitted data cannot change the remaining realization. Full covariance
generation via Cholesky uses declared C; calibration receives principal dev C.

Quality gates for conditions0/1 nominal families0/1: prospective outer WRMS<=2
and volume-weighted model RMSE ratio<1 versus zero/reference. Publish each score
and identity even if failing. No universal density-quality pass for diffuse/deep/
two-depth/null or mismatch family. Non-aligned source geometry prevents same-G
inverse crime; synthetic truth remains coarse volume-average, not field truth.
All 24 outcomes, rejected/nonconverged fits and prior/rank/mesh warnings count.
Independent numerical quadrature4/8/16 at separated receivers, sign/mass/far-field
and near-null/depth alternatives supplement separate prism implementations.

External geometry alternatives (diagnostics, not model selection): same source
observations under mesh8x8x6 widths50 and widened6x6x4 widths100 origin(-300,-300,-400),
same physical priors/bounds/lengths, chosen before opening sealed data. Report
prediction changes in original SD units, flag >.25SD, and retain model change;
do not replace frozen primary48-cell result with the nicer alternative. These
geometry counts fit the inherited4096cap but are not evidence of local resources.

## Resource/source/nonclaim gates and later execution receipt

Proposed resource measurements after code authority: small/nominal/combined-cap,
20 nominal repeat workflows for p95 and estimator check, observed peak RSS<=2GiB,
nominal p95 peak<=70%of2GiB, complete calibration<=1800s and per solve<=120s with
literal cooperative overrun reporting. No file scratch, native staging or package
install. CPU/device/threads/baseRSS/workspace/trace/elapsed receipts must be actual.
Failure preserves caps/thresholds and may require a separately reviewed scale
amendment; cannot silently alter geometry or loosen numerical stops.

External source audit reads trusted installed distributions ONLY, never request
paths; combine existing20pins with new8, avoiding duplicate-file double counting.
New source files require genuine SHA/version receipts at code acceptance. Current
inspection proves eight source bytes equal official tag, NOT inverse execution.
Private FWI137backup/candidates/historical forward receipts and canonical hashes
remain untouched. Existing full artifact guard/source gates are not weakened.

Full field admission remains blocked by current Bartlett datum/errors/lineage;
conditional Gaussian assumptions or field source_kind NEVER emit field_eligible.
Output truth/model accuracy absent for field/upload. Broader M02 IRLS, source/M01
normalization, uncertainty refits, bundle/export, shared API/UI/wiki, GPU/host and
full-method gates remain backlog. Local inverse convergence is not their proxy.

For every source-bound replay, each receipt must record exact input/spec/array,
plan/prior/policy/module/test/runtime/source SHA, command, seed/fold/row counts,
actual official engine calls, every candidate/model/state/score and all negatives.
Main independently replays exact-source objective/physical output/selection and
ownership seams before merge. Historical source/tests/receipts never relabelled.

## Historical docs-only checks (2026-10-03)

This section records the planning-time review boundary only. It does not describe
the current implementation or validation state. Its historical static-check
results below are not current-source product acceptance.

### Executed documentation/source checks, 2026-10-03

At 11:40 UTC the existing trusted Windows CPython3.12.10 interpreter ran with
PYTHONDONTWRITEBYTECODE=1. This is documentation/source review, NOT inverse
execution or implementation acceptance. No package creation/update/import or
scientific source change occurred in the source-byte audit.

| Command or read-only check | Actual result |
| --- | --- |
| `& $ExistingPipelinePython scripts/check_content_standards.py` | PASS, tracked packet included |
| `& $ExistingPipelinePython scripts/check_template_residue.py` | PASS, 860 tracked files |
| `& $ExistingPipelinePython scripts/check_ci_budget.py` | PASS |
| `& $ExistingPipelinePython scripts/check_sdd_convergence.py` | Structurally valid; 1 fail, 18 unresolved, 0 pass; NOT release acceptance |
| `& $ExistingPipelinePython scripts/check_artifacts.py` | PASS, unchanged 20 truths / 120 experiments / 348 methods, SHA/size verified; NOT L2 evidence |
| Existing CI base-integrity rules, read-only tracked paths and literal path grep | PASS; no machine-path leak, tracked environment/native/heavy/raw blobs |
| Strict JSON, scoped index, relative links, prospective gate absence | Historical docs-only check: seven docs and gates absent at that time; superseded by the implementation and receipts above |
| Stdlib hashes/metadata against source receipt and prior runtime manifest | All18 protected repository hashes, accepted forward test and 28 distinct installed source pins unchanged; seven versions match |
| Private original backup tracking/ignore/presence check | Zero tracked paths, present and ignored; no backup digest recomputation or modifications |
| `git diff --cached --check` | PASS |

The eight previously retrieved official files remain byte-bound to their recorded
installed counterparts. This final source audit rechecks 20 inherited plus eight
new installed pins, not a new remote retrieval or a full environment certificate.
The complete packet and counts above remain historical. Current method gaps,
source-bound IRLS failures, user-data integration, field eligibility, and hosted
acceptance are tracked separately and are not closed by ordinary-L2 tests.
