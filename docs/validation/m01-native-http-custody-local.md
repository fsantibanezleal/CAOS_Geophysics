# M01 native HTTP custody integration

`tests/api/test_m01_native_http_custody.py` exercises the normal application
assembly with real `PrivateFiles`, `WriterLeases` and `WorkerExclusion`.
It submits correction and transform jobs through authenticated HTTP, invokes
the opt-in local scientific child, checks publication and retained custody,
and checks foreign-owner denial and lock contention. No host supervisor,
service or production authority is installed or activated.

The test requires an explicitly selected disposable Linux filesystem with
working POSIX mode/ownership, descriptor-relative operations, `flock` and
durable file and directory operations. Set `GEOPHYSICS_M01_NATIVE_TEST_ROOT`
to an existing private directory on that filesystem. Use a **new, unused**
pytest base directory under it, because pytest removes the base on startup.
Set `GEOPHYSICS_SCIENCE_TEST_PYTHON` to the pinned Linux scientific Python.
Run with `PYTHONDONTWRITEBYTECODE=1` and `-p no:cacheprovider`.
The test fails at preflight if the selected root cannot enforce mode 0700.
Without the opt-in root it is skipped.

The first attempt on Ubuntu 24.04 WSL used `/mnt/e/_Temp`, mounted
as `9p`/DrvFs without the metadata option. A focused run with
`geophysics-linux-native-20261230` stopped at preflight because `chmod 0700`
left the directory at 0777. The HTTP-to-child path was therefore **not**
executed with native custody in that attempt.

On 2026-12-30 a separate DrvFs metadata mount supported the private mode
checks. The test exposed inherited task context in the contention fixture and
0644 child-created scientific/complete files. The fixture now creates an
independent task context and the child creates exclusive 0600 files with
ownership checks. The focused native HTTP test then passed, including both
scientific jobs, output custody, lock contention and foreign-owner refusal.
This local test does not qualify the production service or host.
