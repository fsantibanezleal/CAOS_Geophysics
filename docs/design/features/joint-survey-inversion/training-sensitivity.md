# Supplied M11 training sensitivity inspection

The local inspector implements the feature-extraction diagnostic described in the M11 design. It loads the existing strict development directory and compiles the actual gravity and linear induced magnetic Jacobians. Each modality uses its own training rows and marginal noise whitening. It scales columns by the declared physical property scale and reports their Euclidean norms, in active full-cell index order. A zero column has no response in this training operator. A nonzero column does not establish that a cell is independently recoverable.

For matrices with both dimensions at most 512, the report includes singular values, numerical rank and column nullity using `eps * max(rows, columns) * largest singular value`. Larger matrices retain column norms and explicitly leave rank unassessed. The tolerance depends on scaling and floating-point precision. The diagnostic excludes regularization and cross-gradient coupling. It does not estimate resolution, uncertainty, field eligibility or geological truth. Declared cross-partition covariance remains visible.

Run with the same pinned scientific environment used by the M11 workflow. Provide an existing private external development directory, an unused output file under the data root, and an existing external scratch directory. Do not publish the report without reviewing its source bindings.

```powershell
python -B scripts/inspect_joint_sensitivity.py --data-root E:/_Datos/CAOS_Geophysics --development E:/_Datos/CAOS_Geophysics/validation/joint-native-input-matrix-20261025/joint-control-00/development --output E:/_Datos/CAOS_Geophysics/new-sensitivity.json --scratch-root E:/_Temp
```

No sealed directory is accepted. Development intake verifies validation bytes for integrity, but only training Jacobian rows and training noise enter the diagnostic. No inverse is executed. Full covariance is whitened using the training principal submatrix.

The authored `joint-control-00` development fixture produced 16 training rows and 12 active cells per modality, with numerical rank 12 for both. Its report SHA-256 is `9e7d0a3d13480c4884781c0af213dc4746e2f43c78a0c9ad7e45a89284a27b52`. This synthetic control does not establish field resolution. Four focused tests passed, including independent Choclo prism values, finite differences, covariance whitening, rank deficiency and the size limit.
