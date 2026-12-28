# Profile accounting and dimension controls

The accounting implementation is at `3edba08a`. Its 79 focused tests passed.
An isolated DynamicUser probe executed parent and child CPU work with a
64 MiB private tmpfs. The pinned supervisor SHA-256 was
`95e5a33603869eda18dda34594d157bd051978097803d23e895df29ec0e40a9b`.
The final systemd unit counter was 823,017,000 ns. Thirty-seven scratch
samples observed a 65,536-byte peak. The unit was stopped and its private
mount removed. This is a counter probe, not a scientific distribution.

The existing isolated scientific lane remains bound to
`cbb6337d13f283afb2e253da0fab8a3ce709e3f895e3ee31a023ca6bcd9eefb0`.
The new accounting code was not installed in that lane. The prior 40-job
receipt does not acquire CPU or scratch samples retroactively.

## Maximum online dimensions

The initial `16bdf7f0` grammar-maximum fixtures exceeded the online
4,096-row envelope and returned 413 before solving. The corrected
`6ae2ce34` fixtures cover 512 ERT electrodes or 1,024 traveltime sensors
with 4,096 measurements. Four focused local fixture and admission tests passed.
The inputs are synthetic stress controls, not field observations.

The ERT control reached the isolated solver and was killed by the 2 GiB
cgroup limit. Job `d7c92cb6-2b34-4cfc-b986-66b40810b71c` retained
custody receipt SHA-256
`596e70446e2980e9657fcad226fd8449cb4e0de5962d29f7de5d076a1bd3f66d`.
The kernel memory peak was 2,147,483,648 bytes with `oom_kill=1`;
the sampled scratch peak was 8,192 bytes. Extinction was proved and the
guardian completed. No successful result or original re-verification was
claimed. The outer control receipt
`control-5029b2fc-dimension-ert_ohm-0bf1b61164bd.json` has SHA-256
`2255d98e6852dd8a0da453ce0cb3379750217dd12ebd4e61700db6b617169003`.

The traveltime attempts exited before creating an asset or job. Their outer
receipts have SHA-256 `923701fd397ec8b51e175ff99bd332ffce708976c5c82eb7812b257475d589ce`,
`114edb1e26578158bf30b4d637ea418a761ff90297669fd2a16523e15d8729ab` and
`c9646bb7714c39207e7db095f4cf8e7c5ebb95cc7965afa74fed5a66df0b5313`. Startup refused the preserved ERT
`.job-staging` entry. The exact failed job was then archived under the
worker lock using `recover_job`, with its state unchanged. The revised
driver records fixed stages and archives failed jobs before returning.

After the exact ERT archive was recovered, the traveltime control ran.
Job `f6c09590-b558-4d9d-abf0-9c1940521fbc` failed after 23.578 seconds.
Its kernel memory peak was 2,147,483,648 bytes with `oom_kill=1` and
8,192 bytes sampled scratch. Extinction and guardian completion were proved.
The failed job was archived under the worker lock without changing its state.
The custody receipt SHA-256 is
`017783f0c95c08cb6e45105a7246db4a38c06cf7d94a03f8638cee16f71ba63e`;
the outer receipt SHA-256 is
`e90c3fdf1881e56fb24884e13d91975d66360328939df1476c4e5df2484408fb`.
The failed-unit CPU recording change is source-level only and was not
present in these historical scientific receipts.

The `dd8211f2` supervisor was separately exercised on a small isolated
DynamicUser process that exited with status 2 after parent and child CPU work.
The retained failed-unit counter was 428,519,000 ns, and 18 scratch samples
observed 65,536 bytes. The supervisor SHA-256 was
`9475c9d0b621850961da8c8ca73a0c0a8162a70b37567fdb79fd5539845012f3`.
The transient unit and private mount were removed. The 82 focused accounting
tests passed. This probe does not establish scientific CPU or scratch p95.

Both upper-dimensional resource gates remain failed. The existing byte-only
preflight estimate does not bound native solver allocations. Further work
requires a dimension/geometry-aware native memory model or a scientifically
equivalent bounded solver, with actual-host evidence. No production
activation or full host admission occurred.
