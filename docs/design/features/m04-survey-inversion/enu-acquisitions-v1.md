# M04 ENU synthetic acquisitions, version 1

The standalone [generator](../../../../scripts/generate_m04_enu_acquisitions.py)
produces new authored synthetic acquisitions with source IDs beginning
`M04ENU1-`. It does not read historical S2 acquisitions, truth, scores or
receipts. The [coordinate audit](../../../validation/m04-s2-coordinate-audit-2026-12-29.md)
documents the historical convention mismatch.

## Physical convention

Coordinates, prism bounds, magnetization and returned field components use east,
north, up. Inclination is positive down and declination is clockwise from
north. The inducing direction is
`(cos(I) sin(D), cos(I) cos(D), -sin(I))`. Choclo 0.3.2 evaluates each
off-mesh prism directly with magnetization in A/m. The induced contribution is
`chi * F(T) * direction / mu0`. Declared remanence is added in ENU.
The three observables are secondary ENU components, linear TMI and exact
total-field anomaly. The last uses a direct Decimal80 norm calculation.

## Provenance and controls

The fixed PCG64 seed is `731942`. Case and quantity indices select separate
noise streams with SD `0.3 nT`. The generator requires NumPy 2.2.6 and Choclo
0.3.2. It seals geometry before generating measurements. Cases cover induced
bodies, contrast, depth, nonparallel remanence, an incorrectly declared field,
zero physical signal and insufficient line coverage. The coverage case must
fail geometry planning. The null case includes noise. Source IDs include the
case and observable.

Each generation contains a manifest, closed request JSON, original measurement
CSV and separate truth JSON. The manifest records byte counts, hashes, package
versions and the generator hash after newline normalization. Truth includes the
physical and declared fields, body parameters, clean components and noise seed
key. Keep truth separate from fitting and selection. Requests bind the original
CSV bytes by SHA-256. The generator creates a new directory and preserves any
partial output on failure.

## Run

With the pinned pipeline environment and one numerical thread, use a new
directory under `E:/_Temp`.

```powershell
python -B scripts/generate_m04_enu_acquisitions.py --output E:/_Temp/m04-enu1-new
python -B scripts/generate_m04_enu_acquisitions.py --output E:/_Temp/m04-enu1-new --check
```

The second command regenerates in memory and verifies the complete byte set.
The focused tests compare signed ENU components against an independent
far-field dipole formula and check request identity, geometry, null, coverage
and wrong-field behavior. These synthetic controls provide no field qualification,
inversion performance result or method acceptance.
