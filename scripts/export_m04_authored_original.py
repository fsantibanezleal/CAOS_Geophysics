"""Recreate the exact authored S2 acquisition payload for local result replay.

The request is not the original acquisition. Reconstruct the canonical payload
defined by tests/fixtures/magnetic_survey/generate.py and require its recorded
byte count and digest before writing. No observations or noise are regenerated.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def original_bytes(request: dict) -> bytes:
    spec = importlib.util.spec_from_file_location(
        "m04_s2_generator", ROOT / "tests/fixtures/magnetic_survey/generate.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("M04 generator cannot be loaded")
    generator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(generator)
    source = request["source"]
    quantity = request["observations"]["quantity"]
    regime = source["id"].split("-", 2)[1]
    if source["kind"] != "authored_synthetic" or regime not in "ABCDEF":
        raise ValueError("expected an authored S2 request")
    params = {"generator": generator.SOURCE_VERSION, "regime": regime, "quantity": quantity,
              "truth_engine": generator.ENGINE_VERSION,
              "noise_engine": f"NumPy-{generator.NUMPY_VERSION}-PCG64",
              "noise_seed_base": generator.BASE_SEED,
              "pcg64_spawn_key": [generator.BASE_SEED, ord(regime)-ord("A"),
                                  generator._QUANTITIES.index(quantity)]}
    payload = {"row_ids": request["acquisition"]["row_ids"],
               "receivers_m": request["geometry"]["receivers_m"], "quantity": quantity,
               "values": request["observations"]["values"], "noise_sd_nT": 0.5,
               "generator": params}
    raw = generator._canonical(payload)
    if len(raw) != source["original_bytes"] or hashlib.sha256(raw).hexdigest() != source["original_sha256"]:
        raise ValueError("reconstructed bytes do not match the sealed original identity")
    return raw


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw = original_bytes(json.loads(args.request.read_bytes()))
    with args.output.open("xb") as stream:
        stream.write(raw)
