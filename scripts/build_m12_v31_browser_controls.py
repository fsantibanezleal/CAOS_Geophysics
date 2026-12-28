"""Build independent NumPy controls for the M12 v3.1 browser adapter."""
from pathlib import Path
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
import velocity_validation as physics
import velocity_physics_refinement as features

def controls():
    rays = physics.acquisition("A")
    matrix = physics.cell_length_matrix(rays)
    reference = physics.background().ravel()
    background_time = matrix @ (1 / reference)
    records = []
    for name, times in [
        ("smooth", background_time + 0.001 * np.sin(np.arange(len(rays)) * 1.7)),
        ("clipped", background_time + 0.1 * np.cos(np.arange(len(rays)) * 0.7)),
    ]:
        cohort = {"velocity": np.empty((1, 16, 16)), "acquisition": np.array(["A"]),
                  "observed": times[None]}
        baseline = physics.classical_predict(cohort, {"A": {"cell": matrix}}, 100)[0]
        physical = features.input_features(times, matrix)
        indices = [0, 1, 15, 16, 31, 56, 83, 120, 127, 160, 201, 240, 254, 255]
        records.append({"name": name, "rays": rays.tolist(), "times": times.tolist(),
            "baseline": baseline.ravel().tolist(), "feature_indices": indices,
            "physical": physical.reshape(2, -1)[:, indices].tolist()})
    return records

if __name__ == "__main__":
    output = ROOT / "frontend/src/test/velocity-v31-controls.json"
    output.write_text(json.dumps(controls(), separators=(",", ":")) + "\n", encoding="utf-8")
