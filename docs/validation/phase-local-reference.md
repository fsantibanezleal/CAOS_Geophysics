# Local phase-reference comparison

The M13 browser trace JSON may include an optional `analyst_reference` object
with `P` and `S` times in seconds relative to the window start, and a nonempty
`source` identifying the analyst log. Either time may be null. At least one
must be present, both must be inside the 60-second window, and P must precede
S when both are present. These references never enter inference or selection.

The linked plots show reference markers and the comparison table reports
signed pick-minus-reference times. The matched export retains the reference
source, original file hash and normalized input hash separately. Local model
and analyst provenance remain user declarations. The references do not
establish ground truth or field accuracy.

The focused browser contract and export tests cover valid references,
out-of-window values, reversed arrivals and missing provenance.
