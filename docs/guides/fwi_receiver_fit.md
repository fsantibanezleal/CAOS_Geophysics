# Inspect terminal FWI receiver fit

Run the command against a complete local generation produced by the
[acoustic workflow](22_local_acoustic_fwi.md).

```powershell
python -B scripts/inspect_fwi_receiver_fit.py E:/_Datos/my-acoustic/result-01
python -B scripts/inspect_fwi_receiver_fit.py E:/_Datos/my-acoustic/result-01 --start-sample 200 --stop-sample 600
```

Use the scientific Python environment with NumPy installed. The command verifies
the complete generation before printing JSON to stdout. Sample intervals are
half-open and refer to the original time grid. Both schedules use the same
shots, receivers and interval. Each trace reports observed energy, residual
energy, relative MSE and mean signed observed-minus-predicted residual.
Fitted and withheld totals pool squared energies before division across all
shots. A zero-energy denominator produces `null` for relative MSE. The output
includes the manifest hash and does not replay physics or establish model truth.
