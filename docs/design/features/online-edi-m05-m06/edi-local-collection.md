# Local EDI station comparison

The MT workbench accepts 2–6 original EDI files of 128 bytes to 5 MiB each. Select the documented impedance units, time sign and variance convention shared by the entire collection. Split files with different conventions into separate collections. Processing stays in the browser. Workers run sequentially to limit peak memory and are cancelled when inputs change or the panel unmounts.

The station table links to the selected station's observed Zxy phase plot and frequency selector. The comparison table reports each station's nearest original sample in log-frequency space, including its actual frequency and preserved rotation. It does not interpolate or assert that differently rotated stations are directly comparable. Duplicate station IDs are excluded from linked views. Rejected files retain their filename, size, hash and error in the exported receipt.

The receipt contains source hashes, full successful previews and browser execution source hashes. The browser compares its screening scores with the canonical compatibility calculation. This is a preliminary necessary isotropic 1D consistency screen. The official EDI parser is not verified in the browser, so neither a pass nor a collection comparison establishes M06 inversion eligibility.

The selected unique station can open the existing exploratory solver only if its screen passes and it has 12 to 64 frequencies. The solver reads and screens that station's original file again. Switching stations unmounts the solver and cancels any active run. Its result and export remain exploratory, and are separate from the collection receipt. Clear Lake cl061 fails the full-tensor screen and remains QC-only. This workflow does not estimate transfer functions from MTH5 windows.
