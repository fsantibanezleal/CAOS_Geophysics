# Read-only profile host evidence verifier

`scripts/verify_profile_host_qualification.py` checks the protected profile
qualification evidence without launching a worker or changing the host. Run it
on the Linux host with an identity permitted to read the root-owned evidence.
The manifest, configuration and binding SHA-256 values and full source revision
must come from the recorded qualification custody, not from untrusted input.

```sh
/usr/bin/python3 -I -B scripts/verify_profile_host_qualification.py \
  --manifest "$MANIFEST" --manifest-sha256 "$MANIFEST_SHA256" \
  --configuration "$CONFIG" --configuration-sha256 "$CONFIG_SHA256" \
  --binding "$BINDING" --binding-sha256 "$BINDING_SHA256" \
  --revision "$REVISION" --custody "$CUSTODY"
```

This mode verifies the completed receipts currently visible and reports their
count. A running qualification may be writing a receipt concurrently. A refusal
in that window requires inspecting the completed evidence after the writer
finishes, without rerunning the qualification.

For a completed run, add both `--qualification "$QUALIFICATION"` and
`--qualification-sha256 "$QUALIFICATION_SHA256"`. The verifier checks all 40
job identities, both 20-job method groups, resource and custody bindings, and
recomputes the nearest-rank p95 summaries and headroom limits. Exit 2 means
evidence was refused. The output contains no raw input or credentials.

A successful audit does not grant host admission or activate production.
Legacy receipts lack scratch samples. New supervisor receipts sample allocated
tmpfs blocks through the held mount descriptor during the supervision loop.
The worker reports per-method p95 sampled allocation separately from retained
bytes and the hard limit. The verifier rejects mixed or inconsistent samples.
Sampling can miss transient peaks and does not establish CPU admission.
Capacity inventory,
crash recovery, resource interventions, upper/malformed cases, split-runner
acceptance and integrated release remain separate gates. Preserve all custody
and use the documented release procedure for any later activation.
