# Frenchman Flat source and preprocessing replay

**Run date:** 2026-12-13  
**Product source revision:** `1b20ee760e2624660935906eade7dd64d7a860cb`  
**Data location:** external `GEOPHYSICS_LOCAL_DATA_ROOT`; raw bytes are not in Git.

## Pinned input

The source allowlist identifies the USGS Frenchman Flat ground magnetic file at [`FF_Mag_858_lines.xyz`](https://pubs.usgs.gov/of/2014/1187/downloads/FF_Mag_858_lines.xyz), part of [USGS Open-File Report 2014-1187](https://doi.org/10.3133/ofr20141187). The endpoint returned HTTP 200 and `Content-Length: 161769397` during this review. The acquisition command found the existing external object and verified it; it did not create a duplicate download.

| Check | Result |
| --- | --- |
| Raw bytes | 161,769,397 |
| Raw SHA-256 | `637379fb0dbcdc51a2e93de0d4d6b3684c148069d9d2f00834f9a092961f25e6` |
| Acquisition receipt | `data/raw/acquisition/usgs-frenchman-flat-ground-magnetic.json` under the external data root; status `hash-verified` |
| Normalized rows | 622,185; original row order and every source column retained |
| Normalized CSV | 118,396,443 bytes; SHA-256 `2a2472ec7289d51b310f99a7b1009a7f018219e356d3c03d0b8b9696a693e436` |
| Rebuilt external QC receipt SHA-256 | `7ca3aae6529dbe755827ea54ff2fdbd6e8b911c5225f7b611c80265ea1e9ec82` |
| Committed derived bundle | 29 profiles; its raw and normalized hashes match the external rebuild |

## Reproduction performed

With the product's `.venv-pipeline` and `GEOPHYSICS_LOCAL_DATA_ROOT` set to the external data root, ran:

```powershell
./.venv-pipeline/Scripts/python.exe data-pipeline/acquire.py `
  --source-id usgs-frenchman-flat-ground-magnetic `
  --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT
./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_frenchman_flat.py `
  --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT
./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_frenchman_profiles.py `
  --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT `
  --input "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/derived/usgs-frenchman-flat-2014-1187/observations.csv" `
  --qc-manifest "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/derived/usgs-frenchman-flat-2014-1187/qc-manifest.json" `
  --output-dir data/derived/field/frenchman-flat --replace
```

The regenerated profile payloads match their committed bundle. The only working-tree changes from the profile rebuild were line-ending-normalized manifest and overview files; these were returned to their committed bytes because their parsed content and hashes were unchanged.

Focused current-source validation passed: `tests/data/test_magnetic_frenchman_flat.py`, `tests/data/test_magnetic_frenchman_profiles.py`, and `tests/adversarial/test_frenchman_profiles.py` — **13 passed, 0 failed, 0 skipped**.

## Scientific limits

The parser records 177,420 disagreements between individual row dates and enclosing source date-section markers without choosing one as correct. It retains provider missing markers, zero total-field sentinels, original channels and source indices. Channel closure (`Mag_nT - BaseMag_nT - Diurnal_nT`) is a file-consistency diagnostic, not measurement uncertainty.

This replay establishes source identity and preprocessing reproducibility only. The report identifies high noise, normal and reversed magnetized units, and nonunique shallow source locations; per-reading uncertainty is unavailable. Therefore an induced-susceptibility-only M04 inversion remains **not qualified**. The 2D profile contact scan is an experimental candidate method and does not establish PDEPTH parity, sheet-model equivalence, or geology. Charleston processing, independently assessed field accuracy, and full M03/M04 case acceptance remain open in [issue #178](https://github.com/fsantibanezleal/CAOS_Geophysics/issues/178).
