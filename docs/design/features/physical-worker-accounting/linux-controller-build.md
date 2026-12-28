# Linux native build and ABI check

The private Linux launch, accounting and drain primitives can be compiled together
with `python3 -B scripts/build_physical_linux_native.py --output <new-directory>`.
Run on native Linux x86_64 with an existing `/usr/bin/cc` and Linux UAPI headers.
Choose a new directory outside the checkout. For WSL, use an existing session
temporary location under `/mnt/e/_Temp`. The build never installs dependencies.

The script verifies the fixed source manifest before compiling a layout-only
probe and a shared library. It normalizes CRLF to LF for source hashing and
compilation. The manifest pin is SHA-256 of the sorted, compact JSON map of
source names to SHA-256 hashes. The build record includes the recipe and compiler
identities, checked layouts and constants, and the library digest. Changing any
pinned source requires explicit review and a new pin. The compiler and system
headers remain separate build inputs and are not authenticated by the source pin.

The focused tests compile and check the ABI, reject modified sources and malformed
probe output, and exercise invalid context only. They never create a cgroup,
transition credentials or launch a scientific process.

## Integration boundary

The library exposes private primitives, not a complete controller or admission
service. The quickest integration prerequisite is a verified ABI and exact source
identity. Actual launch still requires an independently reviewed existing
delegation, distinct compute credentials, denied migration/control authority,
and a proven manager death backstop. No such context is supplied by this build.
The controller must also implement the specified observation, termination,
reaping, final-read and receipt protocol before admission. Runtime remains CLOSED.
