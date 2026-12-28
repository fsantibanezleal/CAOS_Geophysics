"""Generate or check M08 browser reference values from the native Python operator."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from phase_picking import classical_stalta_picks, stalta_characteristic  # noqa: E402

ASSETS = ROOT / "data/derived/phase/browser-assets/stead"
REFERENCE = ROOT / "frontend/src/test/fixtures/m08-steady-reference.json"


def reference() -> dict:
    manifest = json.loads((ASSETS / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for record in manifest["records"]:
        if record["status"] != "qc-valid":
            continue
        raw = (ASSETS / record["waveform_file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != record["waveform_sha256"]:
            raise ValueError("waveform hash mismatch")
        values = np.frombuffer(raw, dtype="<f4").reshape(3, 6000).T.astype(np.float64)
        curve = stalta_characteristic(values, sample_interval_s=0.01)
        picks = classical_stalta_picks(values, sample_interval_s=0.01)
        indices = sorted(set([0, 118, 119, 120, 500, 1500, 3000, 5999] +
                             [round(t * 100) for t in picks.values() if t is not None]))
        rows.append({"file": record["waveform_file"], "sha256": record["waveform_sha256"],
                     "picks": picks, "samples": [[i, float(curve[i])] for i in indices]})
    return {"schema": "caos.m08-browser-reference.v1", "records": rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true", help="explicitly replace the reference")
    args = parser.parse_args()
    result = reference()
    if args.write:
        REFERENCE.parent.mkdir(parents=True, exist_ok=True)
        REFERENCE.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    elif json.loads(REFERENCE.read_text(encoding="utf-8")) != result:
        raise ValueError("M08 reference differs from the native operator")
    print(f"M08 native reference verified for {len(result['records'])} traces")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
