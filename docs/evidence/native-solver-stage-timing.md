# Native solver stage timing

## Limits and scope

The supplied-profile worker has a 600 s wall limit, 2 GiB memory limit,
64 MiB scratch limit and a 1,000,000-byte source limit
(`app/profile_contract.py`). The Linux guardian adds 30 s for shutdown.
The 750 s limit in `scripts/qualify_profile_dimension_boundary.py` is an
external synthetic qualification timeout, not a production worker budget.
The fixture combines 512 ERT or 1,024 travel-time sensors with 4,096 rows.
The parsers admit those sensor counts but do not impose a general 4,096-row
limit. File size and method-specific grammar also apply. Passing a synthetic
stress fixture alone would not establish performance on every admitted survey.

## Measured bottlenecks

The original source-bound host controls at `650ceb13` timed out at 750 s.
The original receipts remain in
[ERT](native-solver-650ceb13f02d-ert_ohm.json) and
[travel time](native-solver-650ceb13f02d-traveltime_sgt.json).
They are not superseded by the local measurements below.

Local probes used the deterministic fixture generator, Linux systemd scopes
with 2 GiB memory, no swap, 100% CPU and a 90 or 120 s wall limit, and one
OpenBLAS thread. These are local measurements, not new host admission receipts.

- ERT mesh construction took 0.156 s. The first two 32-row numerical
  geometric-factor calculations took 18.524 s and 18.209 s. The third was
  still running at the 90 s stop. The inverse and sensitivity runs also
  require separate calculations.
- A 64-row ERT factor calculation took 30.355 s with peak RSS
  2,083,688 KiB. A 128-row attempt hit the 2 GiB scope limit and was killed.
  The production batch remains 32 rows. No analytical flat-earth substitute
  was introduced for the topography-aware numerical factor.
- The original travel-time native forward calculation did not finish within
  90 s. Sparse graph distances and path sensitivities replace the native
  all-pairs workspace. In the bounded probe the first forward call took
  3.771 s and the first Jacobian 1.653 s. Subsequent calls took approximately
  1.2 s and 1.5â€“1.8 s respectively.
- An initial sparse run was killed by the 2 GiB limit during the third
  inversion after two completed inversions. The follow-up releases prior
  manager cycles before each inversion and avoids a self-referencing Jacobian
  closure. The follow-up completed the full stress pipeline in 71.156 s at
  1,573,664 KiB peak RSS, with scientific status `not-converged`. This is a
  runtime completion, not scientific acceptance. No stopping or quality
  thresholds changed.

## Equivalence and bounds

`tests/numerics/test_traveltime_native_batches.py` compares native and sparse
responses, Jacobians, inverted velocities and ray coverage, including a
nonuniform model, topography and interleaved rows. Forward and Jacobian
comparisons use 1e-10 relative tolerance, and inversion comparisons use 1e-8.
The graph preserves the native cell-clique edge lengths and minimum
slowness mapping. Equal-cost paths can have multiple valid derivatives, so
native agreement on these fixtures is not proof for every geometry.

The sparse implementation limits simultaneous source arrays, graph edge
construction to 3,000,000 cell edges, and packed Jacobian triplets to
512 MiB. The worker's memory and wall limits remain authoritative.
No production deployment or host requalification is implied by these probes.

## Reproduction

The trace helper emits bounded stage samples to stdout. Run it in a Linux
resource-limited scope with the pinned scientific environment and an
existing scratch directory outside the checkout. For example, from the
repository root with the environment variables set to local paths

```sh
systemd-run --user --wait --pipe --collect   -p MemoryMax=2G -p MemorySwapMax=0 -p CPUQuota=100% -p RuntimeMaxSec=120   env HOME="$SCRATCH" TMPDIR="$SCRATCH" MPLCONFIGDIR="$SCRATCH/mpl"   PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1   "$PYTHON" -B scripts/trace_native_solver_stages.py   --method traveltime_sgt --scratch "$SCRATCH"
```

Use `ert_ohm` for the ERT fixture. A timeout or OOM is a failed probe and
must be retained as such. The helper does not replace the protected host
qualification procedure.
