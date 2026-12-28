"""Generate small byte fixtures and Python-reader receipts for browser parity tests."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from segy_profile_qc import inspect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scratch", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    fixtures = []
    with tempfile.TemporaryDirectory(dir=args.scratch) as tmp:
        for fmt, code in ((2, "i"), (3, "h"), (5, "f"), (8, "b")):
            header = bytearray(3600)
            for offset, value in ((3216, 1000), (3220, 4), (3224, fmt), (3254, 1), (3500, 256), (3502, 1)):
                struct.pack_into(">H", header, offset, value)
            raw, samples = header, []
            for shot in range(2):
                for receiver in range(2):
                    trace = bytearray(240)
                    struct.pack_into(">ii", trace, 8, shot + 1, receiver + 1)
                    struct.pack_into(">h", trace, 70, -100)
                    struct.pack_into(">iiii", trace, 72, shot * 10000, -shot * 5000, receiver * 20000, receiver * 3000)
                    struct.pack_into(">H", trace, 88, 1)
                    struct.pack_into(">HH", trace, 114, 4, 1000)
                    values = [0, 1 + shot, -2 - receiver, 3]
                    raw.extend(trace)
                    raw.extend(struct.pack(">4" + code, *values))
                    samples.append(values)
            digest = hashlib.sha256(raw).hexdigest()
            path = Path(tmp) / "fixture.sgy"
            path.write_bytes(raw)
            qc = inspect(path, sha256=digest, source_count=2, receiver_count=2, interval_us=1000, samples=4, coordinate_scalar=-100)
            fixtures.append({"base64": base64.b64encode(raw).decode(), "qc": qc, "samples": samples})
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(fixtures, out, separators=(",", ":"), allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
