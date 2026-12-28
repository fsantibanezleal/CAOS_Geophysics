# M01 native Linux dispatch, local acceptance

The focused HTTP-to-worker test ran at `764d2612ce14a3cf5ee2a5aef599becc0931dae4`
on Ubuntu 24.04 x86-64 with CPython 3.12.3. All five tests passed without
skips. The Linux case launched the source-pinned scientific child for both
correction and equivalent-source transformation. The test checked authenticated
submission, terminal results, published dataset identities and foreign-owner
denial. The portable transport case and closed-admission controls also passed.

The test uses a portable custody fixture and an explicitly opted-in local
supervisor. It does not establish production filesystem isolation, cgroup
accounting, native host custody, actual VPS admission or field validity.
The local runtime used NumPy 2.2.6, SciPy 1.15.2, Boule 0.5.0, Harmonica 0.7.0,
Verde 1.9.0, scikit-learn 1.9.1 and Matplotlib 3.10.8. A prior attempt with
Matplotlib 3.11.2 was correctly rejected by the scientific runtime contract.

Run `python -B -m pytest -p no:cacheprovider tests/api/test_physical_dispatcher.py -q`
on Linux with the pinned scientific runtime and `GEOPHYSICS_SCIENCE_TEST_PYTHON`
set to its non-group-writable Python executable. Place pytest temporary data on
an appropriate private filesystem. Windows skips the native Linux case.

After commit `9c7770ee`, the combined dispatch, failure-recovery and release
evidence tests passed 18/18 on Ubuntu x86-64. Recovery retains measured partial
custody and leaves unknown resource metrics null. Uncertain termination or
inventory remains charged and requires reconciliation. These tests do not
establish production host admission.
