# M01 Linux qualification boundary

`qualify_m01_linux_trace` replays the existing physical accounting protocol
against an expected M01 attempt, runtime, source, profile and controller
identity. It accepts only a clean Linux trace, matching receipt and release
acknowledgment. Its result always denies runtime authorization and native
containment verification. Supplied containment assertions are not OS evidence.

The native [lifecycle](../../scripts/physical_linux_lifecycle.py) and
[counter](../../scripts/physical_linux_counter.py) primitives retain native
handles and enforce ordering. Their callers must establish exclusive delegation,
credential isolation, adopted-child reaping and durable receipt storage. The
[profile guardian](../../scripts/profile_linux_supervisor.py) is scoped to its
own service and custody protocol. It supplies no M01 host admission. The
[accounting contract](../design/features/physical-worker-accounting/design.md)
requires separate actual-platform evidence for containment, timing, visibility,
failure recovery and resource bounds.

No production M01 supervisor is installed by this adapter. Qualification of
the actual host, trusted native controller and guardian, runtime closure and
durable recovery remains open. No host was launched or activated.

The focused tests in `tests/worker_accounting/test_m01_linux_qualification.py`
use synthetic protocol traces. They cover both lanes, identity mismatches,
wrong platform, missing samples, invalid drain and release, and bounds.
