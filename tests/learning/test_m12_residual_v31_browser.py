"""Integrity and CPU conversion parity for the frozen residual browser artifact."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "data/derived/v2/models/m12-residual-v31"
spec = importlib.util.spec_from_file_location("residual_export", ROOT / "scripts/export_m12_residual_v31_browser.py")
exporter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exporter)


def test_artifact_identity_and_contract():
    manifest = json.loads((ASSETS / exporter.MANIFEST_NAME).read_text(encoding="utf-8"))
    model = ASSETS / exporter.MODEL_NAME
    assert model.stat().st_size == manifest["model"]["bytes"]
    assert hashlib.sha256(model.read_bytes()).hexdigest() == manifest["model"]["sha256"]
    assert manifest["exporter_sha256"] == exporter.sha(ROOT / "scripts/export_m12_residual_v31_browser.py")
    assert manifest["checkpoint_sha256"] == exporter.CHECKPOINT_SHA
    assert manifest["training_receipt_sha256"] == exporter.RECEIPT_SHA
    assert manifest["source_sha256"] == exporter.SOURCE_HASHES
    assert manifest["input"]["shape"] == ["batch", 3, 16, 16]
    assert manifest["scientific_verdict"] == "failed-held-out-comparator"


def test_onnx_matches_frozen_checkpoint():
    ort = pytest.importorskip("onnxruntime")
    pytest.importorskip("torch")
    import torch

    run = os.environ.get("GEOPHYSICS_M12_RESIDUAL_RUN")
    if not run:
        pytest.skip("Set GEOPHYSICS_M12_RESIDUAL_RUN to the verified external run")
    checkpoint, receipt = exporter.verified_run(Path(run))
    torch.set_num_threads(4)
    model = exporter.residual.load_checkpoint(checkpoint, exporter.CHECKPOINT_SHA, "cpu")
    session = ort.InferenceSession(str(ASSETS / exporter.MODEL_NAME), providers=["CPUExecutionProvider"])
    assert [(v.name, v.shape) for v in session.get_inputs()] == [("features", ["batch", 3, 16, 16])]
    assert [(v.name, v.shape) for v in session.get_outputs()] == [
        ("velocity_m_s", ["batch", 16, 16]), ("correction_m_s", ["batch", 16, 16])]
    features, manifest_sha = exporter.validation_features(receipt)
    assert manifest_sha == receipt["split_hashes"]["validation"]
    metrics = exporter.compare(model, session, features)
    assert all(v["max_absolute_error_m_s"] <= exporter.TOLERANCE for v in metrics.values())
    # Exercise a different batch size and the zero-feature boundary.
    assert exporter.compare(model, session, np.zeros((3, 3, 16, 16), dtype=np.float32))


def test_rejects_unverified_run(tmp_path):
    (tmp_path / "receipt.json").write_text("{}", encoding="utf-8")
    (tmp_path / "m12-residual-v3.1.npz").write_bytes(b"invalid")
    with pytest.raises(ValueError, match="reviewed run"):
        exporter.verified_run(tmp_path)
