# Design

Use the authenticated `GET /api/projects/{project_id}/jobs/{job_id}/export/lineage`
route. The existing export route and its v1 archive remain unchanged. The new
route accepts physical correction and transform jobs only, and requires a
succeeded job and the installed physical custody assembly.

The native read first audits the entire physical producer chain under the
existing SQL snapshot and file leases. It then collects the exact root-to-child
dataset envelopes and each edge's request and result. The archive uses
`geophysics.physical-lineage-export/v1`, an uncompressed deterministic ZIP,
numbered members, and a manifest of byte counts and SHA-256 hashes. At most
five datasets and 128 MiB of member content are accepted. The original raw
asset is identified by hash and byte count and is never included.

`verify_lineage_zip` checks the bounded archive and cross-member bindings
without rerunning science. It retains a transform's non-passing scientific
verdict. Offline hashes establish internal consistency only. The authenticated
server custody audit supplies the online trust boundary. Workbench consumers can
use the new route for a distinct full-lineage download while retaining the
existing export action.

The metadata projection is available at authenticated
`GET /api/projects/{project_id}/datasets/{dataset_id}/lineage`. It uses the
same custody audit and a single SQL snapshot, including for root datasets.
Nonphysical datasets are refused. The projection carries no raw asset bytes
and retains non-passing scientific verdicts.
