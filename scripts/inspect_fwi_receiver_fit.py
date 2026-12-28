"""Inspect terminal FWI misfit from a verified local generation. No physics is replayed."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
import fwi_user_data as fwi


def receiver_fit(manifest, arrays, start=0, stop=None):
    """Pool energies before division; per-trace ratios are not averaged."""
    observed = arrays["observed"]
    shots, receivers, samples = observed.shape
    if stop is None:
        stop = samples
    if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= samples:
        raise ValueError("Invalid sample interval")
    mask = manifest["active_receivers"]
    if len(mask) != receivers or any(type(v) is not bool for v in mask):
        raise ValueError("Invalid receiver mask")
    dt = manifest["request"]["acquisition"]["dt_s"]
    coordinates = manifest["request"]["acquisition"]
    target = observed[:, :, start:stop].astype(np.float64)

    def metrics(values, prediction):
        residual = values - prediction
        energy = float(np.sum(values * values))
        squared = float(np.sum(residual * residual))
        return {"observed_energy": energy, "residual_energy": squared,
                "relative_mse": squared / energy if energy > 0 else None,
                "mean_signed_residual": float(np.mean(residual))}

    methods = {}
    for method in fwi.METHODS:
        prediction = arrays[method + "-predicted"][:, :, start:stop].astype(np.float64)
        rows = []
        for shot in range(shots):
            for receiver in range(receivers):
                rows.append({"shot": shot, "receiver": receiver, "fitted": mask[receiver],
                             "source_x_m": coordinates["sources_m"][shot][0],
                             "receiver_x_m": coordinates["receivers_m"][receiver][0],
                             **metrics(target[shot, receiver], prediction[shot, receiver])})
        pooled = {}
        for label, fitted in (("fitted", True), ("withheld", False)):
            selected = np.asarray(mask) == fitted
            pooled[label] = metrics(target[:, selected], prediction[:, selected]) if selected.any() else None
        methods[method] = {"pooled": pooled, "traces": rows}
    return {"schema": "geophysics.fwi-receiver-fit/v1", "inspection_only": True,
            "physics_replayed": False, "truth": None, "id": manifest["id"],
            "state": "terminal", "sample_interval": [start, stop], "dt_s": dt,
            "residual": "observed-minus-predicted", "methods": methods}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generation", type=Path, help="Complete external FWI result directory")
    parser.add_argument("--start-sample", type=int, default=0)
    parser.add_argument("--stop-sample", type=int, help="Exclusive end; default is the full trace")
    args = parser.parse_args()
    try:
        root = fwi.external(args.generation)
        before = fwi.digest(fwi.read_regular(root / "manifest.json", fwi.MAX_MANIFEST))
        manifest, arrays = fwi.import_generation(root)
        after = fwi.digest(fwi.read_regular(root / "manifest.json", fwi.MAX_MANIFEST))
        if before != after:
            raise ValueError("Manifest changed")
        result = receiver_fit(manifest, arrays, args.start_sample, args.stop_sample)
        result["manifest_sha256"] = after
        print(json.dumps(result, allow_nan=False, separators=(",", ":")))
    except (ValueError, OSError, KeyError, TypeError, IndexError, OverflowError):
        parser.exit(1, "FWI inspection rejected the generation or sample interval.\n")


if __name__ == "__main__":
    main()
