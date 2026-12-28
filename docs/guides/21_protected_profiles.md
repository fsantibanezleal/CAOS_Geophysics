# Protected ERT and first-arrival computation

The public browser instrument reads native result files without uploading them.
The protected project workflow instead computes on the owner's stored original
using the same local numerical functions in a separate bounded native child.
These are different execution lanes, not duplicated websites. Both belong to
the single ML VPS origin. No SMTP, external identity provider or off-host
backup is required for internal accounts and small-project testing.

## Original, declaration and immutable dataset

In Projects, upload `.ohm` as `ert_ohm` or `.sgt` as `traveltime_sgt`.
These formats are distinct from generic ERT/traveltime CSV. The strict grammars
are described in [the supplied-profile chapter](20_supplied_profiles.md).
Declare local xy metre coordinates, elevation positive up, a real local
reference and vertical datum, resistance in ohms or first-arrival time in
seconds, and the exact sensor and measurement counts. Originals are limited
to 1,000,000 bytes. Upload admission is not an inversion verdict.

Open the project's App workbench and select **ERT / first-arrival profiles**.
Provide the rights holder and explicit processing and redistribution decisions.
The method declaration binds the existing owned source ID, original hash and
byte count, citation and physical frame. The API rejects metadata drift rather
than converting coordinates or inferring missing declarations.

`POST /api/projects/{project}/datasets` accepts `asset_id` and
`profile_metadata`; it parses all original rows without loading pyGIMLi.
Its immutable receipt identifies the original and canonical dataset hash,
parser version and `parsed_not_numerically_inverted` state. The dataset retains
the original sensor positions, zero-based ABMN or source/geophone indices,
row IDs and observed values. It contains no field truth label.

## Numerical method and actual execution

The method IDs are `ert.topographic-profile/v1` and
`traveltime.first-arrival-profile/v1`. The physical equations, transforms,
conditional errors, native mesh and independent prediction challenges are
documented in [chapter 20](20_supplied_profiles.md),
[inverse-problem fundamentals](../problem-types/problem-types.md) and
[traveltime recovery](../problem-types/traveltime-recovery.md).
This API version admits frozen, tested numerical settings with `parameters: {}`.
Plot colour ranges and measurement playback are display controls, not solver
parameters. A later configurable inverse must independently validate its
parameter contract rather than disguising display controls as computation.

`GET /api/projects/{project}/datasets/{dataset}/methods` reports eligibility
and the host admission decision. When admitted,
`POST /api/projects/{project}/jobs` queues `dataset_id`, `method_id` and
`parameters`. The request binds dataset/raw SHA-256, producer script SHA-256
and every numerical module SHA-256 before execution. The worker refuses a
different producer release instead of silently changing a queued calculation.

The operator enables `GEOPHYSICS_PROFILE_ONLINE_ENABLED` only after actual-host
qualification and sets `GEOPHYSICS_PROFILE_PYTHON` to the absolute pinned native
interpreter. The web API environment remains separate: pyGIMLi requires a
different NumPy line from the API and canonical GPU environment. No caller
controls the executable, imports, paths, network URL or shell command.
Use the repository's pinned ERT/traveltime requirements; do not upgrade the
API environment to make the native child importable.

The separate worker verifies the original again, enforces per-child wall,
RSS and scratch ceilings, limits numerical threads, and routes scientific
config/cache paths into private job staging. On Windows, pyGIMLi's import-time
APPDATA requirement is explicitly contained there. Account quotas and the
single-worker queue also apply; the numerical caps do not imply unlimited
project storage. Cancellation terminates the child tree and retains the owned
original and terminal job record.

## Job state is not scientific validity

`queued` and `running` report execution only. `succeeded` means that the child
returned and its identity, native geometry and typed export were accepted.
The separate `numerical_verdict` can be `passed`, `ineligible`, `not-converged`
or another original scientific refusal. Failed held-out prediction is never
converted into a passed result merely because a finite array exists.
The interface displays QC and refusal evidence without drawing a replacement
model. Process failures, resource exhaustion and cancellation are terminal
job outcomes, not a substituted numerical answer.

Measured wall milliseconds, peak child-tree RSS and peak staging bytes are
returned with the job. A model passing these conditional prediction gates
does not establish unique subsurface geology, independently calibrated
uncertainty or independent-site transfer. Sensitivity coverage is not
posterior uncertainty or resolution.

## Result identity, inspection and export

The result endpoint serves exact canonical producer bytes. The browser checks
their job-bound SHA-256 before parsing; it does not reserialize Python floating
tokens to verify a digest. Source, dataset, request, method, raw identity,
producer modules and the original scientific verdict must agree.
Browser checks are structural and scalar consistency checks, not independent
native solver replay.

