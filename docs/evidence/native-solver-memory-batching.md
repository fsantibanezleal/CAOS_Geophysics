# Native solver memory batching

## Scope and measurements

The synthetic maximum controls in `scripts/qualify_profile_dimension_boundary.py`
use 512 electrodes / 4,096 ERT rows and 1,024 sensors / 4,096 travel-time
picks. They contain no provider observations. Measurements below are local
Linux/WSL probes with the pinned native environment, one CPU, a 2 GiB memory
limit and no swap. They do not establish VPS admission.

Before batching, the ERT probe exceeded the memory limit during native
numerical geometric factors. Travel-time exceeded it during the first inverse.
The native travel-time Jacobian allocates paths for the Cartesian product of
unique shots and receivers. The native operator also defaults to eight workers
even with the global OpenMP thread count set to one. The workers copy the graph.

With the worker limit and travel-time batching, the maximum travel-time probe
reached 1,421,709,312 bytes peak and hit the 360-second runtime limit before
the complete inverse returned. The ERT factor probe reached 1,515,307,008 bytes
and hit the same limit before factors returned. That ERT probe preceded the
batched SR inverse implementation. Maximum-size end-to-end acceptance remains
unverified for both methods.

Two additional 75-second, 2 GiB diagnostic probes captured Python stacks
at 20-second intervals. ERT was in native `forward.calculate` during
numerical factors. Travel-time was in native `response` during the first
inversion. These diagnostics also timed out. They identify the active
operations without establishing the number of completed blocks or iterations.

## Implementation and equivalence

ERT uses at most 32 measurement rows per native factor, SR response and
Jacobian block. Sensor anchors retain the original minimum and maximum
distances used for Fourier quadrature. The full-survey mesh, measurement
order, geometric factors, weights, SR operator, regularization and held-out
quality gates remain in use. The assembled native Jacobian has a 512 MiB
allocation guard. This is not a bound on the entire native process.

Travel-time uses the native Dijkstra derivative on at most 32 shots and 2,048
shot/receiver combinations per block. Rows are scattered back to their original
indices. The original model, graph, cell mapping, response and inversion
settings are retained. The full response still uses the native rectangular
distance table, bounded by the admitted sensor count. Both operators explicitly
limit native workers to one.

Focused native tests compare numerical factors on flat and topographic meshes
with several block sizes, ERT SR forward/Jacobian values and inverse outputs,
and travel-time inverse models, responses, coverage and Jacobians against
unbatched native references. The ERT inverse comparison uses tighter tolerances
than its existing 2% repeat contract. Topographic SR and full/partial survey
switches are covered. These tests establish equivalence on the tested small
fixtures only.

Run the native tests in the pinned environment with
`python -B -m unittest discover -s tests/numerics -p "*native_batches.py"`.
Maximum-size runtime and memory qualification, including the complete ERT
inverse with the batched SR implementation, remains open. No production
cutover or scientific acceptance is implied.
