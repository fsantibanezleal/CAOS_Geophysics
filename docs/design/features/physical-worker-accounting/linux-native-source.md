# Linux native accounting source

The private C primitive in `scripts/native/physical_accounting_linux.{c,h}`
implements the bounded counter-source portion of I03. It reads `cpu.stat`
relative to a retained directory FD, checks the supplied device/inode and
cgroup v2 filesystem, and rejects errors without modifying the output.
The caller owns the FD and must prevent concurrent close or reassignment.
The caller must independently establish the approved context and fresh,
exclusive group identity; matching an inode does not establish authority.

The parser accepts at most 4096 bytes, 32 lines and 64 bytes per key.
It requires an exact selected registry: the three CPU fields, those fields
plus the three CFS fields, or those six plus both burst fields. Unknown,
missing and duplicate fields reject. A deployment must independently pin
the registry to the reviewed kernel. Native values remain in microseconds;
the charge is the checked signed 64-bit nanosecond conversion of
`max(usage_usec, user_usec + system_usec)`. Native skew remains visible.
The ordering check rejects decreases of any component and inconsistent
derived values. The controller must separately validate identity continuity,
timing and subcounter skew, stop at the threshold, and enforce final budgets.

Focused tests compile the source with warnings as errors and exercise
synthetic records, overflow, ordering and rejection of a non-cgroup FD.
On Linux run `python -B tests/worker_accounting/test_linux_native_accounting.py`;
set `CAOS_NATIVE_TEST_TMPDIR` to the approved external temporary directory.
No test creates or modifies a cgroup or launches science.

This source does not implement clone3, credential transitions, kill/reap,
manager death handling, receipt durability, or platform admission. The
source tests do not qualify a host, prove counter visibility or timing, or
close the actual-platform I03/I04 gates. Those require the separately
reviewed launch context and independent OS evidence. No privileges or
host configuration are changed.
