# Public source library, 2026-12-13

## Delivered surface

The Introduction page now includes a bilingual **Data sources** view backed by
`data/source-ledger.json`, the same reviewed ledger used by local acquisition.
Visitors can search by name, provider, method or citation; filter by the four
reuse decisions; and inspect the provider record, source-file URL, declared
format, exact byte count, SHA-256 and use/rights statement. The page links to
the local acquisition guide and shows the executable `acquire.py --source-id`
command for fetchable records and the required `--file` argument for manual
records. Provider-link metadata is explicitly marked as unsupported by generic
acquisition. It does not serve private raw files or
imply that a provider-link-only source can be redistributed.

The approved six top-level routes remain unchanged. The new view uses the
shared CAOS shell controls and existing table primitives; no product CSS,
font, theme or shell overrides were added.

## Ledger inventory check

The ledger contains 17 records: 7 marked `mirror`, 9 `provider-link-only`, and
1 `derivative-only`. All 17 have a provider URL, citation, use statement,
rights decision and rights statement. Fourteen external records have both a
fixed provider object URL and a declared byte count/SHA-256. SCEDC is a
query-dependent service; OpenFWI is a twelve-dataset provider catalogue with
rounded published sizes but no provider-issued per-file digest in the reviewed
metadata. The generated synthetic record has no external object hash. These
are the ledger's reviewed declarations, not a fresh rights opinion or live
availability check.

## Validation

- `frontend/src/test/source-library.test.tsx` and
  `frontend/src/test/foundation-routes.test.ts`: **8 passed** across English
  and Spanish rendering and route-contract checks.
- `frontend/npm run build`: passed TypeScript, M11 pin verification,
  data-contract checks (20 cases, 120 artifacts, 348 method results and 6
  supplemental files), data copying and Vite production build.
- `scripts/run_joint_frontend_validation.ps1`: **7 files passed, 86 tests
  passed, 4 explicitly skipped**, using the retained external joint-survey
  fixtures. This is an adjacent custody/import gate, not source-catalogue
  acceptance.

## Remaining source-catalogue work

SCEDC and OpenFWI now appear as provider-link-only entries with their exact
retrieval surfaces, citation/licence decisions and explicit query-dependent or
rounded size boundaries. Automatic acquisition and local raw publication stay
disabled for these entries. A later selected SCEDC request or OpenFWI subset
must receive a request manifest, source response hashes, actual byte counts,
source-specific parsing and rights review before it can be described as data
used by a method or lesson. This does not close the full source-processing
vertical or the product release gate.
