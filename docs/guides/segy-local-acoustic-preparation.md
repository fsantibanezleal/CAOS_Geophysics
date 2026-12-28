# Local SEG-Y inspection and acoustic preparation

Open Experiments → Inspect local SEG-Y traces. Supply the original SHA-256,
source and receiver counts, sample interval in microseconds, samples per trace,
and coordinate scalar. The browser checks the original bytes in a worker. No
file is uploaded. The reader accepts fixed-length, big-endian rev1 traces with
metre coordinates, no extended headers and sample formats 2, 3, 5 or 8.
Other encodings and ambiguous geometry are rejected.

The geometry, source gather and selected trace share the original trace index.
Click a gather cell to select a trace and time. Each column represents an
observed trace ordered by horizontal offset. Display time bins retain the
signed sample with the largest absolute amplitude. The trace view exposes the
original samples. For large gathers, navigate windows of 256 traces. Each
window has its own amplitude scale.

## Restricted acoustic preparation

The preparation form is available after QC. It requires IEEE float32 traces,
500 µs sampling, three sources at local x = 300, 800 and 1275 m and the exact
20- or 40-receiver geometry in `data-pipeline/fwi_user_data.py`. All y coordinates
must be zero. Supply an independent 96 × 128 velocity grid of little-endian
float32 values in m/s, strictly between 1400 and 4400. Confirm 75 m source and
receiver depths, the Deepwave scalar point-source amplitude convention and the
Ricker wavelet with peak at 1.5/f only when independently established. SEG-Y
horizontal coordinates cannot establish these facts. Rights, citation, scope,
frequency, regularization and iteration budget are explicit inputs.

The ZIP contains `input/request.json`, `input/observed.f32`,
`input/initial.f32` and a browser preparation receipt. It contains no inversion
or true geology. Extract into a fresh directory on E:. The browser receipt is
not a signed certificate. To establish the independently replayable conversion
receipt, run `scripts/prepare_segy_fwi.py` with the original SEG-Y, starting
grid and matching declarations, then `scripts/verify_segy_fwi.py` against its
output. The Python preparation produces a separate conversion receipt. See
`docs/design/features/fwi-user-data/design.md` for the physical contract and
`scripts/process_fwi.py --help` for the local CPU/CUDA inversion command.
The browser does not perform acoustic propagation. No server FWI job is enabled.
