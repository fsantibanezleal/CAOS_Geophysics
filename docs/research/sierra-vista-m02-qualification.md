# Sierra Vista gravity candidate for M02

Reviewed 2026-12-28. The [USGS data release](https://doi.org/10.5066/F7SQ8XHX)
is marked CC0 on the [USGS release page](https://www.usgs.gov/data/gravity-change-2014-2015-sierra-vista-subwatershed-upper-san-pedro-basin-arizona).
The [2016 report](https://doi.org/10.3133/ofr20161155) describes the 2015
network adjustment and GPS survey. The report describes 68 gravity stations
collected; the downloaded shapefile has 58 records. These counts describe
different inventories and are not interchangeable.

## Retrieved evidence

The [ScienceBase item](https://www.sciencebase.gov/catalog/item/56895bfce4b0e7594ee76499)
lists the following original files. The three pinned files matched the
catalogue MD5 and the SHA-256 below. The local copies are outside Git.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| DBF | 28464 | dcef16d72adc634b5f077b0c5c2fbec026f984c65aa8706b5dd3f9fa234ae371 |
| SHP | 1724 | 8b1307a0e4ba186189ad8bd907274519af9af9762ae4ccb68d95ebc5675a87f1 |
| PRJ | 155 | 0e36588440753f24a2599ba58555ad94c942d2bbae422bca3f8885451bf5bc30 |

The [DBF](https://www.sciencebase.gov/catalog/file/get/56895bfce4b0e7594ee76499?f=__disk__87%2F48%2Fad%2F8748adbb169ef5a0062f021274d96fc2bbafa7bf),
[SHP](https://www.sciencebase.gov/catalog/file/get/56895bfce4b0e7594ee76499?f=__disk__95%2Fb3%2F9f%2F95b39f281f68093a30e55cfbe399ea528d93feda)
and [PRJ](https://www.sciencebase.gov/catalog/file/get/56895bfce4b0e7594ee76499?f=__disk__52%2Fbc%2F6c%2F52bc6ce2d60c0163f3ff8b526debf325b33b438e)
are bound by the adapter. The [FGDC XML](https://www.sciencebase.gov/catalog/file/get/56895bfce4b0e7594ee76499?f=__disk__d5%2F37%2Fc0%2Fd537c0dba9b2b71d325133cb2c97c190acb7a82d)
returned 16378 bytes but MD5 7fa4000164a9e752c9ea1d4bbe623af0 differed
from the catalogue's 41b498d01b841c577488955486986f16. Its observed
SHA-256 is 1d1777c13fe2a4776807ca7e4adbf1d08b7245ac7e16d64aa14cd597090327e4.
It was retained separately as unverified; the cause of the discrepancy is
unknown. Its attribute descriptions were inspected as leads only. The report
and verified PRJ independently support the reference-frame description.

## Independent checks and limitations

The DBF contains 58 unique station names, 2015 adjusted gravity and positive
standard deviations. The 2015 SD range is 3.2 to 8.1 microGal. The source
also gives 2014 values and change, with change SD 4.0 to 10.0 microGal.
The maximum discrepancy between the rounded change and the difference of
the two gravity columns is 0.100001 microGal. The maximum difference
between the reported change SD and the quadrature of annual SDs is
0.095332 microGal. These checks test arithmetic consistency, not accuracy
or independent errors.

The report specifies NAD83(2011) epoch 2010.00 horizontally and the GRS80
ellipsoid vertically. Height ranges from 1245.721 to 1523.665 m and Height_Er
from 0.015 to 5.0 m. The report identifies nine stations with handheld GPS
and ant3 with earlier network-adjusted GPS. At ant3, SHP and DBF coordinates
differ by up to 0.000064 degrees; the adapter preserves both and flags the
difference. Do not silently choose one geometry. Height uncertainty is not
gravity SD. No station-level covariance is provided by this adapter.

## SI-018 decision

This is a promising measured candidate, with network-adjusted gravity derived
from relative and absolute observations. It is not an admitted M02 survey.
The [M02 contract](../design/features/m02-survey-l2/contract.md) requires a
processed gravity anomaly, declared reference and normalization, metric
receiver geometry, a surface/mesh contract, fixed background and traceable
error model. Absolute adjusted gravity is not an anomaly. Review normal gravity,
height and terrain corrections, receiver-to-surface offsets and a defensible
surface before deriving an anomaly. Do not apply already removed drift or
network adjustments again. Network-adjusted marginal SDs do not establish
independent diagonal errors; obtain covariance or justify a reviewed error model.
Resolve station geometry differences and heterogeneous GPS quality. Then seal
spatial holdouts before selecting mesh or regularization and compare alternative
models on matched partitions. No field inversion or automatic acceptance is
claimed.

## Reproduce

Place the three verified original files in one external directory using their
USGS filenames. Run

```powershell
python data-pipeline/sierra_vista_gravity_qc.py --source-dir <external-directory>
python -m pytest tests/data/test_sierra_vista_gravity_qc.py
```

The adapter exposes original attributes and point geometry separately through
`load_candidate`. The CLI reports aggregate QC only and always leaves
`modelling_eligible` false. The tests use synthetic fixtures. The actual
58-record run was checked separately. No raw survey files are committed.
