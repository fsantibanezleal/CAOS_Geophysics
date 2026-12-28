# M01 local scientific dispatch

The authenticated jobs route reserves the physical request and stage before
the worker claims it. The worker holds the existing writer and processing
guards through execution, sealing, intent installation and publication. M11
retains its own dispatch path. Legacy workers cannot claim M01 physical jobs.
Corrections may produce another corrected dataset. Transform requires a
verified correction parent and may publish a scientific non-pass verdict.

The default assembly has no scientific supervisor. It refuses M01 admission.
The Linux x86-64 local backend is explicitly opt-in through
`PhysicalAssembly(..., scientific_supervisor=..., allow_local_science=True)`.
It requires an independently pinned local descriptor and approved manifests.
No environment variable, HTTP request or default service configuration enables
it. Local opt-in is not production host admission.

`PinnedLocalScientificAuthority` accepts an absolute descriptor path and its
independently supplied SHA-256. The canonical JSON descriptor has schema
`geophysics.local-scientific-runtime/v1`, purpose `local_scientific_only`,
an absolute `python` path, `python_sha256`, `launcher_sha256`,
`child_sha256`, and `methods` mapping each allowed method ID to its registered
manifest SHA-256. The descriptor must be a private, single-link regular file
owned by root or the current user. The descriptor digest binds the local
receipt. Its location and pin must come from the local operator, never an HTTP
request. The fixed child independently checks its scientific source and package
versions.

The local launcher applies address-space, CPU, file-size and descriptor limits
and a Linux x86-64 seccomp filter denying process creation and further exec.
The supervisor bounds captured logs, monitors wall time and cancellation,
reaps the child using wait4, checks resource results and verifies the closed
stage inventory. It does not establish cgroup accounting, a separate compute
identity, filesystem isolation or production host qualification. Use only
trusted local source and an operator-controlled runtime. A failed or
interrupted stage remains charged for custody reconciliation.

The HTTP integration test runs the actual scientific child with portable
custody transport. Its Linux variant exercises the local native backend and
measured child resources. Portable fixture telemetry is not host evidence.
