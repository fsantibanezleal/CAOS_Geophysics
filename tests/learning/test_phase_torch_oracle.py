"""Bounded checks for the explicitly ONNX-derived PyTorch execution oracle."""
from pathlib import Path
import sys

import numpy as np
import onnx
import onnxruntime as ort
import pytest
import torch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import prepare_stead_torch_oracle as oracle  # noqa: E402


def test_recovered_architecture_matches_export_on_one_synthetic_control():
    raw = (ROOT / "frontend/public/data/phase/stead/model.onnx").read_bytes()
    assert oracle.sha(raw) == oracle.MODEL_SHA
    torch.set_num_threads(1)
    model = oracle.recover_model(raw)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(raw, sess_options=options, providers=["CPUExecutionProvider"])
    values = np.random.default_rng(123).normal(size=(1, 3, 6000)).astype(np.float32)
    with torch.inference_mode():
        actual = model(torch.from_numpy(values)).softmax(dim=1).numpy()
    expected = session.run(["probabilities"], {"waveform": values})[0]
    assert np.max(np.abs(actual - expected)) <= 0.001


def test_recovery_rejects_unexpected_normalization():
    graph = onnx.load(ROOT / "frontend/public/data/phase/stead/model.onnx")
    node = next(n for n in graph.graph.node if n.op_type == "InstanceNormalization")
    node.attribute[0].f = 0.01
    with pytest.raises(ValueError, match="normalization epsilon"):
        oracle.recover_model(graph.SerializeToString())


def test_prepare_rejects_unpinned_manifest_before_writing(tmp_path):
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "manifest.json").write_text("{}", encoding="utf-8")
    output = tmp_path / "oracle"
    with pytest.raises(ValueError, match="manifest differs"):
        oracle.prepare(assets, output, recover=True)
    assert not output.exists()
