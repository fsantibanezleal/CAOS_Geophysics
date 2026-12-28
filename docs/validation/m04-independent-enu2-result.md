# M04 independent ENU2 predictive result

The [prospective protocol](../design/features/m04-survey-inversion/independent-enu2-protocol.md)
was committed before generation. The new authored synthetic acquisition used
512 receivers, 16 lines, two induced prisms, a 192-cell mesh and 0.3 nT
independent Gaussian noise. The source-bound geometry and partition were sealed
before values were generated. The development grid selected `beta-10-l2`;
the final development refit was frozen before the reserved rows were scored.

| Metric | Frozen model | Zero model |
| --- | ---: | ---: |
| Outer rows | 128 | 128 |
| RMS, nT | 0.420941 | 37.764597 |
| Noise-normalized RMS | 1.403137 | 125.881989 |
| Weighted data objective | 252.0055 | 2028323.2039 |

The model passed the predeclared screen of normalized RMS at most 3 and lower
weighted misfit than the zero model. All 24 L2 fits converged. Of 24 sparse
fits, 11 converged, 12 failed the inner line search and one reached the IRLS
iteration cap. Incomplete candidates were excluded. The result is a positive
synthetic control for this representable induced geometry. It does not
establish field validity, uniqueness, general predictive acceptance or online
admission. The ENU2 outer partition is now consumed.

The historical S2-A result remains negative. Its aggregate outer RMS was
20.64966 nT versus development RMS 1.29865 nT. The
[separate coordinate audit](m04-s2-coordinate-audit-2026-12-29.md) demonstrated
a historical reflected-frame error on independent signed controls. The
historical outer receipt contains aggregate metrics only, so the error's
contribution to that score cannot be quantified or attributed. No S2-A
observations were rescored or used to tune ENU2.

## Retained evidence

The study directory is
`E:/_Datos/CAOS_Geophysics/research-runs/m04-enu2-independent-20261230`.
The write-once outer receipt is in the shared `m04-exact-outer` registry.

| Artifact | SHA-256 |
| --- | --- |
| Design | `d2efebc66dcde39b11766ab40748e6b2aab404c4dcd47752686a515d67633ce1` |
| Acquisition receipt | `53ad1eafc129f71bc0b3c64479f345b57bb2c9b6e831619c10e28e89412a6ac9` |
| Request | `815c1b790ca8dc49f2902e2bdbea863701505cf324de78a705fd7b66ac710f12` |
| Matrix | `efe85f2deb87602eff220417d90add1c5498b0d1b229827fd1c464c27ca31084` |
| Frozen refit | `f26ec52cae6d8864c476b078716e989765c9526b4e09327c79589c69b34de888` |
| Frozen model | `a6bd4a8a25996b49c2613b5e7312d9b499fa680033f1cf604f317c1c1b933fe1` |
| Outer result | `0a267d8aba9bc06a54aa753c4b1c1ef54ad22a45f89eb63ea90e6349d2eab0f0` |

The outer receipt integrity hash was verified after execution without
recomputing the score. Field eligibility remains open, including independently
documented uncertainty, inducing field, corrections, rights and withheld
acquisition provenance.
