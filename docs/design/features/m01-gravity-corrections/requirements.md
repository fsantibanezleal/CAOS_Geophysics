# M01 local gravity-corrections requirements

Status: local correction unit implemented and validated; full M01 method,
field eligibility, transforms, browser, online and release acceptance remain
open. Authorized by the approved product SDD and bounded 2026-10-03 scope.
Local synthetic controls do not establish field accuracy.

| ID | EARS requirement | Gate |
| --- | --- | --- |
| GPC-001 | WHEN corrections are applied, THE processor SHALL preserve original station values, identity, units, signs and deterministic input/output lineage without mutating the source dataset. | `tests/numerics/test_gravity_processing.py::test_station_correction_lineage` |
| GPC-002 | WHEN normal gravity is evaluated, THE processor SHALL use pinned Boule WGS84 and reproduce independent Somigliana and published-height controls within frozen precision. | `tests/numerics/test_gravity_processing.py::test_normal_gravity_oracles` |
| GPC-003 | WHEN land plate removal is requested, THE processor SHALL use pinned Harmonica with the declared density and sign convention and satisfy independent plate-formula parity. | `tests/numerics/test_gravity_processing.py::test_plate_formula_and_sign` |
| GPC-004 | IF a reference, elevation, plate or terrain correction is already applied, duplicated, changed or ambiguous, THEN THE processor SHALL reject the inconsistent replay. | `tests/numerics/test_gravity_processing.py::test_no_double_correction` |
| GPC-005 | IF units, datum, coordinates, calibration, finite values or station identity are invalid, THEN THE processor SHALL refuse with a field-specific contract error. | `tests/numerics/test_gravity_processing.py::test_invalid_contract` and `tests/numerics/test_gravity_processing.py::test_invalid_metadata` |
| GPC-006 | WHEN orthometric heights are supplied, THE processor SHALL require a named geoid undulation and propagate receiver, surface and common-geoid uncertainty. | `tests/numerics/test_gravity_processing.py::test_height_datum_and_uncertainty` |
| GPC-007 | WHERE terrain is included, THE processor SHALL accept only a traceable signed residual to the selected plate and reject total-effect, height-reference or density mismatches. | `tests/numerics/test_gravity_processing.py::test_terrain_semantics` |
| GPC-008 | WHEN QC identifies an outlier, THE processor SHALL retain its original coordinates and value, flag it, and SHALL NOT exclude or average it silently. | `tests/numerics/test_gravity_processing.py::test_qc_preserves_outliers` |
| GPC-009 | WHEN the local CLI exports or resumes results, THE workflow SHALL preserve deterministic hashes and engine/config identity and refuse overwrite or malformed metadata. | `tests/numerics/test_gravity_processing.py::test_cli_roundtrip` and `tests/numerics/test_gravity_processing.py::test_config_and_resume_metadata_rejection` |
| GPC-010 | THE bilingual gravity-corrections lesson SHALL state equations, assumptions, other-data guidance and the unresolved full-M01 verdict, with a theme-aware diagram. | `tests/numerics/test_gravity_processing.py::test_wiki_contract` |

The unit does not admit unresolved field sources or claim that a local
correction pass closes the parent M01 workflow.
