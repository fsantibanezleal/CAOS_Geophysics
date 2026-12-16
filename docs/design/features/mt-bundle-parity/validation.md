# Adversarial validation matrix

| requirement | adversarial check | gate |
| --- | --- | --- |
| MTB-001 | Construct one-ULP prediction differences with the exact residual from the stored prediction; require physical prediction and contract subtraction to pass without wider tolerances. | `tests/adversarial/test_mt_bundle_parity_sdd.py::test_adversarial_mt_bundle_parity_contract` |
| MTB-002 | Rehash prediction-only and residual-only scientific changes plus nonfinite/shape variants; require semantic verification to reject them after hashes are recomputed. | `tests/adversarial/test_mt_bundle_parity_sdd.py::test_adversarial_mt_bundle_parity_contract` |
| MTB-003 | Tamper ownership, uncertainty, declared units, canonical bytes or principal identity; require existing bundle constraints to remain effective. | `tests/adversarial/test_mt_bundle_parity_sdd.py::test_adversarial_mt_bundle_parity_contract` |
| MTB-004 | Remove the historical/private qualifier, claim local fixture runs prove the Linux host, or mark VPS admission as passed; require the evidence boundary check to fail. | `tests/adversarial/test_mt_host_receipt_boundary.py::test_adversarial_mt_host_receipt_boundary` |

## Historical independent verification receipt

# MT bundle parity verification

Windows Python 3.12.10, read-only existing pinned MT environment. No environment, original export, solver or canonical artifact was changed. Before the fix, the new one-ULP near-zero regression failed with the same `M06 predicted or residual array mismatch` as the actual Linux export. After the fix, the near-zero and existing full bundle controls pass (2 tests, 25.41 s). Rehashed prediction-plus-matching-residual corruption, residual-only corruption, nonfinite and wrong-shape variants reject; ownership, uncertainty and units controls are unchanged.

Full command: `.venv-online-mt-oct3/Scripts/python.exe -m pytest tests/api -o addopts= -q --tb=short`, using the explicit interpreter in the existing ingestion worktree and cwd this isolated parity tree. Result: **84 passed, 2 opt-in skips, 194.27 s**; upstream TestClient deprecation warning remains. The opt-in local benchmark and original privately downloaded field control are not silently counted as passes. Ruff and scoped whitespace checks pass.

## Historical independent actual-Linux controls

The prior independently reviewed record says the five original Linux ZIPs passed `app.bundle.verify_bundle` on Windows and records source/size/ZIP hashes in private host-admission evidence. Those ZIPs are absent from this checkout, so the historical receipt cannot be independently replayed here. Local fixture or bundle-parity tests do not substitute for those host controls. Keep VPS admission and deployment blocked on the current integrated host gate.

The prediction check still uses the existing `1e-7` relative and `1e-19` absolute allowance. The residual check still uses that allowance but verifies the actual contract `observed - exported_prediction`. The independently checked prediction prevents substituting a different physical response while the exact subtraction prevents platform cancellation from masquerading as corruption. The fix is a verifier correction, not an observational-noise tolerance or improved inversion efficacy claim.

This unit has not merged or deployed. The complete host gate remains failed on disk headroom and full product convergence remains open.
