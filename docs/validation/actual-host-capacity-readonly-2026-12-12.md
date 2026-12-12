# Read-only ML VPS capacity and origin check

**Observed:** 2026-12-12 20:17:37 UTC. **Purpose:** refresh host facts for release planning. This is not candidate admission, activation, or scientific acceptance.

The one approved application origin, `https://geophysics.ml.fasl-work.com/`, returned HTTP 200 over verified HTTPS. Its static root is the legacy `0.04.001` release. No second application origin was queried or configured.

The ML VPS root filesystem reported 80,290,492,416 bytes total, 51,089,367,040 used, and 25,873,522,688 available (67% used). Linux reported 8,127,717,376 bytes of memory and 5,307,457,536 bytes `MemAvailable`. The release directory contains exactly three entries: current `20260926235216` and the two retained rollback entries `20260926233737` and `20260926200023`. Nginx is active; the geophysics API socket, API service, and worker are inactive.

The read-only snapshot used the repository's configured operator SSH identity; no credential material is included. The HTTPS request retained normal certificate validation. No file, service, account, project, DNS, Nginx configuration, or release pointer was changed.

This snapshot does not measure the candidate bundle, its isolated runtime installation, per-method worker memory, active-job scratch, security/ownership behavior, or rollback. Current free bytes alone cannot admit a release. R-017 and complete product deployment remain unresolved; the next host gate must measure the reviewed candidate plus its configured job budgets while preserving current plus two rollback releases.
