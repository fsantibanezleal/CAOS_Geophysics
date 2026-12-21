# Reproducible FWI requirements

Status: planned

The candidate solver and replay evidence cover bounded synthetic cases. The
complete reproducible workflow, adversarial admission and release integration
remain open; these requirements are not release acceptance.

| ID | statement | gate |
| --- | --- | --- |
| FWI-001 | WHEN an FWI experiment is generated or resumed, THE pipeline SHALL bind the exact solver, writer, runtime, geometry, acquisition, source wavelet, objective, schedule, seed and input hashes into a receipt and SHALL refuse stale or mismatched inputs. | `scripts/check_artifacts.py` and `docs/design/features/fwi-reproducibility/combined-acceptance.md` |
| FWI-002 | WHEN a model is exported, THE serialized precision SHALL preserve the declared model values and independent forward replay SHALL recompute gathers, residuals, metrics and verdicts within the predeclared numerical tolerances. | `docs/design/features/fwi-reproducibility/combined-acceptance.md` and `tests/test_fwi_assembly.py` |
| FWI-003 | IF a run fails convergence, held-out criteria, replay, or resource admission, THEN THE pipeline SHALL retain its diagnostic evidence and SHALL NOT label the model recovered or eligible for release. | `scripts/check_artifacts.py` and `docs/design/features/fwi-reproducibility/findings.md` |
| FWI-004 | WHEN FWI evidence is used for a scientific claim, THE analysis SHALL distinguish synthetic recovery from field validation, report negative controls and unresolved geometries, and SHALL NOT infer field accuracy from synthetic replay. | `docs/design/features/fwi-reproducibility/combined-acceptance.md` |
