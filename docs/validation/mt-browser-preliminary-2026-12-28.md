# Local EDI screening and exploratory inversion

The Experiments workbench accepts an original EDI of 128 bytes to 5 MiB.
The browser runs the repository's strict raw-block reader in a disposable
Pyodide worker. The user supplies units, time sign, variance convention and
rotation handling. Conflicting declarations and unsupported blocks are refused.
The original SHA-256 and scientific source hashes accompany the result.

The screen evaluates diagonal and conservative antisymmetry weighted RMS.
Its threshold is 3 for each statistic. Passing is necessary for the bounded
1D experiment and cannot establish geological dimensionality. The independent
mt-metadata parser is not available in this browser lane. An official M05/M06
receipt requires the separate authenticated pipeline and parser agreement.

For 12–64 frequencies and a passing screen, the exploratory inverse fits
one or two layers with fixed thickness. Every fifth frequency in sorted order
is withheld. Three starts are compared using training objective only. The
selected model is evaluated on withheld frequencies. A half-space baseline,
regularization sensitivity and, for two layers, thickness sensitivity are
recorded. The conditional bootstrap uses 20–40 independent Gaussian noise
draws with fixed marginal uncertainties and thickness. Intervals exclude
structural and correlated-noise uncertainty. No field truth is inferred.

The focused Python test recovers the independent analytic 100 Ωm half-space
control and checks invalid parameter rejection. The focused browser journey
checks screening, inversion, export and malformed input. These checks cover
the local exploratory lane only. They do not establish independent parser,
field, host, or full product acceptance.
