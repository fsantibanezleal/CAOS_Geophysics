# R017 profile host qualification, ha05-b0f6cf91-r3

The isolated ML VPS qualification completed successfully for source
`b0f6cf91783a116e7b88024c6fdd9413cc114137`. The root-sealed manifest SHA-256
is `bd44f4a955496cba35313ae560d009c92f06d56f3452d9c3b6f9f7240cd50ba0`,
configuration SHA-256 is
`6839e0feeb0c95c39f681f1889e03070965775889a0ad19f6d2063102042eeb0`,
and binding SHA-256 is
`bca91585ce027bbbb94fd86c507fe1814a91b16be8fccbf369fb35ef65a12e3b`.
The final private receipt
`/var/lib/geophysics-deploy/ha05-b0f6cf91-r3-qualification.json` has SHA-256
`f0f075c966832eb437036003f0d045121d1e1960c96c254dfd683fe3a9d7f805`.
The service exited 0. The read-only evidence verifier accepted all 40
custody receipts, 20 per method, and recomputed these nearest-rank summaries.

| Method | p95 wall, s | p95 unit RSS, bytes | p95 retained, bytes |
| --- | ---: | ---: | ---: |
| ERT topographic profile | 181.378 | 624123904 | 141815 |
| Traveltime first-arrival profile | 283.929 | 333332480 | 375121 |

A separate read-only tmpfs observer recorded 12 jobs and 29,433 samples.
The largest sampled allocation was 380,928 bytes against a 67,108,864-byte
hard limit. Sampling does not prove the absolute peak, and the first 28
jobs were not observed. Retained bytes do not measure peak scratch.

## Focused API controls

The same sealed source was verified with the bound runner's `verify_source`
before running the following existing tests in a transient DynamicUser
with private networking, no new privileges, empty capability set,
read-only system, 2 GiB memory, zero swap, one CPU quota and a private
runtime directory. The tests used synthetic fixtures and did not launch
scientific jobs.

- `tests/api/test_profile_uploads.py`
- `tests/api/test_profile_contract.py`
- `tests/api/test_profile_jobs.py::test_profile_parameters_reject_unknown_fields_without_server_error`
- `tests/api/test_profile_jobs.py::test_owned_admission_and_cancellation`
- `tests/api/test_profile_jobs.py::test_host_flag_closed_preserves_local_route`

Result 15 passed, 1 deprecation warning, 9.32 seconds. SHA-256 of the
captured pytest stdout is
`165638db0726b16ec0f892ab0929c40574974533ac23097ae806911409579bbe`.
The cancellation test here cancels a queued job. It does not establish
live-child cancellation or crash recovery.

## Remaining acceptance

Host admission and production activation remain false. The public current
link remained `20260926235216`. Complete peak-scratch evidence or an
accepted conservative bound, fresh candidate/rollback/project capacity,
actual child/launcher/guardian loss and recovery, resource interventions,
upper/malformed scientific controls and integrated release acceptance
remain separate requirements. The restricted split runner passed the
nominal path only. No full release or public HTTPS/browser acceptance is
claimed.
