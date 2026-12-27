# M03 user reference-grid comparison

The magnetic flight-line workbench can compare its supported Delaunay cells
with a user-supplied GXF grid entirely in a browser worker. No file is uploaded.
The reader supports uncompressed, unrotated, bottom-left row-major grids in
metres, at most 32 MiB and 2,000,000 reference nodes. The reference must use
nT and the same quantity, projected CRS and observation-height reference as the local
grid. The user confirms these declarations. The reader does not infer or
transform a datum, continue fields between heights, or establish source quality.

For each supported local cell, bilinear interpolation uses the four enclosing
reference nodes. Cells outside the reference extent or touching a dummy node
are excluded. The signed difference is local minus reference. The workbench
reports the number of comparisons, exclusions, mean, MAE and RMSE in nT,
renders a north-up difference map, and exports the differences with both input
hashes and the declared CRS. Agreement between two interpolators does not
establish geological accuracy.

The parser follows the [GXF 3 specification](https://files.seequent.com/MySeequent/technical-notes/gxfr3d9_1.pdf)
for storage sense, value transform and units. Compressed grids, other storage
senses, rotated grids and non-metric coordinates are rejected. The
unit tests in `frontend/src/api/magnetic-gxf.test.ts` cover interpolation,
transforms, missing nodes and unsupported inputs.

The native pipeline offers the same bounded comparison after declaring the
reference CRS and height reference. Use a new output path.

```bash
python scripts/compare_magnetic_user_grid.py --result local-result.json --gxf reference.gxf \
  --reference-crs "the exact local CRS" --height-reference "the exact local height reference" \
  --quantity "the exact local quantity" --confirm-nt --output comparison.json
```

The native receipt includes the parent result and reference file hashes.
The native common-frame and interpolation controls run in
`tests/data/test_magnetic_provider_grid.py`. The browser upload-to-export
journey is covered by `frontend/e2e/magnetic-correction.spec.ts`.
