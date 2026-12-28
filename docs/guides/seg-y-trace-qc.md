# SEG-Y trace quality control

The local reader supports big-endian revision 1 fixed-length traces without
extended textual headers. It accepts signed 16/32/8-bit integers and IEEE
float32 (format codes 3/2/8/5). IBM float, variable-length traces, other
coordinate units and revision 2 require a separate reader. The source must
declare metre measurement and length coordinates, and each trace must match
the supplied coordinate scalar and binary sampling. The reader verifies the
full original SHA-256, checks finite samples and rejects duplicate source/receiver
pairs. It retains trace IDs, scaled source/receiver positions and amplitude
range/RMS. It does not infer amplitude calibration, shot timing or geology.

Run with source-specific declarations and a fresh output path outside the repo.

```powershell
python -B scripts/inspect_segy_profile.py E:/_Datos/survey.sgy --sha256 <sha256> --sources 2 --receivers 12 --interval-us 1000 --samples 500 --coordinate-scalar -100 --output E:/_Datos/survey-qc.json
```

A QC receipt does not establish field suitability or authorize inversion.
The output can disclose acquisition geometry. Keep it in the same private
custody as the source. Only the source file is read; existing outputs are
never overwritten.
