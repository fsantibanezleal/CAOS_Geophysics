# Bilingual executable-notebook requirements

Status: planned

The notebooks are a required teaching interface for all product methods,
processing stages and data contracts. Existing notebook files and static
structure checks do not prove the required content depth, fresh execution or
independent scientific review. The requirements below remain release gates.

| ID | statement | gate |
| --- | --- | --- |
| NB-001 | WHEN a product method, data contract, processing stage or declared package is added or changed, THE coverage index SHALL map every applicable teaching item to a corresponding English and Spanish notebook and SHALL identify omissions. | `scripts/check_notebooks.py` and `notebooks/coverage.json` |
| NB-002 | WHEN a method is taught, THE notebook SHALL call the canonical implementation on explicitly identified data, derive the governing equations, explain assumptions and failure limits, analyze parameter sensitivity, and provide a path for the learner's own compatible data. | `tools/notebooks/check_notebook_depth.py` and `docs/design/features/notebooks/content-depth.md` |
| NB-003 | WHEN a notebook suite is executed, THE runner SHALL use fresh kernels and pinned source/runtime identities, keep generated data and model outputs under the configured external task root, and preserve failures and canonical artifacts without writing into released data or model trees. | `scripts/run_notebooks.py` |
| NB-004 | IF any required notebook fails execution, source/pin verification, bilingual coverage, or its level-specific depth contract, THEN THE notebook release gate SHALL report the affected language, lesson and failed condition and SHALL NOT report the notebook set as complete. | `scripts/check_notebooks.py` and `tools/notebooks/check_notebook_depth.py` |
