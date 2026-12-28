# Poncha independent custody replay

The [read-only verifier](../../scripts/verify_m04_poncha_custody.py) checked the
retained USGS archive against the pinned [custody inventory](../research/m04-andamooka-candidate.md#poncha-original-custody-inventory).
It independently streamed the original member and reproduced all line byte
hashes, record counts, geographic ranges and reserved line memberships.
Magnetic columns were hashed as opaque bytes and were not scored.

| Identity | SHA-256 |
| --- | --- |
| Archive | `1a1733325160f30c4b8fb74c6bae0f949f104f08849d0f4ad5e97932105df681` |
| Original member | `2131cadc72381d802707e88d8962192479c94842840e32049e85aa46b47d241e` |
| Retained inventory | `80119117ade11d4c50695f56635b10219b786159cfb60cf4421ea86d758ddb9b` |

Verified 362,257 rows, 104 line IDs and 21 reserved lines. The reserved
membership is a custody convention and has no independent predictive status.
No inversion or field score was produced. Rights, inducing field, vertical datum,
uncertainty and provider levelling dependence remain unresolved.

Reproduce using the original retained files, without modifying either one.

```powershell
python -B scripts/verify_m04_poncha_custody.py --archive E:/_Downloads/USGS-2009-1089-ps_linedata.zip --report E:/_Temp/geophysics-poncha-custody-20261229.json
```
