# M04 local CLI and bundle controls

The focused controls exercise the public CLI with an independently authored,
nonzero CSV, verify exact byte and value binding, and reject malformed CSV,
unresolved rights, oversized requests and invalid wall limits. Candidate and
final-refit failure exits are tested with substituted solver receipts. No
scientific inversion or field qualification is inferred from these controls.

The sparse-selected bundle fixture uses eight active cells and a zero physical
model. It tests candidate selection, typed history, actual forward consistency,
CLI import and view projection. Its candidate metrics are structural test data,
not measured inversion performance. No optimizer is run.

Local generation tests inject member and pointer fsync failures, a cross-volume
replacement error, and pointer/member corruption. The previous selected
generation remains readable after injected pre-replacement failures. These
controls do not simulate power loss or establish filesystem crash guarantees.
Unreferenced generations may remain after interruption. Actual Windows
filesystem and storage-controller durability require separate fault testing.

Run the focused controls with the pinned pipeline Python and single-thread
numerical settings, setting the pytest temporary directory to a new path under
`E:/_Temp`.

```text
python -B -m pytest -p no:cacheprovider tests/data/test_magnetic_survey_cli.py tests/data/test_magnetic_survey_bundle.py -k "owner_csv_rejection or invalid_wall_cap or sparse_selected_bundle or generation_failure_preserves or corrupt_generation_never or owner_unresolved_rights or calibration_failure_exit or independently_authored_owner_csv" --basetemp E:/_Temp/<new-run-directory>
```
