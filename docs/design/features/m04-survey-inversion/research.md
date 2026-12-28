# Induced survey inversion: primary basis and physical limits

This continuation covers the complete M04 survey, L2, sparse/IRLS, user-data,
export, field evaluation and linked-view vertical. It does not redefine the
intrinsic [prism contract](../m04-induced-prism/contracts.md) or its frozen
[validation](../m04-induced-prism/validation.md). Read all seven files:
[requirements](requirements.md), [design](design.md), [contracts](contracts.md),
[algorithms](algorithms.md), [validation](validation.md), [tasks](tasks.md).

## Retrieved, installed, versioned sources

The following official v0.25.2 HTTP bodies were actually retrieved and compared
byte-for-byte with installed source. These are reproducibility identifiers for
method definitions, not a claim of inverse execution or supply-chain completeness.

| Source | Bytes | SHA256 |
| --- | ---: | --- |
| [Sparse](https://raw.githubusercontent.com/simpeg/simpeg/v0.25.2/simpeg/regularization/sparse.py) | 48268 | ea6782098d51f098cd00b5dc8e1dd74ab4166c7c7f1b6a280016f2a697e58c76 |
| [WeightedLeastSquares](https://raw.githubusercontent.com/simpeg/simpeg/v0.25.2/simpeg/regularization/base.py) | 87142 | aae7dbd3cb4887246f38c8ceba4fe8fbeeb5592110341635e06fdb70246a92b5 |
| [UpdateIRLS](https://raw.githubusercontent.com/simpeg/simpeg/v0.25.2/simpeg/directives/_regularization.py) | 15864 | 032f0dc71f4deb8cb278ffae19a296b60f3d50468a72410e8fa1ecd3bccf2abc |
| [L2DataMisfit](https://raw.githubusercontent.com/simpeg/simpeg/v0.25.2/simpeg/data_misfit.py) | 11166 | 1e223879152b1764db5e08d198ebfcd4faf5864601a842a90a0e31975fe9c843 |
| [ProjectedGNCG](https://raw.githubusercontent.com/simpeg/simpeg/v0.25.2/simpeg/optimization.py) | 50412 | 0ac858cc310b32bb9aa59c78aaaa9c79b5f28438db52fb06ec73d976b63196a4 |
| [Magnetic simulation](https://raw.githubusercontent.com/simpeg/simpeg/v0.25.2/simpeg/potential_fields/magnetics/simulation.py) | 79547 | 3895dfdd3295c71a29df841b59d8967ddc7b5eeb0608ddd092707e333a9a339e |
| [Regularization mesh](https://raw.githubusercontent.com/simpeg/simpeg/v0.25.2/simpeg/regularization/regularization_mesh.py) | 21622 | 5283b4f854906aeb05c216ff1c83174c99a7c53fe6a3ce8227b8ea483e785f44 |

Additional actual official source reads:
[magnetic Simulation3DIntegral](https://raw.githubusercontent.com/simpeg/simpeg/v0.25.2/simpeg/potential_fields/magnetics/simulation.py),
[RegularizationMesh](https://raw.githubusercontent.com/simpeg/simpeg/v0.25.2/simpeg/regularization/regularization_mesh.py),
[SciPy 1.15.2 BVLS](https://docs.scipy.org/doc/scipy-1.15.2/reference/generated/scipy.optimize.lsq_linear.html).
The [official induced tutorial](https://simpeg.xyz/user-tutorials/inv-magnetics-induced-3d/)
is synthetic and demonstrates an inversion workflow. Its noise, starts, beta
schedule and plots are not our field uncertainty or acceptance oracle.

## Observed semantics that constrain this design

Simulation3DIntegral constructs physical secondary components. Its amplitude
switch applies the norm of those components; it does not add the inducing field.
The present design therefore never uses that switch for total-field magnitude.
Its getJtJdiag weights through a diagonal extracted from W, so a dense covariance
cannot use that shortcut. The physical kernel remains the actual SimPEG/Geoana
operator, not a locally written prism kernel.

L2DataMisfit uses an unhalved squared whitened residual. We define the same
factor of two in gradients and GN Hessians. The regularizer's length_scale
property is relative to its mesh base length, not a length in metres. We set
physical alpha coefficients explicitly and independently check stencil distances,
active faces, averaging and volume factors. No sensitivity or depth weighting
is silently enabled.

Sparse supplies the actual IRLS weights. We explicitly disable its optional
max-dependent scaling and freeze p=1 smallness, p=2 first-order smoothness.
The application controls a recorded positive threshold schedule, while vendor
Sparse evaluates the weights. This is a proposed, reviewable policy, not the
unmodified default UpdateIRLS directive: that directive can replace the threshold
by a zero percentile on a null model and adjusts beta while it runs.
Executable gradient_type is "components": the installed validator rejects the
singular spelling "component" despite that spelling appearing in a parameter
description. The design follows actual installed semantics, not that shorthand.

## Physics, data, and non-identifiability

For ENU, positive-down inclination I and clockwise-from-north declination D,
f=(cos I sin D, cos I cos D, -sin I); B0=F f in nT.
M=chi B0(T)/mu0 is induced magnetization in A/m. Secondary vector b, linear
projection f dot b, secondary amplitude |b|, and total-field anomaly
|B0+b|-F are four different quantities. This continuation fits the first, second
or fourth only when the uploaded quantity is explicitly declared.

Scalar susceptibility cannot describe general remanent magnetization, unknown
field direction, anisotropy or self-demagnetization. A low residual is not proof
of their absence. Wrong-field and remanent controls are mandatory comparisons,
not classifiers that pronounce a field survey induced. Reduced-to-pole or
harmonic equivalent-source coefficients are not susceptibility data.

Field coordinates, height datum, source epoch, field-reference provenance,
processing graph, error covariance and rights must be supplied. We neither
evaluate IGRF nor infer a missing height or license. M03 outputs can enter only
through a typed quantity/lineage adapter; interpolation and physical continuation
do not become raw observations by renaming them. Bartlett's 200 m magnetic grid
is not flight lines. Charleston's approximately 2.58 GB provider acquisition
retains its full-coverage/rights/offline-workflow obligations; a bounded subset
cannot close the parent case.

## Full-survey Amargosa archive review (USGS OFR 01-0145)

The official USGS [distribution directory](https://pubs.usgs.gov/of/2001/ofr-01-0145/data/amargosa-4230/)
contains the contractor's `amar_xyz.gz` archive (listed at approximately 120 MB)
and the [Sander Geophysics project report](https://pubs.usgs.gov/of/2001/ofr-01-0145/data/amargosa-4230/nevcalrp.pdf).
The report's [Amargosa record specification](https://pubs.usgs.gov/of/2001/ofr-01-0145/data/amargosa-4230/nevcalrp.pdf#page=49)
defines 150-byte rows with NAD27 geographic and UTM Zone 11N positions, fiducial,
YYDDD date, UTC time, radar and barometric heights, GPS elevation MSL, ground and
remote magnetics, uncorrected TMI, diurnally corrected TMI, IGRF-removed TMI, and
final levelled TMI. The [processing account](https://pubs.usgs.gov/of/2001/ofr-01-0145/data/amargosa-4230/nevcalrp.pdf#page=35)
says the contractor removed diurnal field, used the 1995 IGRF at recorded position,
altitude and date, and levelled flight/control intersections. Its [radar
calibration section](https://pubs.usgs.gov/of/2001/ofr-01-0145/data/amargosa-4230/nevcalrp.pdf#page=23)
reports slope 1.017131 and intercept -1.57 m for a calibration flight; this is
not permission to recalibrate already-delivered channel values a second time.
The same report says remote-station data are unavailable for flights 41, 42 and
43 because of power loss. Those rows use an asterisk in the fixed-width remote
magnetic field; the parser preserves it as a typed missing value only for that
documented channel and retains every airborne observation. It never imputes a
remote value or applies another diurnal correction.

The archive is publicly served in the official USGS directory, but the reviewed
contractor report does not state its redistribution license. Current USGS
[copyright guidance](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)
notes that contractor-produced data rights depend on the underlying agreement.
The product therefore records this source as `provider-link-only`, allows local
verified import for private processing, and does not publish the raw archive or
source-derived arrays while the agreement is unresolved. The archive downloaded
outside Git was byte-pinned at 126,233,426 compressed
bytes, SHA-256
`2e0363ef28c9ea146ec8a9b08378075a87a38945c1adb34cb1ff1fdb05d428f0`.
A complete streaming pass expanded all 3,744,904 records (569,225,408 bytes);
every row was exactly 150 bytes. It observed radar heights from 90.2 to 1,176.6 m,
GPS elevations MSL from 589.4 to 2,358.2 m, and the survey's 1999 YYDDD dates.
The IGRF-removed TMI spans -613.31 to 4,824.50 nT; final levelled TMI spans
-611.54 to 4,821.89 nT. These are archive-wide value ranges, not noise estimates,
model scores, or evidence that an induced-only model is correct.

This archive is a stronger full-source candidate for acquisition, channel
lineage, spatial coverage and measured-data processing than the smaller OFR
00-188 point file. It still cannot close MI-419 or be called an eligible M04
inversion case. The reports identify the cesium-vapour sensor at the tip of a
fibreglass tail stinger and give GPS MSL and radar height, but the retrieved
specifications do not establish the three-dimensional lever arm from the GPS
antenna to the magnetometer at each observation. GPS elevation is therefore not
silently substituted for sensor elevation, and radar clearance is not converted
to sensor MSL without a supported sensor-to-radar offset and terrain datum.
The delivered anomaly is already processed, so it also cannot validate a
reproduction of the contractor's upstream diurnal, IGRF or levelling steps.
Use this archive for bounded, provenance-preserving processing/QC only until the
physical sensor trajectory and a suitable field reference are established.
The full-source parser verifies the compressed pin, every row's width, clock,
coordinates and numeric channels, expanded bytes and row count, and only the
documented remote-station missing marker. Its optional ROI export retains the
one-based source row index and all source channels in a write-once CSV with an
audit receipt that carries the provider-link-only rights decision. This is local
acquisition and data QC, not a redistributable artifact or inversion result.

The source-bound command was run on the complete local archive on 2026-12-06:

```powershell
$root = 'E:\_Datos\CAOS_Geophysics'
python data-pipeline/acquire.py --source-id usgs-amargosa-full-1999-local --data-root $root
python data-pipeline/magnetic_amargosa_full.py --data-root $root `
  --bounds 538462 543462 4067437 4072437 `
  --channel levelled_tmi_nT `
  --m03 `
  --output-dir data/derived/magnetic/amargosa-1999-roi-20261206-local
```

It audited all 3,744,904 rows and 569,225,408 expanded bytes, found 444 exact
source line IDs, and wrote 13,231 rows in the half-open 5 km window. An
independent replay of each selected one-based row ID against the compressed
source confirmed the original coordinates, line IDs, levelled channel and
remote-station missing marker for all 13,231 rows; every selected point lies in
the requested bounds. The external CSV SHA-256 is
`d42042e687c70237f7f0ee100ee896ce0d6a0c3661e8186e9aae21155ac737c5`.
The artifact remains outside Git under the configured local data root. The
bundle's `m03-result.json` runs the existing geometric track clustering,
tie-line QC, whole-flight-line holdout and masked Delaunay interpolation on the
selected 1999 rows; each result sample links back to its original full-archive
record number. It retained 11,948 samples in 12 flight tracks and 4 tie tracks.
The contiguous interior holdout comprised complete flight tracks F006–F008:
2,263 samples, 2,262 supported (99.9558%), 23.5111 nT MAE and 32.9714 nT
RMSE. An independent replay from the selected CSV reproduced the row lineage,
coverage and both scores; the result SHA-256 is
`0fca88e2941a48e3ba4a63832cffac1bdaa1d1fff1e344f7b7446909de4173fb`. This is
a measured-data interpolation QC result, not a magnetic inverse or an
independent-site predictive-accuracy estimate. It does not establish the
magnetometer receiver height or M04 field eligibility. Source-derived files
remain local because redistribution rights for the contractor archive have
not been established.

The principal source references are the [USGS survey data index](https://pubs.usgs.gov/of/2001/ofr-01-0145/html/nevcal.html),
the [contractor report](https://pubs.usgs.gov/of/2001/ofr-01-0145/data/amargosa-4230/nevcalrp.pdf),
and the separate [USGS 2000 interpretation report](https://pubs.usgs.gov/of/2000/of00-188/).
The latter describes a cesium sensor at a fiberglass stinger tip and nominal
flight design, but does not supply the missing pointwise GPS-antenna-to-sensor
lever arm either.

## Dependency boundary

A gravity-specific private solver is not a generic magnetic optimizer.
The earlier inspected M02 cpu-3 source has gravity constructor dependencies.
Current cpu-4 candidate source adds certified decrease and bounded selection,
but still imports gravity_forward/gravity_survey_l2 and does not establish an
accepted generic magnetic ABI. No accepted M02 binding is inferred here.
The required composition protocol in algorithms is
a proposal to bind to that accepted core, not permission to copy it or replace
it with the legacy spatial_inverse solver. A released accepted core must supply
the exact binding before inverse source development; all parser, geometry,
oracle and documentation definitions here are independent of that pending pin.

Independent components use actual Choclo 0.3.2; tiny scalar algebra uses portable
Decimal80 direct norms, separately. Sparse images and deterministic regularization
diagnostics are not posterior uncertainty, geological truth or resolution proof.

## Public airborne line-source review: 2026-12-06

Two official USGS line-data releases were reviewed as candidates for the still
open MI-419 field-source gate. Neither is represented as a completed download or
as accepted inversion evidence.

The [Eastern Adirondacks magnetic flight-line release](https://www.usgs.gov/data/airborne-geophysical-surveys-over-eastern-adirondacks-new-york-state)
is the stronger candidate for a regional geological inversion. USGS describes
the Dec. 2015 Goldak survey as draped at a nominal 125 m terrain clearance,
with 250 m traverse-line and 2500 m control-line spacing. Its line catalog
lists projected and geographic positions, radar/barometric/GPS/DEM elevations,
aircraft azimuth/pitch/roll, compensated and lag-corrected magnetic channels,
two base-station channels, leveled/micro-leveled TMI, IGRF and residual
anomaly. The release identifies USGS CC0 1.0 rights and a separate Goldak
survey report. Its metadata states that corrections include aircraft
acceleration, height, heading, attitude, lag, system noise, cultural
interference and diurnal variation, with control-line leveling. The channel
named `RAWMAG` is expressly described as **raw, compensated** TMI; it is not
the untouched magnetometer stream. The observed candidate thus has unusually
useful flight geometry and correction lineage, but a fair inversion still
requires inspecting the actual CSV/report, establishing the sensor location
and observation height from those sources, selecting a physically eligible
field/anomaly channel, quantifying uncertainty, and sealing a spatially
independent whole-line holdout before viewing its values. The 2500 m control
spacing and provider processing may limit local resolution and independent
reproduction; the catalog summary alone cannot settle either.

The [Boulder Observatory UAS test release](https://www.usgs.gov/data/uncrewed-aerial-system-aeromagnetic-test-survey-boulder-magnetic-observatory)
is a distinct processing/repeatability candidate. USGS says it contains raw
and compensated recordings for four repeated test flights; the companion
USGS article describes identical line plans at nominal 25 m and 40 m heights.
The raw-data metadata identifies four CSVs, WGS84 positions and UTC time, and
states that those raw streams are delivered unprocessed. The release is marked
CC0 1.0. Its roughly 150 m test area, purpose (system precision/repeatability),
and repeated coverage make it useful for testing acquisition QC and aircraft
compensation; they do not make it representative regional geology or a
standalone M04 target. A repeated flight is not automatically an independent
geological holdout.

The device's current source data root contains neither candidate release. The
USGS metadata endpoint was readable, but the DOI/file route redirected to
ScienceBase and returned HTTP 403 in this environment. Therefore no survey
CSV, actual field values, row coverage, file hash, or processed artifact was
downloaded in this review. The next data-processing step is to obtain the
Adirondacks files and report through an accessible official mirror, hash the
originals externally, parse all original rows without thinning, and apply the
M04 physical-eligibility checks before selecting a sealed holdout. If the
sensor-height or field-channel contract fails, preserve the result as a
processing/QC case and do not use it for inversion acceptance.

Primary sources: USGS [Adirondacks release and CC0 record](https://www.usgs.gov/data/airborne-geophysical-surveys-over-eastern-adirondacks-new-york-state),
[USGS magnetic line catalog record](https://data.usgs.gov/datacatalog/data/USGS%3A582b9457e4b0c253be072a40),
[USGS Boulder raw-data release](https://catalog.data.gov/dataset/uncrewed-aerial-system-aeromagnetic-test-survey-at-the-boulder-magnetic-observatory-raw-da),
[USGS Boulder raw metadata](https://data.usgs.gov/datacatalog/metadata/USGS.6230bcadd34ec9f19eeaf462.xml),
and Phelps et al., [UAS repeatability and compensation study](https://www.usgs.gov/publications/achieving-sub-nanotesla-precision-multirotor-uav-aeromagnetic-surveys).

## 2026-12-12 refresh: Northwestern New York USGS release

The newer [Northwestern New York 2023–2024 airborne magnetic and radiometric
release](https://www.usgs.gov/data/airborne-magnetic-and-radiometric-survey-northwestern-new-york-2023-2024),
DOI [10.5066/P13XDBR6](https://doi.org/10.5066/P13XDBR6), is a promising
regional candidate that was not present in the 2026-12-06 review. The USGS
release page marks it CC0 1.0. It describes about 38,500 line-km over
approximately 8,845 km², acquired October 2023–November 2024 at nominal 100 m
terrain clearance, with north–south traverse lines 250 m apart and east–west
tie lines every 2,500 m. The USGS reports an unsurveyed Fort Drum airspace gap.
Products include flight-line data, a survey/report, and a contractor archive
containing Geosoft databases and grids. These facts make it a stronger
candidate for an independently partitioned regional case than a small UAS
repeatability survey; they do not establish that its magnetic channels,
observation heights, uncertainty or correction history meet MI-419.

The official USGS Science Data Catalog XML
(`https://data.usgs.gov/datacatalog/metadata/USGS.689d0841d4be021863afc46b.xml`)
was retrievable on 2026-12-12: HTTP 200, 40,891 bytes. It identifies the same
release and DOI. The DOI resolves to ScienceBase item
`689d0841d4be021863afc46b`; the ScienceBase item JSON request timed out after
25 seconds from this device, including with an explicit JSON accept header.
The ScienceBase item and individual-file HEAD route also timed out on
2026-12-12, so no attachment was acquired. Parsing each FGDC `transize` field
from the XML shows that the contractor archive is 4,666.245371 MB, the
contractor report is 3.313088 MB, the line-path shapefile is 1.334689 MB, and
the footprint shapefile is 0.005511 MB. The archive description lists
`2300052_Mag_Survey.csv` and the contractor report/readme among its contents,
but does not provide their individual archive-member sizes. The USGS file
route is therefore a 4.67 GB acquisition; metadata alone does not provide a
verified direct CSV attachment URL. No CSV, archive, report or shapefile was
downloaded; there is no source hash, line coverage, independent holdout or
solver receipt. Do not treat the metadata XML as the magnetic dataset or
report a retrieved file from its listed package contents.

The next M04 data step is still to obtain the individual flight-line file and
original report through an accessible official route without pulling the
4.67 GB archive if possible, inventory exact downloaded sizes and hashes,
inspect the original channel/header and all rows, and determine whether
the acquisition values support an eligible induced-field inverse. If the
release supplies only processed anomaly or insufficient height/error lineage,
keep it as a field-processing/QC case and leave inversion acceptance open.

Additional primary sources: the USGS [release description and CC0 statement](https://www.usgs.gov/data/airborne-magnetic-and-radiometric-survey-northwestern-new-york-2023-2024),
[catalog record](https://data.usgs.gov/datacatalog/data/USGS%3A689d0841d4be021863afc46b),
[catalog metadata XML](https://data.usgs.gov/datacatalog/metadata/USGS.689d0841d4be021863afc46b.xml),
and USGS [ScienceBase API guidance](https://www.usgs.gov/sciencebase-instructions-and-documentation/api-and-web-services).
