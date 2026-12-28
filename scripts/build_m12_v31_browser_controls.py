"""Build independent NumPy controls for the M12 v3.1 browser adapter."""
from pathlib import Path
import argparse
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
import velocity_validation as physics
import velocity_physics_refinement as features
import velocity_residual_learning as residual

def controls(checkpoint=None):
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
    if checkpoint is not None:
        import torch
        model = residual.load_checkpoint(checkpoint, "0f7a8fc43a078ab4cb16016774d44b356ccb70d9c60e0f197506fd3f7a53ea03")
        torch.set_num_threads(1)
        for record in records:
            full = features.input_features(np.asarray(record["times"]), matrix)
            base = np.asarray(record["baseline"], dtype=np.float32).reshape(16, 16)
            channel = (base - physics.background().astype(np.float32)) / np.float32(400)
            tensor = np.concatenate((channel[None], full), axis=0)[None]
            with torch.inference_mode():
                velocity, _ = model(torch.from_numpy(tensor))
            record["torch_velocity_m_s"] = velocity.numpy().ravel().tolist()
    return records

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, help="Optional pinned external v3.1 checkpoint for end-to-end oracle")
    args = parser.parse_args()
    output = ROOT / "frontend/src/test/velocity-v31-controls.json"
    output.write_text(json.dumps(controls(args.checkpoint), separators=(",", ":")) + "\n", encoding="utf-8")