The linked instrument draws actual returned triangles and observed acquisition
rows, with equal physical metre scale, no interpolated invented geology and
prediction-minus-observation residuals. Held-out fits remain distinct.
Acquisition playback changes the selected original measurement; it does not
animate invented optimizer states or propagating waves.

The ZIP export contains exactly `manifest.json`, `dataset.json` and
`result.json`. It excludes original bytes, binds member byte/hash counts,
axes, units, rights and producer/request provenance, and is verified before
download. Reopening a ZIP requires the selected successful job and its dataset
receipt. It performs no upload or new computation. A mismatched import is
rejected without replacing the last verified result. Preserve the original
and environment locally to reproduce physics independently.

## Reproduction and acceptance evidence

Put working originals, test scratch, result exports and large intermediates
outside the checkout using absolute external roots. The repository-local
ignored virtual environments are intentional. The same
`scripts/process_supplied_profile.py` path reproduces a supplied original
without API credentials; see chapter 20 for paired shell commands.

The protected integration gates are in `tests/api/test_profile_jobs.py`,
ownership/physical bindings in `test_profile_contract.py`, and original
format checks in `test_profile_uploads.py`. Actual native field-job tests
require explicitly configured `GEOPHYSICS_PROFILE_TEST_PYTHON` and
`GEOPHYSICS_LOCAL_DATA_ROOT`, not silently downloaded replacement data.
The [feature task record](../design/features/protected-profile-jobs/tasks.md)
separates local evidence from rendered and actual-VPS acceptance. A closed
host flag is reported explicitly; it is not represented as deployed compute.

## Linux execution and terminal recovery

The installed Linux profile lane uses a fixed privileged observer, never a root
API or scientific worker. The installation pins runtime, complete source/import
closure, private database and an external `custody_root`; the browser cannot
choose paths or commands. `linux_installation` records the independently checked
pre-launch configuration/runtime/invocation/source digests. `linux_execution`
records actual unit extinction, independent guardian completion and separate
sampled RSS/kernel memory charge. Both accompany the unchanged scientific result
in its normal ZIP. These operational records are not scientific validation or
complete native CPU accounting. The Windows lane contains neither record.

Failed or interrupted stages remain in `.job-staging`, and startup refuses them
until inspected. With the worker stopped, the installation operator can run:

```sh
"$GEOPHYSICS_API_PYTHON" -B scripts/recover_profile_job.py JOB_UUID
```

Use the same explicit `GEOPHYSICS_DATA_DIR`, database, pinned profile interpreter
and supervisor environment as that installation. The command holds the worker
lock and accepts only a terminal owned job. Root recovery proves both exact
groups are already inactive and kernel-empty; it never stops active work, reads
an original upload as root or promotes a failed model. Known copies are removed
only after a durable root intent; originals, original receipts and recovery
records remain. The unprivileged stage is atomically archived under
`.profile-retained/JOB_UUID` with a hash/byte manifest before a verified
uncommitted duplicate is removed. Repeating a completed recovery verifies the
same archive without replacing it. A published successful result is unchanged.

New retained manifests use `geophysics.profile-retained-stage/v2`. Their closed
`ownership` record preserves the owner, project, job, dataset, raw asset and
source IDs, terminal state, method and original request/dataset/raw digests.
The recovery operator checks this complete relation against owned database rows
before privilege or archive writes and again on a repeated recovery. Historical
v1 archives are not silently adopted, upgraded or rewritten. Project deletion
must preserve independently verified custody ownership and charge, or exactly
retire known copies, before removing the live relation; an unbound archive is
not generic cache and must not be orphaned by a successful deletion response.

Unknown bytes, changed identities, incomplete input sets or a different
installation epoch refuse recovery unchanged. Archives are bounded to 256 MiB
in total and 64 MiB per stage. This is terminal execution-evidence custody, not a
project backup service; it does not require SMTP or external storage services.

## Preparing a candidate source binding

The release bundle omits `data/source-ledger.json`, which the protected
supervisor requires. The unprivileged proposal tool obtains that file from
the exact Git commit and checks every other supervisor source against both
Git and the independently pinned release manifest. It writes a new external
directory containing `source/` and `candidate-binding.json`.

```sh
python -B scripts/prepare_profile_candidate_binding.py \
  --repository /absolute/path/to/repository \
  --revision FULL_40_CHARACTER_COMMIT \
  --release-manifest /absolute/path/to/release.json \
  --release-sha256 EXPECTED_64_CHARACTER_SHA256 \
  --output /absolute/path/to/new-proposal
```

