# Protected profile HA-05 runner

The runner is an operator-only integration. It does not activate a release or
install a service. A root controller verifies the reviewed source inventory,
API runtime inventory, sealed configuration, science source and input hashes
before starting a transient DynamicUser orchestration sandbox. Its only request
is a fixed protocol frame. The default invocation checks binding and sandbox
controls without starting numerical work.

## Privilege boundary

The protected profile supervisor requires a fixed UID/GID for its database
reader, custody group and narrow sudo rule. A DynamicUser unit with
NoNewPrivileges cannot use that rule, and a recycled dynamic GID cannot safely
own persistent custody. The controller therefore launches a separate transient,
network-isolated fixed-account worker only for the explicit qualification
mode. Its filesystem is strict except for the isolated data and custody paths
and the existing supervisor lock. It retains NNP=0 and the existing narrow
sudo path. The science unit and root guardian use the existing supervisor
protocol. The DynamicUser sandbox has NNP=1, no capabilities and private
networking. Neither sandbox accepts a command, path or privilege from the other.

This is a split runner, and its fixed-account worker exception requires actual
host verification. It is not evidence that HA-05 has passed. In particular,
verify that systemd mount restrictions permit the existing sudo rule, local
manager socket and guardian enrollment on the installed host. If the host
implicitly enforces NNP or nosuid for that worker, the launch must fail closed.
The root controller and guardian remain outside the DynamicUser sandbox.
See the [systemd execution settings](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html)
for the scope of NoNewPrivileges.

## Binding and operator procedure

1. Prepare a new immutable reviewed source tree at
   `/opt/fasl-admission/geophysics/<run-id>/source`. Include the runner,
   driver, application, tests and all imported source dependencies. Do not place
   the venv, science source or input files inside that tree. Verify the selected
   bytes against the reviewed full Git revision before sealing the manifest.
2. Place the separately sealed science source at the same run's
   `science-source`, the pinned API environment at `.venv`, and the two
   licensed originals at `inputs/slagdump.ohm` and `inputs/koenigsee.sgt`.
   Keep the science environment and import closure bound by the existing
   profile configuration. Verify the API runtime with
   `stage_service_runtime.runtime_inventory`; store its canonical JSON
   independently at `/etc/fasl/geophysics-profile-host-<run-id>-runtime.json`.
   All source, runtime and receipt ancestors must be root-owned and non-writable
   by the worker. The independently reviewed manifest at
   `/etc/fasl/geophysics-profile-host-<run-id>.json` has exactly schema
   `geophysics.profile-host-binding/v1`, run_id, revision, files
   (relative path to SHA-256), api_python_sha256, api_runtime_sha256,
   configuration_sha256 and inputs (the two filenames to SHA-256).
3. Provision the separate `geophysics-host-v1` account and fresh
   `/srv/fasl-data/geophysics-profile-host-<run-id>` (account-owned, 0700)
   and `/srv/fasl-data/geophysics-profile-host-custody-<run-id>` (root-owned,
   account group, 0550). The existing supervisor lock must be root-owned and
   private. Seal the v3 configuration with the new source, runtime, account,
   data and custody identities. Install using the existing
   `install_profile_candidate_v1.py --host-admission-v1` with the sealed
   configuration and its independently checked SHA-256. The installer creates
   only the new fixed config and narrow UUID sudo rule and refuses replacement.
   It verifies isolation from the installed and earlier candidate lanes.
4. Run the verified source's runner as root using
   `/usr/bin/python3 -I -B scripts/profile_host_admission.py controller <run-id>`.
   This performs binding and DynamicUser control checks only. Preserve its
   output in private deployment evidence. Only an explicit `--qualify` starts
   the fixed-account worker and 20 nominal jobs per method. Capture its JSON
   to a new root-owned evidence file and retain all custody. A failed run is
   not restarted against an existing database. Use a new isolated run identity
   and separately installed binding when a new run is necessary.

The driver reports sampled unit RSS, retained bytes and the hard scratch
limit separately. Retained bytes are a lower bound on scratch use, and the hard
limit is an upper bound. They do not measure peak tmpfs consumption. The parent
RSS is sampled separately from the science unit. Host-wide admission still
requires the HA-02 capacity inventory, actual peak scratch measurement or an
accepted conservative bound, crash/recovery and resource interventions, upper
and malformed controls, and the remaining PLR-005 and release gates. The
receipt deliberately leaves host and CPU admission false.
