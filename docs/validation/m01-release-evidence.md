# M01 release evidence boundary

The operator loader verifies the registry digest and its selected service
release digest before exposing `assembly.m01_release_evidence`. The evidence
identifies the qualification release and the M01 source members present in its
inventory. Missing members cannot satisfy a local binding check.

For explicit Linux local qualification, wrap the independently pinned
`PinnedLocalScientificAuthority` in `ReleaseCheckedLocalAuthority` using that
evidence. The wrapper checks the launcher and child pins against the release,
checks the listed installed sources, and binds the local receipt to the release
and method manifest. The runner still checks its interpreter and executes its
own resource controls. These checks do not attest the installed environment.

The operator loader does not install a scientific supervisor. Its existing
release schema requires `qualification_only=true` and
`full_release_accepted=false`. No production host admission authority is
provided by this registry. Local qualification requires explicit opt-in and
cannot enable production dispatch. Production needs a separately trusted
authority covering the actual host, runtime, release, containment and resource
accounting.

Focused portable checks run with
`python -B -m pytest -p no:cacheprovider tests/api/test_m01_release_evidence.py -q`.
They cover release and local pin mismatch, missing sources, installed source
mismatch and refusal without local authority. Native host qualification remains
outside this evidence.
