# M04 independent field candidate (Andamooka P1282)

Review date 2026-12-27. **Not admitted for M04 inversion.** This is a measured
Australian airborne survey independent of the Frenchman Flat acquisition. Public
licensing and line geometry are documented, but the available metadata does not
establish the uncertainty, inducing field or independent predictive evidence
required by the [M04 contract](../design/features/m04-survey-inversion/contracts.md).
No qualified intake, inversion or field score was produced.

## Source and rights

The [Australian catalogue record](https://researchdata.edu.au/andamooka-airborne-magnetic-line-data/3423987)
identifies Geoscience Australia dataset [143517](https://pid.geoscience.gov.au/dataset/ga/143517),
Andamooka Airborne Magnetic Radiometric and DEM Survey, 2017, P1282. It attributes
copyright to the Department for Energy and Mining, Government of South Australia
and specifies [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Retain
that attribution and identify modifications if derivatives are later distributed.
The catalogue reports 81,874 line-km, 200 m line spacing and 60 m terrain clearance.
Its [NetCDF file](https://thredds.nci.org.au/thredds/fileServer/iv65/Geoscience_Australia_Geophysics_Reference_Data_Collection/airborne_geophysics/SA/line/P1282/P1282-line-magnetic.nc)
is hosted by NCI. The catalogue and file metadata both identify CC BY 3.0.

## Bounded source checks

The THREDDS endpoint returned HTTP 206 for bytes 0–65535 of a reported
454,918,798-byte HDF5 file. The SHA-256 of that prefix was
`6c3f3583d8a62d0fee72c0aae5ded6ecf5106732af5cf42b10cfe048e4ec707a`.
This is **not** a full-file hash. No complete NetCDF download was made.
The [OPeNDAP descriptor](https://thredds.nci.org.au/thredds/dodsC/iv65/Geoscience_Australia_Geophysics_Reference_Data_Collection/airborne_geophysics/SA/line/P1282/P1282-line-magnetic.nc.dds)
returned 878 bytes, SHA-256
`736dd2e91053192c3b5750bc21928232197816f0eaf9015d5791cb891e89637c`.
The [attributes](https://thredds.nci.org.au/thredds/dodsC/iv65/Geoscience_Australia_Geophysics_Reference_Data_Collection/airborne_geophysics/SA/line/P1282/P1282-line-magnetic.nc.das)
returned 18,130 bytes, SHA-256
`743b6ad512b9c08dea6b82b06fd822d2d3127b10860ba6017a3dd03c4caca90b`.
The descriptor declares 11,879,105 points and 1,074 line entries, with line
indices, fiducials, geographic coordinates, GPS height, radar and laser altimetry,
and final tie-levelled and microlevelled magnetic channels. These are declared
dimensions, not an independently counted inventory. The CRS is GDA94 geographic
EPSG:4283. The attributes report median sample spacing 6.9 m and identify the
source as `GADDS_DATABASES/main/sa/GSSA_p1282MAG`.

A bounded ASCII query of points 0–2 returned 813 bytes, SHA-256
`b8c4236253b22081b695f55cd4fb98efdb13e5a22b8456313f1012cf205a62e1`.
All three have line index 0, latitude near −30.426°, longitude near 136.50365°,
GPS height near 183.8 m and microlevelled values 71.68, 71.31 and 70.94.
This checks actual returned values and indexing for three points only.
The query is the descriptor URL above with `.dds` replaced by `.ascii` and
`?line_index[0:1:2],fid[0:1:2],latitude[0:1:2],longitude[0:1:2],gps_height[0:1:2],magnetics_final_tielevelled[0:1:2],magnetics_final_microlevelled[0:1:2],line[0:1:2]`.
Response hashes identify the observed responses and may change with server metadata.

## Eligibility decision

| Requirement | Evidence and gap |
| --- | --- |
| Rights | CC BY 3.0 with South Australian attribution, as above. |
| ENU geometry | Geographic GDA94 and a GPS height channel exist. No verified vertical datum or documented transformation into a common metric ENU frame was established. Degrees cannot be passed as metres. |
| Field and processing | The catalogue describes processed TMI and the file distinguishes tie-levelled and microlevelled values. The available metadata does not establish the exact correction sequence or a source-bound uniform inducing-field magnitude, inclination, declination and epoch. |
| Uncertainty | The descriptor contains no per-point uncertainty or covariance channel. A magnetic channel range or sample spacing cannot supply measurement noise. |
| Independent holdouts | Line identities permit a prospective blocked split, but no independently reserved acquisition or holdout untouched by provider levelling was established. Final levelled channels can share information across lines. No blind predictive score was computed. |

Admission requires source-specific acquisition and correction documentation,
defensible noise and vertical/field metadata, and an evaluation design that
accounts for shared levelling and spatial dependence. Seal whole-line or
separate-acquisition holdouts before fitting and preserve the full original
inventory and transformation lineage. Do not invent errors, field angles or
geological truth to make this candidate pass.

## Additional USGS screen

The independent [Great Sand Dunes and Poncha Springs release](https://doi.org/10.3133/ofr20091089)
provides [Poncha line format metadata](https://pubs.usgs.gov/of/2009/1089/downloads/linedata/ps_linedatainfo.TXT)
and a [line archive](https://pubs.usgs.gov/of/2009/1089/downloads/linedata/ps_linedata.zip).
The downloaded archive was 31,422,374 bytes, SHA-256
`1a1733325160f30c4b8fb74c6bae0f949f104f08849d0f4ad5e97932105df681`,
stored outside the checkout at `E:/_Downloads/USGS-2009-1089-ps_linedata.zip`.
It contains `linedata_poncha_springs.XYZ` (126,427,693 uncompressed bytes).
The format lists NAD27 and WGS84 coordinates, GPS ellipsoid height and correction
channels. The [operations appendix](https://pubs.usgs.gov/of/2009/1089/downloads/report/appendix1.pdf)
reports compensation, diurnal correction and traverse/control levelling.
The Poncha FOM noise envelope of 0.12 nT is an instrument test, not per-reading
uncertainty. Control lines participated in levelling, so they cannot be assumed
blind. A source-specific redistribution grant for contractor content and the
remaining M04 field/noise requirements were not established. No intake was added.

## Poncha original custody inventory

`data-pipeline/magnetic_poncha_custody.py` now verifies the pinned USGS archive
and streams its single original member. The full 126,427,693-byte member
contains 362,257 records across 104 distinct line IDs. All records had a
parseable line ID and passed the geographic and height sanity checks. The
inventory retains original-byte hashes by line and geographic ranges. A fixed
hash rule reserves 21 whole line IDs before any scoring. Line IDs are grouped
across the entire file to avoid splitting repeated IDs.

The member SHA-256 is
`2131cadc72381d802707e88d8962192479c94842840e32049e85aa46b47d241e`.
The write-once inventory is retained in
`E:/_Temp/geophysics-poncha-custody-20261229.json` with SHA-256
`80119117ade11d4c50695f56635b10219b786159cfb60cf4421ea86d758ddb9b`.
Three focused tests passed. Reproduce with
`python -B data-pipeline/magnetic_poncha_custody.py --archive <pinned-zip> --output <new-file-under-E:/_Temp>`.
The [USGS format specification](https://pubs.usgs.gov/of/2009/1089/downloads/linedata/ps_linedatainfo.TXT)
defines the fixed-width geometry and magnetic channels.

The custody result does not establish an independent predictive holdout.
Provider levelling may couple lines. Contractor rights, sensor location,
vertical datum, inducing field and observation covariance still require
qualification. No magnetic values were decoded for scoring and no inversion
was performed. Field eligibility remains false.
