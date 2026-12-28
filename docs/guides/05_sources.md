# Acquire and inspect external sources locally

## USGS Truxton gravity and metadata

The [Truxton release](https://doi.org/10.5066/P9ONSNAH) supplies adjusted
gravity and FGDC metadata under CC0. The catalogue pins both original files
separately. Download the CSV and XML from their catalogue object links, or
use the bounded acquisition script with an existing external directory.
Then import both originals into the immutable local source store.

```powershell
$env:GEOPHYSICS_LOCAL_DATA_ROOT = 'E:/_Datos/CAOS_Geophysics'
$source = 'E:/_Datos/CAOS_Geophysics/data/truxton-20261228'
New-Item -ItemType Directory -Force $source | Out-Null
python -B scripts/acquire_truxton_gravity.py --directory $source
python -B data-pipeline/acquire.py --source-id usgs-truxton-gravity --file "$source/Truxton_AdjustedGravity_tabular.csv"
python -B data-pipeline/acquire.py --source-id usgs-truxton-gravity-metadata --file "$source/Truxton_AdjustedGravity_tabular.xml"
python -B scripts/screen_truxton_gravity.py "$source/Truxton_AdjustedGravity_tabular.csv" "$source/Truxton_AdjustedGravity_tabular.xml"
```

Use the pipeline environment with its documented dependencies. The
[field screen](../validation/truxton-gravity-field-screen.md) explains why
station gravity standard deviations do not establish CBA uncertainty or
inversion eligibility. Acquisition receipts retain the original file identity.

## Check source links

Run `python scripts/check_source_links.py --network` to check the reviewed
catalogue's provider and object URLs. Add `--source-id SOURCE_ID` to restrict
the request. The checker uses HEAD with a bounded range GET fallback, follows
only credential-free HTTPS redirects and limits concurrent requests to three.
It does not download or verify dataset contents. A reachable response does not
prove that the provider returned the expected bytes or granted redistribution.
The catalogue displays the dated [link observations](../validation/source-link-reachability.json)
only for matching source IDs and URLs. Verify pinned bytes separately through
the acquisition procedure.

## Dynamic source candidates: SCEDC and OpenFWI

### SCEDC waveform and station services

`scedc-fdsn-waveforms` is a **query service**, not a byte-pinned dataset. The
[SCEDC FDSN service index](https://service.scedc.caltech.edu/) exposes
dataselect (MiniSEED), station metadata (StationXML), events (QuakeML) and
availability records. The [SCEDC cloud archive guide](https://scedc.caltech.edu/data/cloud.html)
documents anonymous access to its AWS Open Dataset. The service's response
size varies with network, station, channel and time-window parameters; there is
no single size, digest or immutable object to publish in the ledger. The
catalogue therefore links to the official service and does not enable generic
fetch. SCEDC asks users of FDSN services to limit downloads to three concurrent
sessions. Preserve the exact request, returned bytes and their hash in any
future local acquisition receipt. Cite **SCEDC (2013), Southern California
Earthquake Data Center, Caltech, doi:10.7909/C3WD3xH1** and cite the network DOI
for each non-CI channel set; the CI network record is doi:10.7914/SN/CI. The
reviewed source pages prescribe citation but do not establish a blanket raw
redistribution licence, so the ledger decision remains `provider-link-only`.

The entry describes a retrieval route only. It does not claim SCEDC data has
been downloaded, parsed, response-corrected or included in the deployed app.
Waveform processing still requires a bounded MiniSEED/StationXML pairing with
epoch-aware response metadata and a source-specific rights review.

### OpenFWI benchmark data

`openfwi-benchmark-suite` is a provider-linked family of twelve **synthetic**
FWI datasets, not field observations. The [official data catalogue](https://openfwi-lanl.github.io/docs/data.html)
publishes rounded sizes and sample dimensions. The grouped inventory is:

| Family / data | Published size each | Training / validation each | Input -> velocity shape |
|---|---:|---:|---|
| FlatVel-A/B, CurveVel-A/B (4) | 43 GB | 24,000 / 6,000 | (5,1000,70) -> (1,70,70) |
| FlatFault-A/B, CurveFault-A/B (4) | 77 GB | 48,000 / 6,000 | (5,1000,70) -> (1,70,70) |
| Style-A/B (2) | 95 GB | 60,000 / 7,000 | (5,1000,70) -> (1,70,70) |
| Kimberlina-CO2 | 96 GB | 15,000 / 4,430 | (9,1251,101) -> (1,401,141) |
| 3D Kimberlina-V1 | 1.4 TB | 1,664 / 163 | (25,5001,40,40) -> (1,350,400,400) |

The official paper summarizes the full suite as approximately **2.1 TB**; the
rounded individual figures must not be summed and presented as an exact byte
count. The dataset licence is **CC BY-NC-SA 4.0**. The separate reference-code
repository uses BSD-3-Clause; this is not the data licence. The licence and
scale rule out an app-hosted copy or automatic bulk download. Use the official
catalogue for direct retrieval, select a justified subset locally, retain its
per-file hashes and split provenance, and check the licence before redistributing
any derived material. Cite Deng et al. (2022), *OpenFWI: Large-scale
Multi-structural Benchmark Datasets for Full Waveform Inversion*, NeurIPS 35
Datasets and Benchmarks, doi:10.52202/068431-0435.

The ledger stores all twelve published sizes, train/validation counts and
tensor shapes. It deliberately stores no fixed total size, source digest, raw
storage key or acquisition receipt for this multi-terabyte suite. No OpenFWI
data have been copied into the product by this catalogue update.

## USGS Frenchman Flat ground-magnetic profiles

The [USGS Open-File Report 2014-1187](https://doi.org/10.3133/ofr20141187) publishes measured ground profiles in **FF_Mag_858_lines.xyz**. The [official download index](https://pubs.usgs.gov/of/2014/1187/downloads/) lists the 154.2 MiB line-ordered source. Its field dictionary identifies NAD27 / UTM zone 11N coordinates, NGVD29 and NAVD88 elevation channels, per-row magnetometer height, total field, base field, and an observed-minus-base channel. Appendix B gives the local field parameters: 49,638 nT intensity, 12.7 degrees east declination, and 61.9 degrees down inclination. Cite the report; the source is a USGS-produced data file and is stored with public-domain attribution.

The strict local import verifies the original byte pin and writes all 622,185 rows, with original source line, profile ID, date-section identity, notes, and every reported channel, under ignored external data storage:

    ./.venv-pipeline/Scripts/python.exe data-pipeline/acquire.py --source-id usgs-frenchman-flat-ground-magnetic
    ./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_frenchman_flat.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT

The browser bundle is a separate reproducible step. It creates 29 complete compressed profile CSVs and a map-only coordinate overview in the compact `data/derived/field/frenchman-flat/` product artifact tree. It never modifies the external original or normalized table. The [Frenchman Flat profile guide](06_frenchman_flat_profiles.md) documents the full channel-closure calculation, irregular-spacing derivative, exact source-field contracts, and the limits of the published interpretation methods.

    ./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_frenchman_profiles.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT
    ./.venv-pipeline/Scripts/python.exe data-pipeline/validate_magnetic_frenchman_profiles.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT

The parser does not interpolate gaps, reorder/reverse profiles, remove diurnal values, detrend, filter, or invert. It preserves each row's DATE separately from its surrounding date-section marker and counts disagreements rather than silently repairing or dropping them. It also summarizes profile/date counts plus the consistency between the two recorded elevation channels and sensor height. On the pinned archive, 177,420 of 622,185 row dates differ from the surrounding section marker; the parser keeps both fields. Twenty-four Diurnal_nT and twenty-one Mag_nT cells contain the provider's asterisk missing marker; two additional absolute Mag_nT values are zero, physically implausible against the approximately 49,638 nT local field, and retained with a QC flag. Across valid records, the reported magnetometer elevation and ground elevation imply SensorHt_m within -1.65 to +1.53 mm, consistent with the source's stated geometry.

The report states the magnetic profiles were noisy enough that steep gradients appeared almost everywhere; it reports shallow, ambiguous source-location results and warns the sparse irregular traverses cannot establish fault strike or continuity. The same report describes normal and reversed remanent units. This is useful real field data for method comparison and negative-result teaching, but it is **not an induced-only M04 validation case** and has no supplied per-reading magnetic uncertainty model. Keep those limits visible in any product view.

## USGS Taos County helicopter survey: local channel inventory

The [official Open-File Report archive](https://pubs.usgs.gov/of/2004/1229/A/) publishes the 2003 Taos County helicopter survey. The file **tlines.asc** contains 19 whitespace-delimited fields; the accompanying [field dictionary](https://pubs.usgs.gov/of/2004/1229/A/Linedata/LINESINFO.TXT) defines WGS84 UTM zone 13N, raw total field (**MAGR**), corrected residual (**MAG_IGRF**), final provider residual (**MAG2_GL**), radar clearance (**RALT_ML**) and GPS elevation (**Z_FIN**). The [report metadata](https://pubs.usgs.gov/of/2004/1229/A/taos_meta.txt) records the source processing lineage. The source ledger pins the exact **tlines.asc** bytes, but keeps the decision **provider-link-only**: local use is supported; redistribution of raw or derivative arrays is not assumed.

Run the strict importer after setting **GEOPHYSICS_LOCAL_DATA_ROOT** to an absolute path outside this repository:

    if (-not $env:GEOPHYSICS_LOCAL_DATA_ROOT) { throw 'Set GEOPHYSICS_LOCAL_DATA_ROOT to an external data directory' }
    ./.venv-pipeline/Scripts/python.exe data-pipeline/acquire.py --source-id usgs-taos-airborne-lines --file "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/downloads/usgs-taos-2004-1229/tlines.asc"
    ./.venv-pipeline/Scripts/python.exe data-pipeline/magnetic_taos_qc.py --data-root $env:GEOPHYSICS_LOCAL_DATA_ROOT

The importer verifies the immutable local receipt, SHA-256, full source length, 138 Line and 9 Tie sections, row-to-section identity, date syntax and finite numeric channels. It writes all 338,854 valid observations, without thinning, to the ignored local **data/derived/usgs-taos-2004-1229/observations.csv**; **qc-manifest.json** stores per-line counts, channel ranges, provenance and limitations. The archive contains one known record truncated by embedded NUL bytes at source line 261030. That exact anomaly is hash-bound, excluded from parsed observations and recorded in the manifest; any changed anomaly signature or any additional malformed row fails closed. The original bytes remain untouched.

This is a genuine source-ingestion and channel-lineage product, not an inverse result. **Taos is QC-only for M04:** **RALT_ML** is radar terrain clearance and the reviewed material does not establish the magnetometer sensor trajectory or sensor-to-navigation vertical lever arm. Do not relabel radar height as sensor height, run susceptibility inversion on this source, or claim correction/grid reproduction. No levelling or corrections are applied. Only **MAG2_GL** is described by the provider as its final residual, and this importer preserves all channels rather than selecting or altering them.

This guide covers the source-to-raw boundary and the adapters implemented in this unit. It does not turn a field observation into a geological truth label. `data/source-ledger.json` is the reviewed allowlist; the CLI accepts its stable `source_id`, never an arbitrary network URL. Run the commands from the repository root with Python 3.12 and the offline requirements installed. Use `python data-pipeline/acquire.py --list` to inspect the current modes and provider links.

## Source inventory and rights

| Source ID | Provider object and scientific meaning | Local acquisition | Rights and publication |
| --- | --- | --- | --- |
| `simpeg-gravity` | [SimPEG gravity tutorial archive](https://storage.googleapis.com/simpeg/doc-assets/gravity.tar.gz), 12,196 bytes, SHA-256 `e3a632f1eb25b318db943c0854181e6e609479503b3f406c657cd4d6408e74a4`. Synthetic tutorial XYZ/gz observations. | Exact HTTPS fetch; local verified file also accepted. | `provider-link-only`: archive and derived observations stay ignored; upstream redistribution permission has not been established. |
| `simpeg-magnetics` | [SimPEG magnetics archive at a fixed tutorial commit](https://raw.githubusercontent.com/simpeg/user-tutorials/d817cbf587605940d9125d4308a05c88610335e9/assets/04-magnetics/inv_magnetics_induced_3d_files.tar.gz), 10,797 bytes, SHA-256 `a098688e946b500ae6496449241fea9a19a12648461f52503d5ffa2e02e2aca6`. Synthetic tutorial XYZ/TMI observations. | Exact HTTPS fetch; local verified file also accepted. | `provider-link-only`: local comparison only; no source or derived observation mirror. |
| `original-synthetic` | Original geological constructors in this repository. | Generated by the separate canonical scientific pipeline; no external raw file. | `mirror`: original CC-BY-4.0 synthetic content, with per-result generation provenance. Synthetic truth is not field truth. |
| `usgs-amargosa-aeromagnetic` | [USGS OFR 00-188 point archive](https://pubs.usgs.gov/of/2000/of00-188/data/amargosa.xyz.gz), 8,226,743 compressed bytes, SHA-256 `2698b48a79822f28122f7f8bcd49d0d28c3c103340ddc0012fee0228866ec22c`; [format notes](https://pubs.usgs.gov/of/2000/of00-188/data/amargosa.info) describe a 71-character record and three distinct magnetic channels. | Exact HTTPS fetch or verified local file import through the source ledger. The adapter checks the 26,963,280-byte expansion and 374,490 records before use. | `mirror`: USGS source notes describe these distributed gzip files as public domain. Attribute [USGS OFR 00-188](https://doi.org/10.3133/ofr2000188); no USGS endorsement or accuracy warranty is implied. The levelled channel is already provider processed. |
| `usgs-amargosa-full-1999-local` | [USGS OFR 01-0145 full Amargosa contractor archive](https://pubs.usgs.gov/of/2001/ofr-01-0145/data/amargosa-4230/amar_xyz.gz), 126,233,426 compressed bytes, SHA-256 `2e0363ef28c9ea146ec8a9b08378075a87a38945c1adb34cb1ff1fdb05d428f0`; the contractor report documents 150-byte rows and separate uncorrected, diurnally corrected, IGRF-removed and levelled TMI channels. A full local scan counted 3,744,904 rows and 569,225,408 expanded bytes. | Verified local import only; `data-pipeline/magnetic_amargosa_full.py` audits every row and extracts bounded half-open NAD27 / UTM 11N windows without loading the full source into memory. | `provider-link-only`: this contractor-produced archive is publicly served by USGS, but the reviewed report does not establish the contract's redistribution terms. Keep the imported source and derived arrays local until rights are confirmed. Attribute USGS and Sander Geophysics Limited; preserve report caveats. GPS MSL does not establish sensor elevation or lever arm, so this is not an eligible M04 inversion case. See [the M04 geometry review](../design/features/m04-survey-inversion/research.md#full-survey-amargosa-archive-review-usgs-ofr-01-0145). |
| `sparc-northern-palmer-magnetic` | [BAS UK Polar Data Centre SPARC line archive](https://data.bas.ac.uk/full-record.php?id=GB/NERC/BAS/PDC/01358), 69,305,816 bytes, SHA-256 `db63cf49dada843676429376f1991f2531c37eab8007f1da2feeb22b3b7943f8`, [dataset DOI](https://doi.org/10.5285/5c87409e-fdfd-4732-ad19-9d319a0e5a2b). Includes raw-to-microlevelled magnetic channels for 2002/03 Palmer Land. | Exact pinned fetch or verified local import; `data-pipeline/sparc_magnetic.py` checks the original pin, retains all numeric rows in an inventory, geometrically distinguishes the two line axes, then writes separate MagL and MagML inputs. | `mirror`: UK Open Government Licence v3 with required citation. The provider states MagML omits tie lines; no warranty or field-inversion claim is implied. |
| `clear-lake-cl061` | [USGS Clear Lake release](https://doi.org/10.5066/P14KAQ3M), [EarthScope EMTF station](https://data.earthscope.org/app/products/portal/emtf/emtf_item.html?p=2022%2FMT_TF_USGS-GMEG.2022.cl061) and [exact EDI object](https://data.earthscope.org/archive/seismology/products/emtf/surveys/2022/MT_TF_USGS-GMEG.2022.cl061/USGS-GMEG.2022.cl061.edi), 16,411 bytes, SHA-256 `90c5c96cd69d6d29c866a768097cb3b38bc20e8b9c143e24bf10b2d253261e83`. | Exact HTTPS fetch or verified local file import. | `derivative-only` in this product. The USGS release is marked CC0, while the station INFO requests data citation. The existing attributed tensor-QC derivative is public; this workflow keeps the original EDI local. |
| `auslamp-nsw-c15` | [AusMT AusLAMP NSW C15 station](https://ausmt.auscope.org.au/data/products/auslamp-nsw-2016-21/C15/station.json) and [exact EDI object](https://ausmt.auscope.org.au/data/edi/auslamp-nsw-2016-21/C15.edi), 23,021 bytes, SHA-256 `353953564964015c59eaaa0ce8f808ebec48af0d51c11759a14c21be00b20a8f`. Measured 35-frequency transfer function; the provider's phase-tensor `1-D` label does not pass the independent full-tensor 1D gate. | Manual import of the verified EDI, with pinned provider station and dimensionality snapshots; M06 local QC only. | `mirror` by the [survey's CC BY 4.0 terms](https://ausmt.auscope.org.au/surveys/auslamp-nsw-2016-21) with attribution to Geoscience Australia and [Record 2020/011](https://doi.org/10.11636/Record.2020.011), but this branch keeps raw and QC receipt ignored and publishes nothing. |
| `pygimli-slagdump` | [pyGIMLi topographic ERT example](https://www.pygimli.org/_examples_auto/3_ert/plot_02_ert_field_data/) and [fixed upstream object](https://raw.githubusercontent.com/gimli-org/example-data/3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67/ert/slagdump.ohm), 5,435 bytes, SHA-256 `c010a11b78ea4392cb926d675e847c74010b4cdec536aacaf8db6a644e886de2`. It has 38 electrodes and 222 resistance readings. | Manual verified file import; the separate M07 local script runs QC and a conditional inverse. | `provider-link-only`: the example-data repository declares no raw-data redistribution licence. A library code licence does not license these field readings. No raw mirror or committed field-derived arrays. |
| `pygimli-koenigsee` | [pyGIMLi field refraction example](https://www.pygimli.org/_examples_auto/2_seismics/plot_04_koenigsee/) and [fixed upstream object](https://raw.githubusercontent.com/gimli-org/example-data/3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67/traveltime/koenigsee.sgt), 9,844 bytes, SHA-256 `cf8f6c8c79fd0f60984eefc61aff67b567b0c875f8f5c663fe904cdbf0d0414a`. It has 63 sensors and 714 traveltime picks. | Manual verified file import only. | `provider-link-only`: no raw-data redistribution licence is established; the picks are not waveforms or full-waveform-inversion input. |
| `stead-metadata` | [Official STEAD repository](https://github.com/smousavi05/STEAD) and [SeisBench metadata mirror](https://seisbench.gfz-potsdam.de/mirror/datasets/stead/metadata.csv). Actual 402,560,190-byte metadata independently re-hashed on 2026-10-03 to `9b9007406ebfef8c182060c8bb4266d29bbc433985f91f7e2dc476c8aca08efe`; the existing 1,265,657-row aggregate profile is pinned by the ledger. | `provider-link`, status `locally-verified-metadata`: no generic fetch/import or raw storage key. The separate phase pipeline acquired/profiled the original; no acquisition is enabled by changing this status. | `provider-link-only` remains. The official dataset declares CC BY 4.0. Metadata verification is not waveform QC, model generalization or raw-mirror permission; current frozen M08/M13 waveform/model/browser evidence is separate. |

The pyGIMLi byte counts and SHA-256 values were checked against commit `3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67`; the check does not grant redistribution rights. The SimPEG byte counts/hashes and both measured EDI files were checked against the exact object URLs shown above. The Clear Lake pin also agrees with the existing measured-station QC record. STEAD metadata now has independently checked bytes and a hash-bound aggregate profile; historical unverified provider leads remain a separate supported status. As the [official SeisBench format](https://seisbench.readthedocs.io/en/stable/pages/data/data_format.html) explains, metadata CSV and waveform HDF5 are distinct objects. The profile verifies only metadata and explicitly does not claim waveform acquisition. All provider IDs and links are metadata, not product-hosted raw data.

## Commands and exact outputs

Configure `GEOPHYSICS_LOCAL_DATA_ROOT` to an absolute directory outside the
repository before acquisition or field processing. Alternatively pass
`--data-root` explicitly. The paths below such as `data/downloads/` and
`data/raw/` are relative to that external root, not the checkout. The ledger
and compact deliberately published derivatives remain repository content.
Local originals, large intermediates, caches and test scratch are external;
only the explicitly requested ignored Python environments stay in the repo.

Acquisition receipts distinguish `provider-fetch`, `local-import` and
`existing-verified`. The last means the original was already present and passed
the pinned byte/hash checks; it does not claim this command downloaded or
imported it. Reuse validates the original and immutable receipt without changing
its timestamp, acquisition method, rights or attribution.

For the two reviewed automatic tutorial objects:

```powershell
python data-pipeline/acquire.py --source-id simpeg-gravity
python data-pipeline/acquire.py --source-id simpeg-magnetics
python data-pipeline/ingest.py --external
```

The paired `scripts/fetch-data.ps1` and `scripts/fetch-data.sh` run the first two commands. `--external` processes *only* these fetchable observation archives. It never opens an EDI, ERT or traveltime file as a tar archive. Each raw archive is stored under ignored `data/downloads/`. The immutable acquisition receipt is under ignored `data/raw/acquisition/<source_id>.json`. Local preprocessing writes `data/raw/processed/<source_id>/<raw-sha256>.npz` plus a `.json` receipt containing source/member hash, row count, units, assumptions, flags and derivative hash. The committed `data/external-preprocessing.json` records an earlier release comparison and is not rewritten by this local workflow.

The tutorial `_data.obs` member has four local Cartesian XYZ coordinates/value columns. The adapter requires at least four finite, unique stations. It adds `sigma_assumed = max(0.03 × SD(value), 1e-12)` for local experiments because the tutorial file has no measured uncertainty. Values beyond six scaled median absolute deviations are flagged without deletion or changed weights. No geographic CRS or instrument error is inferred. Before modelling real data, provide its actual coordinate frame, component convention and uncertainty.

For Clear Lake, retrieve the reviewed EarthScope EDI object and run the selected-source QC:

```powershell
python data-pipeline/acquire.py --source-id clear-lake-cl061
python data-pipeline/ingest.py --source-id clear-lake-cl061
```

If the provider is unavailable but you already have the exact file, pass `--file C:\path\to\USGS-GMEG.2022.cl061.edi` on the acquisition command. The first command verifies exactly 16,411 bytes and the ledger SHA-256 before preserving the original under ignored `data/downloads/clear-lake/`. The second performs transfer-function screening with explicit `units=mt`, `variance_convention=complex` and `rotation=preserve`; it reports 42 frequencies and `one_d_inversion_eligible=false`. It writes no new public artifact or inverse model. The existing [EDI method chapter](../problem-types/mt-recovery.md) describes why the necessary isotropic-1D check fails and why EDI is a processed transfer function rather than raw EM time series. Rebuilding its public QC derivative is a separate, reviewed release step.

For AusLAMP C15, the [M06 measured-MT method chapter](../problem-types/mt-field-admission.md) gives the exact commands to download the EDI and both provider snapshots, verify all three SHA-256 pins, import through `acquire.py`, and run `mt_field_qc.py` in its isolated environment. Its ignored receipt records 35 original frequencies, diagonal WRMS `43.0041` and `14.2159`, and conservative antisymmetry WRMS `6.7270` against the predeclared limit 3. The verdict is `ineligible`, with no layered inverse or held-out fit. Do not pass this EDI through the strict general `ingest.py` adapter as if it supported AusMT's remote-reference EDI dialect; this reviewed standalone QC lane is separate. The M05 Clear Lake `cl061` result remains unchanged.

For either pyGIMLi provider object, download directly from its fixed upstream link yourself, then verify and retain a local copy:

```powershell
python data-pipeline/acquire.py --source-id pygimli-slagdump --file C:\path\to\slagdump.ohm
python data-pipeline/acquire.py --source-id pygimli-koenigsee --file C:\path\to\koenigsee.sgt
```

These files become hash-verified raw assets with local receipts. The generic `ingest.py --source-id pygimli-slagdump` or `pygimli-koenigsee` still returns a specific unsupported-adapter error; it does not guess a modality. Slagdump has a separate strict M07 workflow below, and Koenigsee now has the separate offline M09 workflow below. Do not relabel either as CSV, waveforms or synthetic truth, or copy the raw files into `data/derived/` or a public bundle. `stead-metadata` still cannot be passed to generic acquisition or ingestion: local metadata verification does not register another raw asset in this workflow. See the [phase pipeline](../problem-types/phase-picking.md) for the separate source-to-model and held-out contracts.

## M03 Amargosa measured-line processing

The Amargosa archive is a measured 1999 aeromagnetic survey. Its source record stores the exact object pin, fixed-width counts, public-domain decision, coordinate declaration and citation. Configure the external data root, acquire the byte-verified gzip, then run the local line processor:

```powershell
$env:GEOPHYSICS_LOCAL_DATA_ROOT = 'E:\_Datos\CAOS_Geophysics'
python data-pipeline/acquire.py --source-id usgs-amargosa-aeromagnetic
python data-pipeline/magnetic_amargosa.py --output "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/raw/magnetic/amargosa-m03-<run-id>.json"
```

The default projected ROI is `[538462, 543462) m E × [4067437, 4072437) m N` in NAD27 / UTM zone 11N. Change it with `--bounds XMIN XMAX YMIN YMAX`; cross-track grouping, orientation threshold, grid spacing, blocked-line fraction and seed also have explicit CLI controls. The parser checks the compressed SHA-256, gzip integrity, decompressed byte and record counts, exact 71-byte fields, numeric finiteness and coordinate bounds. It transforms declared NAD27 longitude/latitude (`EPSG:4267`) to projected metres (`EPSG:26711`) with x/y order explicit. It preserves the provider's source line IDs and reports which source segments were grouped and which longest segment represents each cross-track cluster.

The selected value is **levelled total-field anomaly**, columns 63–71 in nT; radar height is used as reported above terrain. The source report says the provider already removed diurnal and IGRF fields, corrected navigation and levelled flight/tie crossings. The adapter does not redo any of these operations. It retains uncorrected field and total-field anomaly as separate parsed channels for auditing, but they are not substituted for the selected levelled channel. Flight lines fit a Delaunay linear interpolant; tie lines are retained for crossing and height diagnostics only. The reported whole-line holdout is an interpolation check among tracks in this one ROI; it is not source-body recovery, an independent-site test, or geological truth. Unsupported grid cells remain masked. The external result is an immutable new file and contains the raw-source receipt, bounds, grouping rule, selected IDs, M03 settings, support mask, metrics and limitations.

The raw archive and field-derived result stay outside Git under the external data root. This path adds an actual measured-data processing case; it does not authorize a public derivative, claim a reproduced USGS grid, or establish an inverse model. See the [Amargosa source and processing dossier](../research/amargosa-aeromagnetic-source.md) for the full data-channel, geometry and scientific-boundary record.

The larger OFR 01-0145 contractor archive has its own parser. It scans every
150-byte record, retains one-based source row IDs and all declared channels,
and allows a bounded half-open NAD27 / UTM 11N window. Only the report-documented
`*` marker in the remote magnetic channel is represented as missing. The
reported GPS MSL value is not treated as magnetometer elevation, so this source
is not admitted to M04 inversion. Reproduce the full scan and 5 km extraction:

```powershell
$root = 'E:\_Datos\CAOS_Geophysics'
python data-pipeline/acquire.py --source-id usgs-amargosa-full-1999-local `
  --file 'C:\path\to\amar_xyz.gz' --data-root $root
python data-pipeline/magnetic_amargosa_full.py --data-root $root `
  --bounds 538462 543462 4067437 4072437 `
  --channel levelled_tmi_nT `
  --m03 `
  --output-dir data/derived/magnetic/amargosa-1999-roi-20261206-local
```

The output is a write-once `selected.csv`, `audit.json` and `m03-result.json`
under the external data root. `--m03` runs the existing line clustering,
whole-flight-line holdout and masked Delaunay interpolation. The recorded run
audited all 3,744,904 source rows and independently replayed every selected
source row. Its local-only M03 result retained 11,948 samples and held out
complete flight tracks F006–F008: 2,263 rows, 99.9558% interpolation support,
23.5111 nT MAE and 32.9714 nT RMSE. This is interpolation QC, not inversion or
independent-site accuracy. Redistribution rights for the contractor archive
remain unestablished, so source-derived files stay local.
See the [full-survey source review](../design/features/m04-survey-inversion/research.md#full-survey-amargosa-archive-review-usgs-ofr-01-0145).

## BAS SPARC Northern Palmer Land line data

The BAS [source record](https://data.bas.ac.uk/full-record.php?id=GB/NERC/BAS/PDC/01358) and [dataset DOI](https://doi.org/10.5285/5c87409e-fdfd-4732-ad19-9d319a0e5a2b) describe more than 20,000 line-km, E-W profile lines and N-S ties. Nominal profile/tie spacing is 5/25 km and nominal flight altitude is 2,800 m. The archive contains 21 whitespace-delimited fields and the provider describes channels from raw `MagR` through statistically levelled `MagL` and microlevelled `MagML`. It explicitly says tie lines are absent from `MagML`. Source lineage already includes compensation, IGRF removal, diurnal correction and levelling; this adapter applies none of those operations again.

The source metadata's projection parameters are retained exactly as published, including the ambiguous scale-factor field. The adapter does not assign an EPSG code or reproject coordinates. It clusters line bearings using coordinates only, assigns the larger near-orthogonal axis to profile lines and the other to ties, and fails closed if the two axes are not distinct. Each derived row retains its source record index; `inventory.csv` retains every parsed numeric row and the original token record, including incomplete observations and line headers.

```powershell
$root = $env:GEOPHYSICS_LOCAL_DATA_ROOT
$runId = Get-Date -Format 'yyyyMMdd-HHmmss'
python data-pipeline/acquire.py --source-id sparc-northern-palmer-magnetic `
  --file C:\data\SPARC_Mag.XYZ --data-root $root
python data-pipeline/sparc_magnetic.py `
  --source "$root\data\downloads\bas-sparc\SPARC_Mag.XYZ" `
  --output "$root\data\raw\magnetic\sparc-northern-palmer-m03-$runId"
```

The CLI emits `inventory.csv`, `magl-flight-and-tie.csv`, `magml-flight-profiles.csv`, and a source/output hash manifest. Feed the MagL file to the generic M03 processor for profile/tie crossover QC and whole-profile interpolation. Feed MagML only to a profile-line interpolation run; using it for tie crossings would invent tie values the provider explicitly does not supply. Both are provider-processed channel analyses, not independent validation of the provider's processing, a subsurface inverse or an accepted field susceptibility result. The MagML-held-out metric is an interpolation diagnostic on one survey, not test-site generalization. Rights are OGL v3; cite Ferraccioli & Jones (2020) and retain the provider's no-warranty statement.

## M07 Slagdump topographic ERT, local only

The fixed `.ohm` header credits the Federal Bureau of Geology and Resources (BGR) Hannover and Markus Furche, and describes a Wenner array with 2 m spacing and surveyed topography. The fixed upstream example-data tree has no LICENSE, LICENCE, COPYING or COPYRIGHT file. That is **not** permission to redistribute these field measurements; the raw object and per-reading inverse receipt remain ignored. The pinned pyGIMLi package metadata declares Apache-2.0 for its software, which does not settle BGR data rights. The provider example identifies x/z as metres and `R` as resistance; the file does not declare a geographic CRS, absolute vertical datum, electrode contact error, measured current/voltage or an instrument uncertainty.

Use an isolated Python 3.12 environment because the pinned M07 pyGIMLi 1.6.1 needs NumPy 2.4 or newer, whereas the canonical precompute environment pins NumPy 2.2.6. From this repository root on Windows:

```powershell
py -3.12 -m venv .venv-ert
.\.venv-ert\Scripts\python.exe -m pip install -r data-pipeline/requirements-ert.txt
if (-not $env:GEOPHYSICS_LOCAL_DATA_ROOT) { throw 'Declare an absolute external data root first' }
New-Item -ItemType Directory -Force "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/downloads/pygimli" | Out-Null
Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/gimli-org/example-data/3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67/ert/slagdump.ohm' -OutFile "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/downloads/pygimli/.incoming-slagdump.ohm"
.\.venv-ert\Scripts\python.exe data-pipeline/acquire.py --source-id pygimli-slagdump --file "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/downloads/pygimli/.incoming-slagdump.ohm"
.\.venv-ert\Scripts\python.exe data-pipeline/ert.py --qc-only
.\.venv-ert\Scripts\python.exe data-pipeline/ert.py
```

Acquisition verifies exactly 5,435 bytes and the SHA-256 in the ledger before the immutable ignored `data/downloads/pygimli/slagdump.ohm` is installed. The temporary download is a local working copy, not a public fixture; remove only that exact temporary file after checking the verified receipt if desired. QC rejects count/header drift, nonfinite or unordered sensor x/z, duplicate, out-of-range or non-Wenner 1-based ABMN electrodes, zero/invalid resistance and undeclared extra rows. It preserves all valid readings. A flag-only robust check compares log resistance within AB-span groups, without deleting or reweighting outliers. This 222-reading profile supplies **no reciprocal pair** and no error column, so neither reciprocal precision nor a calibrated chi-square can be inferred.

For current pair A/B and potential pair M/N, transfer resistance is `R = (u_M-u_N)/I` in Ohm. On a flat homogeneous halfspace with pair distances in metres, `k_flat = 2π/(1/r_AM - 1/r_AN - 1/r_BM + 1/r_BN)` and apparent resistivity is `ρ_a = kR` in Ohm m. The local script independently computes this signed analytical factor and checks it against pyGIMLi's flat factor, then uses pyGIMLi's *numerical topographic* factor for the field response and a topography-following 2D inverse. A refined flat homogeneous forward control tests numerical sign/scale separately. The field run keeps x/z geometry, fixed mesh/regularization, predicted and observed resistance, signed residual, sensitivity/coverage and split indices in an ignored, checksummed `data/raw/ert/slagdump-m07-inverse-<code-sha>.json` receipt. No raw, model grid or per-reading array is committed.

Before fitting, every fifth quadrupole in spatial order **within each AB-index-span** is withheld. Because nearby Wenner arrays share electrodes, a second separate fit also withholds all quadrupoles whose A/B midpoint falls in the central 40-60% of the line. Each inverse must beat its own training-only homogeneous apparent-resistivity baseline by at least 10% on held-out log-resistance RMSE and stop by an engine criterion before its 12-iteration ceiling; an alternate mesh and doubled assumed errors are reported but never used to select the primary model. Because the file lacks measured errors, `σ_R = max(0.03|R|, 0.001 Ω)` is an explicit local weighting assumption, not an instrument estimate. The 3% value follows the provider's teaching example; the 0.001 Ω floor is a declared conservative modelling choice, not a source measurement. The local result records pyGIMLi log-Jacobian coverage divided by cell size, which is **not** model resolution. Even the blocked holdout remains within one profile and cannot establish independent-site transfer or true subsurface geology. 2D inversion assumes limited out-of-plane variation; regularization, mesh and error-floor changes can materially alter the recovered resistivity. A failed factor, inverse, or either holdout gate remains `not-converged`/`ineligible`, not an M07 success.

The [M07 feature SDD](../design/features/m07-slagdump-ert/requirements.md) names each gate. Only a separate reviewed rights decision could authorize a particular compact public aggregate; this branch publishes neither the field-derived result nor a raw mirror.

## M09 Koenigsee first-arrival tomography, local only

The [official pyGIMLi Koenigsee example](https://www.pygimli.org/_examples_auto/2_seismics/plot_04_koenigsee/) calls this a classical refraction field profile and uses a travel-time manager, gradient start and 2D ray coverage. The fixed [example-data source tree](https://github.com/gimli-org/example-data/tree/3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67) does not provide a raw-data redistribution grant. It is `provider-link-only`: the `.sgt`, picks, predictions, model and receipt stay in ignored local storage. No public field-derived array or image is produced. The software licence is not a field-data licence.

Use an isolated Python 3.12 environment; the M09 pyGIMLi pins require NumPy 2.4 or newer and must not change the canonical precompute environment. Run from this repository root:

```powershell
py -3.12 -m venv .venv-traveltime
.\.venv-traveltime\Scripts\python.exe -m pip install -r data-pipeline/requirements-traveltime.txt
if (-not $env:GEOPHYSICS_LOCAL_DATA_ROOT) { throw 'Declare an absolute external data root first' }
New-Item -ItemType Directory -Force "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/downloads/pygimli" | Out-Null
Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/gimli-org/example-data/3bab9c6b96a606e2ca12cbdafc8c7da4f1b73c67/traveltime/koenigsee.sgt' -OutFile "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/downloads/pygimli/.incoming-koenigsee.sgt"
.\.venv-traveltime\Scripts\python.exe data-pipeline/acquire.py --source-id pygimli-koenigsee --file "$env:GEOPHYSICS_LOCAL_DATA_ROOT/data/downloads/pygimli/.incoming-koenigsee.sgt"
.\.venv-traveltime\Scripts\python.exe data-pipeline/traveltime.py --qc-only
.\.venv-traveltime\Scripts\python.exe data-pipeline/traveltime.py
```

The acquisition command verifies 9,844 bytes and the ledger SHA-256 before installing immutable `data/downloads/pygimli/koenigsee.sgt`. Remove only the exact `.incoming-koenigsee.sgt` temporary copy after receipt verification if desired. The strict M09 parser requires the count markers, `#x y` sensor positions and `#s g t` first-arrival picks, 1-based in-range distinct pairs, increasing finite x, finite y, positive finite times and no extra payload. It reports geometry, shot groups, offsets, time/apparent-speed ranges, time-order and gross-speed flags without deleting or reweighting a pick. The source has no measurement-error column or reciprocal pairs. Its x/y metres and `t` seconds are a *provider-based convention* supported by the example and pyGIMLi manager, not units declared in the file; no geographic CRS or absolute elevation datum is supplied.

The [M09 method chapter](../problem-types/traveltime-recovery.md) gives the eikonal/slowness and validation details. The independent homogeneous `t=distance/v` oracle checks Dijkstra scale, reciprocity and doubled-speed behavior before a field inverse is attempted. The field run retains measured x/y topography and fixes `secNodes=3`, `paraMaxCellSize=5`, `zWeight=0.2`, a 500-to-5000 m/s gradient start, `lam=20` and a 20-iteration ceiling. After a real cross-process drift exposed pyGIMLi's insufficiently converged default inner update, the local method also fixes CGLS at most 1,000 iterations and an absolute residual-squared tolerance of `1e-20`. One pyGIMLi thread alone did not solve that drift. Its `sigma_t=max(0.03*t,0.0001 s)` is an assumed weight, **not** measured pick error; even the reported chi-square is conditional on that assumption. It withholds every fifth shot in x order, then independently fits a central three-shot blocked holdout. Each held-shot test must beat its own training-only homogeneous-slowness baseline by at least 10% aggregate absolute-time RMSE, improve at least two of three shots, and stop normally before the ceiling. Predeclared alternate-start and finer-mesh runs diagnose sensitivity without selecting the primary model. Training-ray path-length coverage is not resolution or proof of unique geology.

The script prints an ignored `data/raw/traveltime/koenigsee-m09-<kind>-<code-sha>.json` receipt path. That checksummed receipt retains the source/code/config/environment/mesh identities, all picks, split IDs, signed residuals, heldout metrics, velocity and coverage vectors, sensitivity, limitations and any failed-gate reason. Independent reruns must agree on ordered mesh cells, stopping and per-pick prediction within 0.01 ms, with an explicit per-cell velocity tolerance; neither a 2% relative allowance nor an overwritten prior receipt can mask numerical drift. A failed oracle or heldout criterion is kept as `unverified`/`not-converged`; no success claim is inferred from a solver image. Whole-shot validation is still on one profile with shared receivers, and there is no independent-site or measured-uncertainty validation. See the [M09 feature SDD](../design/features/m09-koenigsee-traveltime/requirements.md) and [convergence record](../design/features/m09-koenigsee-traveltime/convergence.md).

## Failure recovery and immutability

An unknown source ID or changed object URL is not accepted as an ad hoc download. Fetches require HTTPS on the reviewed Google Storage, raw GitHub and EarthScope hosts and reject redirects; a provider move calls for a ledger review and a new byte/hash receipt. A missing manual file prints the exact provider link and `--file` action; a metadata-only source prints its provider link and refuses acquisition. A wrong size/hash leaves the disputed input in place and installs nothing. An existing raw asset is always rehashed and never overwritten. A changed raw receipt or derivative hash halts processing for inspection. Tar entry paths, links, member count, bytes and expansion are bounded; the archive is never extracted to a directory. The entire external raw and local derivative tree is git-ignored; `git ls-files data/downloads data/raw` must be empty.

The acquisition layer establishes source and byte identity. The separate M07 and M09 scripts add modality-specific QC and offline numerical gates, but their local field results are not public cases or known geology. STEAD M13 remains separate work. Scientific publication still requires an explicit rights verdict for each derivative.
