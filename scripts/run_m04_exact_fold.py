"""Run one local exact-total development fold and retain its native result."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data-pipeline"))
from magnetic_exact_fold import fit_exact_total
from sources import local_data_root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fold", type=int, choices=(-1, 0, 1, 2), required=True)
    parser.add_argument("--beta", type=float, required=True)
    args = parser.parse_args()
    root = local_data_root().resolve()
    output = args.output.resolve()
    if not args.output.is_absolute() or root not in output.parents or output.exists():
        parser.error("output must be a new absolute path under the external data root")
    with args.request.open("rb") as stream:
        raw = stream.read(8_388_609)
    result = fit_exact_total(raw, args.fold, args.beta)
    def encode(value):
        if hasattr(value, "tolist"):
            return value.tolist()
        raise TypeError(type(value).__name__)
    body = json.dumps(result, default=encode, allow_nan=False, sort_keys=True,
                      separators=(",", ":")).encode()
    with output.open("xb") as stream:
        stream.write(body)
    print(json.dumps({"sha256": hashlib.sha256(body).hexdigest(),
                      "status": result["solver"]["status"],
                      "reason": result["solver"]["reason"]}))
    return 0 if result["solver"]["status"] == "converged" else 2


if __name__ == "__main__":
    raise SystemExit(main())
