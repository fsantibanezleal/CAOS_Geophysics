# M04 survey intake preview

Open the M04 local result workbench and expand **Preview your M04 survey intake**.
Select the metadata JSON and acquisition CSV accepted by the local `intake`
command. The browser worker runs the canonical Python intake and checks the
source declarations, numeric columns, positive standard deviations, receiver
extent and group/block connectivity. It displays the usable and excluded row
counts, coordinate extent and preliminary blockers. The exported receipt binds
both input files by SHA-256.

The worker accepts at most 1 MiB of metadata, 4 MiB of CSV and 2,048 rows.
The CSV uses UTF-8 without a BOM and LF endings. Its columns depend on the
declared quantity and timestamp policy. The synthetic example exporter and
the local intake command document the exact format in the
[English guide](../guides/m04-magnetic-inversion.md) and
[Spanish guide](../guides/m04-inversion-magnetica.md). The worker loads the
pinned Pyodide runtime from jsDelivr. Survey bytes remain in the browser.

The preview checks the full source-box exclusion and duplicate usable receiver
positions. Its group/block count uses the planner's union of shared acquisition
groups and spatial blocks. It leaves partition buffer and rank checks to local
`validate`. A passing preview does not establish field provenance, physical
adequacy, inversion convergence or release acceptance.

Focused evidence covers the authored 288-row intake in Python and in the
browser worker, input hash binding, invalid uncertainties and duplicate IDs,
receivers inside the mesh, unresolved rights, merged groups and stale preview
clearing. Field data and inversion were not evaluated by these checks.
