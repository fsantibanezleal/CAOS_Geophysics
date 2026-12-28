# M04 independent field archive screen

Neither reviewed archive qualifies for MI-419. The [local screen](../../scripts/screen_m04_field_archives.py)
checks pinned original bytes and inventories schemas without scoring magnetic
values. No inversion, holdout scoring or field acceptance was performed.

| Requirement | Yesan test site | La Corona lava tube |
| --- | --- | --- |
| Source and rights | [Zenodo 21441974](https://doi.org/10.5281/zenodo.21441974), CC BY 4.0, Oh et al. | [Zenodo 19338472](https://doi.org/10.5281/zenodo.19338472), CC BY 4.0, Martin de Blas et al. |
| Sensor geometry | The [paper](https://www.mdpi.com/1424-8220/26/17/5439) reports 50 cm tripod height and alignment to magnetic north. CSVs contain timestamps and B components, with location labels in filenames. No per-row metric XYZ, sensor elevation datum or verified spatial transform in these files. | Scalar CSV has line, time, latitude, longitude and elevation above sea level. Fluxgate adds IMU and GPS fields. The [paper](https://doi.org/10.1029/2025JE009616) and dictionaries do not establish the required complete common metric sensor frame and vertical transformation for these inputs. |
| Uncertainty | Nine sessions at 16 locations are documented. The paper describes cross-session spread including environmental variation and no separate external calibration verification. This is not a validated per-observation error model for the dense survey or a cross-partition covariance. | No per-observation SD or covariance in the supplied dictionaries or CSV headers. Instrument precision alone would not establish it. |
| Physical field and processing | Firmware calibration is described. A source-bound uniform inducing F/I/D and independently supported induced-only model for the steel and reinforced targets were not established. | The scalar file contains total magnitude. An explicit uniform field and full anomaly correction lineage are required. The authors warn that remanence may dominate in basalt, so an induced-only interpretation is unverified. |
| Independent holdout | The authors already compare ten spatial points across sessions. Those published comparisons cannot be claimed as a fresh blind evaluation. No independently sealed M04 predictive partition or cross-partition noise independence was established. | Profiles permit proposed splits, but no independent reserved acquisition or validated partition dependence was established. The vector/scalar comparison is not a withheld inverse prediction. |

The Yesan dense archive contains 93 CSVs and one unexpanded nested ZIP. Its
93,093 CSV rows are time samples, not 93,093 independent positions. The repeat
archive contains 145 CSVs and 145,145 rows. Sixteen filename labels occur in
nine session folders and one in a single folder. These are filename matches,
not independently verified sensor co-locations. La Corona contains 5,249
scalar and 1,527 fluxgate rows.

The Yesan author-reported between-session SD is useful descriptive evidence.
It cannot be copied into the M04 likelihood without a justified error model,
spatial alignment and independence analysis. No field angles, sensor positions,
noise floors or geological truth were synthesized.

## Custody and reproduction

Original CC BY files and source metadata are retained under
`E:/_Datos/CAOS_Geophysics/research-sources/m04-zenodo-21441974` and
`m04-zenodo-19338472`. The source-specific screen pins the source files and
Yesan paper XML. The receipt `m04-field-archive-screen-20261230.json` in
`research-sources` has SHA-256
`0c1d9f433193c6f68cdf25e1475ed82a8242d077d7f375d66ca80f166f95caee`.
It records member hashes and counts, not a predictive score.

Set `GEOPHYSICS_LOCAL_DATA_ROOT` to the external data root and run
`python -B scripts/screen_m04_field_archives.py --source-root <absolute-research-sources> --output <new-absolute-receipt>`.
The screen never downloads, extracts or fits. Qualification requires the
missing original evidence and independent review before invoking field intake.
The [intake guide](../guides/m04-field-intake.md) specifies the unchanged contract.

## Additional source screened without accessing reserved measurements

The [Heldburg dike ground survey](https://doi.org/10.3389/feart.2020.592986)
reports two campaigns, sensor heights, point-mode repeatability of ±1 nT,
base-station correction and levelling. These are useful acquisition details.
The authors also report strong remanent magnetization and an additional regional
trend correction on the modeled profile. The article's repeatability figure is
not a per-row noise covariance or evidence of independent partition errors.
The published material does not establish a complete source-bound induced-only
likelihood or a prospectively sealed independent holdout. It is therefore
excluded from MI-419. No predictive score was computed.

The [Tofua Arc 12 study](https://doi.org/10.1038/s41598-026-46834-x)
reports a 5 nT uncertainty derived from crossover statistics. Its
[CC BY archive](https://doi.org/10.5281/zenodo.7483117) lists processed
grids and inversion outputs. The archive does not list original independent
flight or ship tracks or crossover records. The study explicitly considers
remanent magnetization through vector inversion. The gridded outputs therefore
do not establish the independent induced-only observation contract. No grid
was treated as a fresh acquisition or scored.
