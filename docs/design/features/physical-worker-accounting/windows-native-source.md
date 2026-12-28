# Windows native source primitive

This bounded I02 source unit adds `scripts/native/physical_accounting_windows.c`
and its private header. It does not activate a worker, register a platform
profile, change credentials, provision a host, or authorize scientific execution.
Read the [design](design.md) and [contracts](contracts.md) for the complete
controller and evidence requirements.

## Source boundary

- Create an unnamed, noninheritable job with kill-on-close and a 32-process
  limit. Reject a controller already in a job, since this primitive cannot
  establish an approved ancestor chain.
- Create the fixed executable suspended using `PROC_THREAD_ATTRIBUTE_JOB_LIST`
  and an explicit three-pipe handle list. No create-then-assign or breakaway
  fallback is available. Verify membership and limit readback before resuming.
- Read cumulative job user and kernel ticks, including terminated members.
  Convert to nanoseconds with checked signed arithmetic and reject regressions.
  Preserve active, total and limit-terminated process counts separately.
- Stop the whole job, retain its handle for counter reads, and expose a
  nonblocking root-exit check. A failed gate makes resume unavailable and
  attempts termination. Disposal is an abort path, not a drain receipt.

The caller must own the object exclusively on a dedicated single thread. Launch
arguments and pipe handles must come from an independently validated fixed
profile, never from a client. The primitive uses the caller's token and default
object security. It cannot establish denial of handle duplication, brokered
execution or external policy mutation. **Do not resume production science** until
the exact credential, ACL, ancestry and broker controls have been independently
qualified. No runtime integration is provided.

## Local checks and remaining gates

The focused Windows x64 unittest compiles the source with an existing MSVC
toolchain into a temporary directory under `E:\\_Temp` (or the explicit
`CAOS_NATIVE_TEST_TMPDIR`). Compile-time assertions cover selected SDK sizes
and offsets. Tests exercise checked conversion and ordering. The suspended
launch and retained-descendant test requires a controller outside any job;
it is skipped when the test runner has an unqualified ancestor job.

The full platform gate remains CLOSED. Independent evidence is still needed for
the exact credential and job-chain policy, no-escape and last-handle death
controls, real lifetime accounting and isolation, timing/visibility/kill bounds,
three spaced stable final reads, root/descendant drain, observer and stream
bounds, receipt durability and release. The caller must enforce the 20 ms
observation gap, 2 s drain deadline and fixed lane budgets. Job limits do not
provide a hard combined CPU ceiling, a thread cap, or RSS enforcement.
