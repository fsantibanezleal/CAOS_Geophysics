# M06 independent measured EDI intake

The bounded intake on 2026-12-17 screened six original measured transfer functions from two surveys independent of AusLAMP NSW C15 and Clear Lake cl061. **None is admitted to the isotropic layered inverse.** This is not a census of either survey, and it does not establish that the subsurface is three dimensional. The frozen implementation stopped at frame prerequisites before a valid complex WRMS or phase tensor comparison could be made.

## Source and rights

- Adelaide University (2012), [Paralana Broadband and Long Period MT Survey](https://ausmt.auscope.org.au/surveys/paralana-2012), [DOI](https://doi.org/10.4225/41/5a618c3ae30ab), CC BY 4.0. The first three station IDs were selected before inspecting numeric blocks. Each AusMT station record is hash pinned and links the original EDI digest and license.
- Peacock and Denton (2019), [USGS Mountain Pass MT data](https://doi.org/10.5066/P9JNPLPJ), [ScienceBase archive](https://www.sciencebase.gov/catalog/item/5b4008bfe4b060350a10c69e?format=json). USGS station records identify public-domain data, including [mp109](https://data.usgs.gov/datacatalog/data/USGS%3A5c818b3ae4b0938824476593) and [mp346](https://data.usgs.gov/datacatalog/data/USGS%3A5c81b10be4b09388244766c5). Three stations were selected from the public station catalogue; the original ZIP and selected members are separately pinned.

Exact URLs, filenames, byte counts and SHA-256 values are in [the intake manifest](../../data-pipeline/mt_field_intake_sources.json). The EDI originals, provider snapshots and archive remain in external working storage. No raw data or fitted model is distributed here.

| Station | Frequencies | Frozen frame result | Declared ZROT (degrees) |
| --- | ---: | --- | --- |
| PLB01 | 24 | EX dipole has zero length | 15 |
| PLB02 | 31 | EX dipole has zero length | 15 |
| PLB03 | 31 | EX dipole has zero length | 15 |
| mp107 | 60 | Measurement IDs not present or unique | 5, 348 |
| mp109 | 60 | Measurement IDs not present or unique | 5, 348 |
| mp346 | 47 | EX lacks explicit usable orientation or geometry | 5, 348 |

All six also fail the frozen zero-ZROT tensor prerequisite. The runner preserves the original frame and does not manufacture channel orientation, rerotate marginal variances, adjust errors or select favorable periods. It does not report WRMS values when prerequisites fail. Source conventions for absolute impedance, time sign and variance still require independent documentation before any future inverse amendment. C15 and cl061 remain unchanged negative controls.

## Reproduction

Use the M06 environment specified in `data-pipeline/requirements-m06.txt`. Set `GEOPHYSICS_LOCAL_DATA_ROOT` to the external data directory on E:. Run:

```powershell
python -B data-pipeline/mt_field_intake.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT --fetch
python -B data-pipeline/mt_field_intake.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT --receipt "$env:GEOPHYSICS_LOCAL_DATA_ROOT/m06-intake-receipt.json"
```

`--fetch` retrieves only pinned objects, refusing changed bytes. Omit it to replay existing originals. The receipt records the manifest and frozen QC source hashes and each failure. The observed receipt SHA-256 was `14615986b88059dfdb50b396587fda541d5a6509e418ffb068b281e4965cb7b1`. Source fingerprints can differ with checkout line endings. An otherwise passing screen remains unresolved pending the separate reviewed MT-0606 amendment; this tool never fits or admits a model.

The next useful evidence is an independently documented station with nondegenerate channel geometry, a verified common frame and a source error convention. Any extension to nonzero rotations needs a reviewed covariance and orientation contract. Do not infer these from phase quadrants or provider class labels.
