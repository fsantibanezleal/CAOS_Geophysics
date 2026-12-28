# Native solver host controls at 650ceb13

The isolated host controls used source revision
`650ceb13f02dcaf532bed28e84ffb705ba67f2bb` and manifest SHA-256
`d70f802dd42016ae750f29a7f18d55a96e4b48289d598ccf5b32718a223fa18b`.
They reused the existing scientific runtime with a separately staged,
root-owned source overlay. The transient worker had a dynamic identity,
private network, read-only system, 64 MiB temporary filesystem, 2 GiB
memory, no swap, 200% CPU quota, 96 task limit and 750-second deadline.
These controls exercise the native scientific pipeline on synthetic
maximum-dimension inputs. They do not exercise application admission or
activate production.

## ERT

The [root receipt](native-solver-650ceb13f02d-ert_ohm.json) has SHA-256
`ad4802a93b88da70955e967cb62ec30344293b7461a2930dc1da1ed3ae7d0d30`.
The 512-electrode, 4,096-row control timed out. The systemd memory peak was
1,512,734,720 bytes and CPU usage was 750,045,776,000 ns. No successful
inverse or quality verdict was returned. No production service was changed.

## Travel-time

The [root receipt](native-solver-650ceb13f02d-traveltime_sgt.json) has
SHA-256 `0900e1eccd93689224d267d0bbc715aaf0d60d8da86f1a441e66840aacc98783`.
The 1,024-sensor, 4,096-pick control timed out. The systemd memory peak was
1,367,965,696 bytes and CPU usage was 750,289,374,000 ns. No successful
inverse or quality verdict was returned.

Both controls remained below the 2 GiB memory limit and exhausted the
750-second wall limit. Runtime remains a release blocker. A successful
small-fixture equivalence test does not establish maximum-size convergence
or application admission. No repeat control or production cutover was run.
