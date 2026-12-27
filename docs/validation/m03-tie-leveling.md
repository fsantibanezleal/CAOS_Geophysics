# M03 constant tie-line leveling

The optional fit estimates one additive offset per flight line as the mean
flight-minus-tie difference at training intersections. It subtracts that offset
from the flight observations and leaves tie observations unchanged. The caller
selects whole ties for evaluation and a maximum absolute crossing height
difference in metres. Incompatible crossings and flights without training
support are excluded from scoring. A complete CSV export is refused if any
flight has no training support.

The held-out score uses only supported intersections and reports their count
alongside total held-out crossings. The model assumes fixed, reliable ties and
constant offsets. It does not estimate drift, correct height-dependent fields,
or account for correlated crossing errors. Equal recorded heights do not
establish a common elevation datum. Apply only after reviewing source
processing state and measurement references. A lower held-out error does not
establish geological accuracy.

The browser calculates from the M03 crossing diagnostics and exports the
source CSV hash with the fit. The native utility takes a canonical M03 v2
result and writes a new source-hashed JSON receipt.

```powershell
python data-pipeline/magnetic_tie_leveling.py --result E:\_Temp\m03-result.json --heldout-tie T12 --max-height-difference 2 --output E:\_Temp\tie-fit.json
```

Focused browser and native tests exercise held-out isolation, missing support
and height exclusions. These are synthetic controls. Field validation and
provider-specific processing acceptance remain separate.
