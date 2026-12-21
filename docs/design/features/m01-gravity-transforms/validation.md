# M01 gravity-transforms adversarial validation

These checks attack provenance, physical eligibility, leakage, resource bounds,
interpretation and export behavior. Their authored controls do not represent a
field survey or establish geological truth.

| requirement | adversarial check | gate |
| --- | --- | --- |
| GTR-001 | Changed a corrected observation after its receipt was formed and required lineage admission to refuse. | `tests/numerics/test_gravity_transforms.py::test_adversarial_GTR_001_changed_observation_breaks_receipt` |
| GTR-002 | Added an unreviewed receipt field and required exact-schema rejection. | `tests/numerics/test_gravity_transforms.py::test_adversarial_GTR_002_unknown_receipt_field_is_not_ignored` |
| GTR-003 | Changed the declared gravity component sign and required physical-contract refusal. | `tests/numerics/test_gravity_transforms.py::test_adversarial_GTR_003_wrong_physical_component_refuses` |
| GTR-004 | Perturbed only sealed outer values and checked selected parameters, model and grids stayed identical while holdout error changed. | `tests/numerics/test_gravity_transforms.py::test_adversarial_GTR_004_outer_values_cannot_change_selected_model` |
| GTR-005 | Removed a coordinate from a masked station and required refusal rather than invented geometry. | `tests/numerics/test_gravity_transforms.py::test_adversarial_GTR_005_masked_station_cannot_supply_invented_coordinate` |
| GTR-006 | Requested a 0.1 m grid spacing and required bounded-resource refusal. | `tests/numerics/test_gravity_transforms.py::test_adversarial_GTR_006_unbounded_grid_spacing_refuses` |
| GTR-007 | Inspected all retained controls for non-density interpretation and false field/method acceptance claims. | `tests/numerics/test_gravity_transforms.py::test_adversarial_GTR_007_equivalent_coefficients_do_not_claim_density` |
| GTR-008 | Reused a completed bundle destination and required overwrite refusal. | `tests/numerics/test_gravity_transforms.py::test_adversarial_GTR_008_bundle_overwrite_refuses` |
| GTR-009 | Checked the theory lesson's training/holdout limits and the SVG title and declared view bounds. | `tests/numerics/test_gravity_transforms.py::test_adversarial_GTR_009_diagram_has_bounded_explanatory_content` |

## Remaining M01 scope

The local transform evidence is synthetic and retains field gates as open.
Field-source eligibility, datum/reference reconciliation, deployment and
project/worker/browser integration remain governed by `convergence.md`.

## Current-source replay: 2026-12-12

The full `tests/numerics/test_gravity_transforms.py` suite ran under
`.venv-pipeline` CPython 3.12.10 on Windows x64 with OMP, OpenBLAS, MKL and
NumExpr each limited to one thread: 55 passed, zero failed, zero skipped. This
includes all nine new adversarial gates, independent-prism comparisons,
training-only selection/holdout controls, covariance and mask checks, CLI
limits, output bundles and theory/SVG evidence. Ruff and `git diff --check`
pass for the changed sources.

During adversarial fixture review, `g_z_downward` was found to be the supported
component rather than a valid negative case; the check was corrected to use
unsupported `gravity_magnitude` and then passed. No production algorithm or
acceptance threshold changed. Repository `check_sdd.py` now has no findings for
this feature, but still reports 39 other feature files without structured
requirement rows.
