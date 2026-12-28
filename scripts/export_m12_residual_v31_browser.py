"""Convert the pinned residual-v3.1 checkpoint without training or reselection."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
import velocity_residual_learning as residual  # noqa: E402

RECEIPT_SHA = "f6f52c544af1a86f07fc17c83296de2ac09e884058e2af1d72adeb3bb35bc1dc"
CHECKPOINT_SHA = "0f7a8fc43a078ab4cb16016774d44b356ccb70d9c60e0f197506fd3f7a53ea03"
SOURCE_HASHES = {
    "implementation_sha256": "d85b8bcea8218d7381fab20ad6ec0f66d127ddbaab74a8edc19d288e6d6d2681",
    "forward_inverse_sha256": "2b9ed95d3ba7b1b0f9f80167fa610640dc75c8a142dafb9f7f09791b96a1fd44",
    "corrected_feature_sha256": "aa85618783b014df20612e72ca0451f68e658e5dc12ebb4336d1f54259cf4b3e",
}
MODEL_NAME = "m12-residual-v31.onnx"
MANIFEST_NAME = "m12-residual-v31-browser-receipt.json"
TOLERANCE = 0.002


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_run(run):
    receipt_path = run / "receipt.json"
    checkpoint = run / "m12-residual-v3.1.npz"
    if sha(receipt_path) != RECEIPT_SHA or sha(checkpoint) != CHECKPOINT_SHA:
        raise ValueError("Residual checkpoint or receipt differs from the reviewed run")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    actual = {
        "implementation_sha256": sha(Path(residual.__file__)),
        "forward_inverse_sha256": sha(Path(residual.physics.__file__)),
        "corrected_feature_sha256": sha(Path(residual.corrected.__file__)),
    }
    if (receipt.get("schema") != "caos-geophysics.m12-residual/v3.1"
            or receipt.get("protocol") != residual.PROTOCOL
            or receipt.get("checkpoint") != checkpoint.name
            or receipt.get("checkpoint_sha256") != CHECKPOINT_SHA
            or receipt.get("sources") != SOURCE_HASHES or actual != SOURCE_HASHES
            or receipt.get("status") != "failed-held-out-comparator"
            or receipt["classical"]["selected_lambda"] != 100.0):
        raise ValueError("Residual source, protocol or receipt identity differs")
    return checkpoint, receipt


def validation_features(receipt):
    ops = residual.physics.operators()
    cohort = residual.make_cohort("validation", ops)
    if (cohort["records"] != receipt["split_manifests"]["validation"]
            or cohort["manifest_sha256"] != receipt["split_hashes"]["validation"]):
        raise ValueError("Validation cohort differs from the frozen receipt")
    baseline = residual.physics.classical_predict(cohort, ops, receipt["classical"]["selected_lambda"])
    residual.attach_classical_features(cohort, baseline)
    features = np.ascontiguousarray(cohort["features"], dtype=np.float32)
    if features.shape != (160, 3, 16, 16) or not np.isfinite(features).all():
        raise ValueError("Invalid validation features")
    return features, cohort["manifest_sha256"]


def compare(model, session, features):
    import torch

    errors = {"velocity_m_s": 0.0, "correction_m_s": 0.0}
    squared = dict.fromkeys(errors, 0.0)
    count = 0
    with torch.inference_mode():
        for start in range(0, len(features), 16):
            x = features[start:start + 16]
            expected = model(torch.from_numpy(x))
            actual = session.run(list(errors), {"features": x})
            for name, reference, converted in zip(errors, expected, actual):
                reference = reference.cpu().numpy()
                if converted.shape != reference.shape or not np.isfinite(converted).all():
                    raise ValueError("Invalid ONNX output")
                difference = np.abs(converted - reference)
                errors[name] = max(errors[name], float(difference.max()))
                squared[name] += float(np.sum(difference.astype(np.float64) ** 2))
            count += expected[0].numel()
    if not count or max(errors.values()) > TOLERANCE:
        raise ValueError("ONNX parity exceeds the declared conversion tolerance")
    return {name: {"max_absolute_error_m_s": errors[name],
                   "rmse_difference_m_s": (squared[name] / count) ** 0.5} for name in errors}


def export(run, output):
    import onnx
    import onnxruntime as ort
    import torch

    checkpoint, receipt = verified_run(run)
    if output.resolve().is_relative_to(ROOT):
        raise ValueError("Generate into a new external directory before tracking reviewed artifacts")
    if output.exists():
        raise FileExistsError("Output directory must be new")
    torch.set_num_threads(4)
    model = residual.load_checkpoint(checkpoint, CHECKPOINT_SHA, "cpu")
    features, manifest_sha = validation_features(receipt)
    output.mkdir(parents=True)
    model_path = output / MODEL_NAME
    torch.onnx.export(model, torch.zeros((1, 3, 16, 16), dtype=torch.float32), model_path,
                      input_names=["features"], output_names=["velocity_m_s", "correction_m_s"],
                      dynamic_axes={"features": {0: "batch"}, "velocity_m_s": {0: "batch"},
                                    "correction_m_s": {0: "batch"}}, opset_version=18, dynamo=False)
    onnx.checker.check_model(onnx.load(model_path), full_check=True)
    session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
    if ([(v.name, v.type, v.shape) for v in session.get_inputs()]
            != [("features", "tensor(float)", ["batch", 3, 16, 16])]
            or [(v.name, v.type, v.shape) for v in session.get_outputs()]
            != [(n, "tensor(float)", ["batch", 16, 16]) for n in ("velocity_m_s", "correction_m_s")]):
        raise ValueError("Unexpected ONNX contract")
    parity = compare(model, session, features)
    manifest = {
        "schema": "geophysics.m12-residual-v31-browser/v1",
        "status": "conversion-parity-verified",
        "model": {"file": MODEL_NAME, "bytes": model_path.stat().st_size, "sha256": sha(model_path)},
        "checkpoint_sha256": CHECKPOINT_SHA, "training_receipt_sha256": RECEIPT_SHA,
        "source_sha256": SOURCE_HASHES, "exporter_sha256": sha(Path(__file__)),
        "scientific_verdict": receipt["status"], "selection": "frozen checkpoint and lambda; no retraining",
        "runtime": {"opset": 18, "torch": torch.__version__, "onnx": onnx.__version__,
                    "onnxruntime": ort.__version__, "python": platform.python_version(),
                    "parity_provider": "CPUExecutionProvider", "browser_wasm_verified": False},
        "input": {"name": "features", "dtype": "float32", "shape": ["batch", 3, 16, 16],
                  "channels": ["(classical_velocity_m_s - reference_m_s) / 400",
                               "corrected ray backprojection velocity feature",
                               "ray coverage / maximum ray coverage"]},
        "outputs": [{"name": name, "dtype": "float32", "shape": ["batch", 16, 16], "unit": "m/s"}
                    for name in ("velocity_m_s", "correction_m_s")],
        "parity": {"cohort": "validation", "records": len(features), "input_manifest_sha256": manifest_sha,
                   "tolerance_m_s": TOLERANCE, "outputs": parity},
        "limitations": ["Synthetic experiment with failed held-out comparator; no field acceptance.",
                        "Fixed 16x16, 800 m domain and straight-ray features; no raw picks accepted.",
                        "Conversion parity does not establish browser runtime or scientific accuracy."],
    }
    (output / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    result = export(args.run.resolve(), args.output_dir.resolve())
    print(json.dumps({"model": result["model"], "parity": result["parity"]}, indent=2))


if __name__ == "__main__":
    main()
