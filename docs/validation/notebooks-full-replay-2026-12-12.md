# Full bilingual notebook replay — 2026-12-12

## Scope

Executed the committed English and Spanish notebook trees from fresh kernels with the pinned notebook environment and hash-verified local data. The course contains 66 notebooks. Execution artifacts were kept outside the repository.

## Results

The full command completed 65 of 66 notebooks. The only failure was `notebooks/es/06-seismology/01-waveforms.ipynb`: one call to the pinned M08 filter subprocess exceeded its explicit 60-second timeout while processing the 6,000-sample, three-component STEAD-derived trace. The English mirror completed. No waveform code or data were changed in response.

The failed Spanish notebook was then independently executed in a fresh kernel with the same pinned inputs and the same 60-second child-process cap. It passed, including the notebook's committed-output comparison. Thus every notebook has fresh-kernel pass evidence across the full run plus the isolated replay, but there was one transient subprocess timeout in the single full-run invocation. This record does not claim one uninterrupted 66/66 run.

## Commands

Full course run:

```powershell
$env:GEOPHYSICS_LOCAL_DATA_ROOT = 'D:\_Datos\CAOS_Geophysics'
$env:CAOS_TEMP_ROOT = 'D:\_Temp\CAOS_Geophysics\notebooks-full-check-2026-12-12-c'
.venv-notebooks\Scripts\python.exe scripts\run_notebooks.py --check --keep-results --tmp $env:CAOS_TEMP_ROOT
```

Isolated replay of the sole timed-out notebook:

```powershell
$env:GEOPHYSICS_LOCAL_DATA_ROOT = 'D:\_Datos\CAOS_Geophysics'
$env:CAOS_TEMP_ROOT = 'D:\_Temp\CAOS_Geophysics\notebooks-waveform-isolated-2026-12-12'
.venv-notebooks\Scripts\python.exe scripts\run_notebooks.py --check --keep-results --tmp $env:CAOS_TEMP_ROOT --only notebooks/es/06-seismology/01-waveforms.ipynb
```

The full-run outputs are under `D:\_Temp\CAOS_Geophysics\notebooks-full-check-2026-12-12-c\run-notebooks-sxons5qj\results`; the isolated outputs are under `D:\_Temp\CAOS_Geophysics\notebooks-waveform-isolated-2026-12-12\run-notebooks-udmp77rd\results`. The data and temporary run directories are outside the repository.

## Acceptance boundary

`scripts/check_notebooks.py .` and `scripts/check_notebook_depth.py .` pass for the 66-notebook bilingual tree. This replay establishes notebook execution and committed-output reproducibility only. It does not close the broader R-016 educational-content, scientific, field-data, rendered-UI, or product-release criteria. The transient timeout remains disclosed as a runner reliability observation.
