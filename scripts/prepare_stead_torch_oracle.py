"""Run the PyTorch architecture on the frozen, real STEAD browser subset.

Prefer the original hash-bound checkpoint. If unavailable, explicitly opt into
recovering parameters from the pinned ONNX graph. The latter tests independent
PyTorch execution, not independent checkpoint provenance. No training occurs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
import onnx
from onnx import numpy_helper
import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))
from phase_model import PhaseUNet, SAMPLES, pick_probabilities  # noqa: E402

MODEL_SHA = "4e5962ed0a9037e545991c218ae770ae7aff2c01f1e6a919c338705780ce5f4c"
CHECKPOINT_SHA = "90765889d05093356aae2e193bab6bf3a8122744510ccd7f125f5215763d1f09"
MANIFEST_SHA = "ef20c5466113ca283872e70b11954ca99f6ba5b30da5c3d0192b5dfd09673ca7"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def asset(directory: Path, name: str) -> bytes:
    if not isinstance(name, str) or Path(name).name != name or not name or "\\" in name:
        raise ValueError("unsafe asset filename")
    return (directory / name).read_bytes()


def recover_model(model_bytes: bytes) -> PhaseUNet:
    """Recover only the affine tensors of the known exported GroupNorm pattern.

    The export lowers GroupNorm to reshape/instance-normalization/reshape and
    applies its learned scale and bias afterwards. Reject any other topology.
    """
    graph = onnx.load_model_from_string(model_bytes).graph
    tensors = {v.name: numpy_helper.to_array(v) for v in graph.initializer}
    producers = {out: node for node in graph.node for out in node.output}
    consumers = {}
    for node in graph.node:
        for value in node.input:
            consumers.setdefault(value, []).append(node)

    def next_node(value, op):
        matches = [n for n in consumers.get(value, []) if n.op_type == op and n.input[0] == value]
        if len(matches) != 1:
            raise ValueError(f"ambiguous {op} after {value}")
        return matches[0]

    model = PhaseUNet().eval()
    state = model.state_dict()
    recovered = {}
    for key, value in state.items():
        if ".norm1." in key or ".norm2." in key:
            continue
        array = tensors.get("model." + key)
        if array is None or tuple(array.shape) != tuple(value.shape) or array.dtype != np.float32:
            raise ValueError(f"missing or incompatible parameter {key}")
        recovered[key] = torch.from_numpy(array.copy())

    norms = [n for n in graph.node if n.op_type == "InstanceNormalization"]
    if len(norms) != 18:
        raise ValueError("unexpected GroupNorm count")
    for norm in norms:
        attrs = {a.name: onnx.helper.get_attribute_value(a) for a in norm.attribute}
        if abs(attrs.get("epsilon", 1e-5) - 1e-5) > 1e-10:
            raise ValueError("unexpected normalization epsilon")
        scale, bias = (tensors.get(k) for k in norm.input[1:])
        if (scale is None or bias is None or scale.shape != (8,) or bias.shape != (8,)
                or not np.all(scale == 1) or not np.all(bias == 0)):
            raise ValueError("unexpected instance normalization affine")
        before = producers.get(norm.input[0])
        conv = producers.get(before.input[0]) if before and before.op_type == "Reshape" else None
        if not conv or conv.op_type != "Conv" or len(conv.input) < 2:
            raise ValueError("normalization does not follow a convolution")
        weight = conv.input[1]
        if not weight.startswith("model.") or not weight.endswith((".conv1.weight", ".conv2.weight")):
            raise ValueError("normalization convolution has no recognized parameter identity")
        prefix, layer, _ = weight.removeprefix("model.").rsplit(".", 2)
        norm_name = "norm1" if layer == "conv1" else "norm2"
        after = next_node(norm.output[0], "Reshape")
        mul = next_node(after.output[0], "Mul")
        add = next_node(mul.output[0], "Add")
        for suffix, node in (("weight", mul), ("bias", add)):
            key = f"{prefix}.{norm_name}.{suffix}"
            array = tensors.get(node.input[1])
            if key not in state or key in recovered or array is None or array.shape != (state[key].numel(), 1):
                raise ValueError(f"invalid normalization affine {key}")
            recovered[key] = torch.from_numpy(array.reshape(-1).copy())
    if set(recovered) != set(state):
        raise ValueError("reconstructed state does not exactly cover the architecture")
    model.load_state_dict(recovered, strict=True)
    return model


def prepare(assets: Path, output: Path, checkpoint: Path | None = None, *, recover: bool = False) -> dict:
    if (checkpoint is None) == (not recover):
        raise ValueError("choose exactly one of original checkpoint or ONNX recovery")
    output = output.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        raise ValueError("oracle output must be a new directory outside the repository")
    manifest_bytes = asset(assets, "manifest.json")
    if sha(manifest_bytes) != MANIFEST_SHA:
        raise ValueError("frozen browser manifest differs")
    manifest = json.loads(manifest_bytes)
    meta = manifest["model"]
    if meta["sha256"] != MODEL_SHA or meta["checkpoint_sha256"] != CHECKPOINT_SHA:
        raise ValueError("unexpected frozen model identity")
    model_bytes = asset(assets, meta["file"])
    if len(model_bytes) != meta["bytes"] or sha(model_bytes) != MODEL_SHA:
        raise ValueError("frozen ONNX bytes differ")
    if checkpoint is not None:
        if sha(checkpoint.read_bytes()) != CHECKPOINT_SHA:
            raise ValueError("original checkpoint hash differs")
        saved = torch.load(checkpoint, map_location="cpu", weights_only=True)
        code_hash = sha((ROOT / "data-pipeline/phase_model.py").read_bytes())
        if saved.get("model_code_sha256") != code_hash:
            raise ValueError("checkpoint architecture source differs")
        model = PhaseUNet().eval()
        model.load_state_dict(saved["model"], strict=True)
        provenance = "original-hash-verified-pytorch-checkpoint"
    else:
        model = recover_model(model_bytes)
        provenance = "pytorch-architecture-with-onnx-recovered-parameters; original-checkpoint-unverified"
    rows = manifest["records"]
    valid = [r for r in rows if r["status"] == "qc-valid"]
    rejected = [r for r in rows if r["status"] == "qc-rejected"]
    if (len(rows), len(valid), len(rejected)) != (24, 23, 1) or any(r.get("waveform_file") for r in rejected):
        raise ValueError("frozen 24/23/1 population changed")
    if len({r["trace_id"] for r in rows}) != len(rows):
        raise ValueError("duplicate trace identity")
    thresholds = meta["thresholds"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".stead-torch-", dir=output.parent) as tmp:
        stage = Path(tmp) / "oracle"
        stage.mkdir()
        records = []
        with torch.inference_mode():
            for row in valid:
                raw = asset(assets, row["waveform_file"])
                if len(raw) != 3 * SAMPLES * 4 or sha(raw) != row["waveform_sha256"]:
                    raise ValueError(f"trace identity differs: {row['trace_id']}")
                values = np.frombuffer(raw, dtype="<f4").copy().reshape(1, 3, SAMPLES)
                if not np.isfinite(values).all():
                    raise ValueError("nonfinite waveform")
                prob = model(torch.from_numpy(values)).softmax(dim=1).numpy()[0]
                if not np.isfinite(prob).all() or not np.allclose(prob.sum(axis=0), 1, atol=1e-4):
                    raise ValueError("invalid PyTorch probabilities")
                name = row["waveform_file"].replace(".f32", "-torch-probabilities.f32")
                data = np.asarray(prob, dtype="<f4").tobytes()
                (stage / name).write_bytes(data)
                records.append({"trace_id": row["trace_id"], "waveform_file": row["waveform_file"],
                                "waveform_sha256": row["waveform_sha256"],
                                "expected_probabilities_file": name,
                                "expected_probabilities_sha256": sha(data),
                                "torch_picks_s": pick_probabilities(prob, p_threshold=thresholds["P"],
                                                                    s_threshold=thresholds["S"])})
        receipt = {"schema": "caos.phase-browser-private-oracle.v1", "status": "pytorch-only; browser-not-yet-tested",
                   "parameter_provenance": provenance, "asset_manifest_sha256": sha(manifest_bytes),
                   "onnx_sha256": MODEL_SHA, "checkpoint_sha256": CHECKPOINT_SHA,
                   "model_code_sha256": sha((ROOT / "data-pipeline/phase_model.py").read_bytes()),
                   "heldout_selected": 24, "heldout_qc_valid": 23, "heldout_qc_rejected": 1,
                   "records": records}
        (stage / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        stage.rename(output)
    return {k: v for k, v in receipt.items() if k != "records"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "frontend/public/data/phase/stead")
    parser.add_argument("--output", type=Path, required=True)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--checkpoint", type=Path)
    choice.add_argument("--recover-onnx", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    print(json.dumps(prepare(args.assets, args.output, args.checkpoint, recover=args.recover_onnx), indent=2))


if __name__ == "__main__":
    main()
