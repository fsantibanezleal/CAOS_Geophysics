# Fresh acquisition diagnostic v2

Version 1 is retained at commit `ee21f2c3`. Its positive control failed, so
all three screens were inconclusive. Inspection of Choclo 0.3.2's API shows
that v1 incorrectly negated the upward coordinate and used downward prism
bounds with upward magnetization. Its numerical outcomes cannot establish
induced model failure. The original design and result remain in
`E:/_Temp/geophysics-m04-fresh-20261229-v1/`.

V2 corrects the Choclo interface to use ENU for coordinates, prism bounds,
magnetization and returned components. A far-field dipole control checks the
sign convention independently. A second acquisition is declared in the script
with different mesh, line spacing, field, bodies, held lines and noise seed.
These changes provide fresh synthetic evidence after v1 was inspected; they
are not fitted to its scores. The original screen and solver settings remain.
Before certificate evaluation only, project numerical bound roundoff onto the
box and reject projections greater than 1e-12 in scaled q units. The projected
gradient is evaluated on the projected model.

The v1 inspection also found that the historical S2 generator labels its
Choclo coordinates as east/north/down. That convention needs a separate review
against the Choclo API before relying on physical interpretation of S2. No
S2 data or result is regenerated, modified or used to choose this experiment.

All other scope, field qualification, thresholds and interpretation rules are
as in the [v1 protocol](fresh-acquisition-protocol.md). V2 remains synthetic;
it cannot close the field or production solver gates. Run once into a new
directory under `E:/_Temp` after committing the design and code.