The proposal is not an installed configuration. It does not set ownership,
grant sudo access, choose identities or custody paths, or change the fixed
`/etc/fasl/geophysics-profile-runtime.json` authority. The installation
operator must independently verify the source tree, runtime and native import
closure, isolated database and custody boundaries, and the narrowly scoped
launcher authority before protected execution. Existing custody and its
configuration must remain intact. A matching source proposal alone cannot
qualify the protected host lane or authorize activation.

## Separate candidate-v1 operator procedure

The default `installed` lane continues to use the existing fixed configuration.
`GEOPHYSICS_PROFILE_LANE=candidate-v1` selects only
`/etc/fasl/geophysics-profile-candidate-v1.json` and adds `--candidate-v1` to
the fixed supervisor invocation. It cannot select a configuration path, command,
recovery operation or Python interpreter. The root supervisor independently
checks that the candidate UID, GID, source, data and custody do not overlap the
active installation. A sealed read-only runtime may be shared. The existing
global launch lock still serializes launches across installations.

1. Bind the candidate source to the exact committed release using
   `prepare_profile_candidate_binding.py`. Install only those verified source
   bytes into a new root-owned directory under `/opt`; do not copy over q13.
   Verify the source proposal and independently pinned release digest. Verify
   the existing immutable runtime and its full native import inventory.
2. Provision an isolated non-root account and private database/data directory
   and a separate root-owned custody directory with the candidate group and
   mode 0550. Prepare a root-owned, non-writable v3 configuration containing
   the candidate source hashes, identity, runtime and closure digests, and
   distinct data and custody roots. The data root must be owned by the candidate
   UID and mode 0700. Keep the active configuration and sudoers untouched.
3. From a verified root-owned copy of this revision, run the installer with
   `/usr/bin/python3 -I -B scripts/install_profile_candidate_v1.py --sealed-config
   /absolute/root-owned/candidate.json --sha256 EXPECTED_SHA256` (one shell
   command). The expected digest must come from the independently reviewed
   configuration. The installer refuses existing candidate files, verifies the
   full supervisor installation and custody, checks the generated exact-command
   sudoers rule with `visudo`, and installs only the new candidate rule. It never
   replaces the active configuration or sudoers. On failure it removes only
   files it created. Retain its digest output with the qualification receipt.
4. Run a separate, non-root isolated API/worker using the candidate data root,
   `GEOPHYSICS_PROFILE_LANE=candidate-v1`, the exact candidate supervisor path
   in `GEOPHYSICS_PROFILE_LINUX_SUPERVISOR`, and the pinned interpreter in
   `GEOPHYSICS_PROFILE_PYTHON`. Run the focused protected host acceptance with
   real systemd and retain the receipt. Candidate-v1 grants execution only.
   Recovery is deliberately refused through this launcher; retain failed debt
   for an independently scoped root operator recovery procedure. Do not enable
   the production service or change q13 to qualify the candidate.
5. After qualification, remove only the new candidate sudoers rule and config
   through the root operator, after stopping the candidate worker and checking
   that no candidate launch or retained custody requires them. Preserve receipts,
   custody and the active installation. A new candidate requires a fresh
   verified installation; do not overwrite an existing candidate binding.

For focused host qualification before a full release build, the proposal tool
also accepts `--base-revision FULL_BASE_SHA` with `--revision FULL_CANDIDATE_SHA`.
The pinned release manifest must identify the base revision. The tool verifies
the base release source against Git, requires the candidate to descend from the
base, and records every changed source file from the exact candidate commit.
This produces a qualification-only overlay, not a release manifest or deployment
approval. Record its digest and changed-file list with the host receipt.

Failed prelaunch receipts now carry an allowlisted `prelaunch_<phase>_<reason>`
in `failure`. Unknown exception messages become fixed categories. No exception
text, paths, uploaded content or credentials are included. This evidence does
not prove extinction or permit publication.

To investigate a retained candidate-v1 failure without changing its authority,
the operator may install `--diagnostic` with the same installer and a new sealed
configuration, distinct UID/GID, source, data and custody. The fixed
`diagnostic-v1` lane uses its own configuration and sudoers file and verifies
isolation against both installed and candidate-v1 configurations. Set
`GEOPHYSICS_PROFILE_LANE=diagnostic-v1` only for the isolated worker. Retain the
failed custody and both earlier configurations. The diagnostic rule permits only
`--diagnostic-v1 UUID` and cannot invoke recovery. The same exclusive-install
and native-closure checks apply.

`--diagnostic-v2` provides a second exclusive binding when diagnostic-v1 has
retained custody. It checks isolation against both earlier candidates and the
installed lane. The corresponding worker selector is `diagnostic-v2`.
