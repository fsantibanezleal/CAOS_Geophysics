"""Geometry closure and bounded local bundle-generation controls."""

import json
import pytest
from magnetic_survey_support import encode, request
from magnetic_survey_json import InputError, parse_request
from magnetic_survey import plan_geometry
import magnetic_survey_bundle as bundle
from magnetic_survey_bundle import export_geometry, import_geometry, write_geometry, read_geometry
from magnetic_bundle_support import make_manifest


def test_geometry_roundtrip_and_write_failure(tmp_path, monkeypatch):
    raw = encode(request())
    handle = parse_request(raw)
    blob = export_geometry(handle)
    assert import_geometry(blob) == plan_geometry(handle)
    target = tmp_path/"geometry.json"
    write_geometry(target, handle)
    assert read_geometry(target) == plan_geometry(handle)
    previous = target.read_bytes()
    with pytest.raises(FileExistsError):
        write_geometry(target, handle)
    assert target.read_bytes() == previous
    import magnetic_survey_bundle as module
    def disk_full(*args):
        raise OSError("injected fsync failure")
    monkeypatch.setattr(module.os, "fsync", disk_full)
    failed = tmp_path/"failed.json"
    with pytest.raises(OSError):
        write_geometry(failed, handle)
    assert not failed.exists()
    assert target.read_bytes() == previous


def test_roundtrip_and_interrupted_generation(tmp_path, monkeypatch):
    first, first_payloads = make_manifest("local_calibrate", "failed")
    root = tmp_path / "result-bundle"
    bundle.write_bundle_generation(root, first, first_payloads)
    roundtrip, roundtrip_payloads = bundle.read_bundle_generation(root)
    assert roundtrip == first
    assert roundtrip_payloads == first_payloads

    replacement, replacement_payloads = make_manifest("local_evaluate", "ineligible")
    def interrupted_replace(*_args, **_kwargs):
        raise OSError("injected pointer interruption")
    monkeypatch.setattr(bundle.os, "replace", interrupted_replace)
    with pytest.raises(OSError, match="injected pointer interruption"):
        bundle.write_bundle_generation(root, replacement, replacement_payloads)
    still_current, _ = bundle.read_bundle_generation(root)
    assert still_current["generation_sha256"] == first["generation_sha256"]


@pytest.mark.parametrize("failure", ["member_fsync", "pointer_fsync", "cross_volume"])
def test_generation_failure_preserves_selected_pointer(tmp_path, monkeypatch, failure):
    import errno

    first, payloads = make_manifest("local_calibrate", "failed")
    replacement, replacement_payloads = make_manifest("local_evaluate", "ineligible")
    root = tmp_path / "store"
    bundle.write_bundle_generation(root, first, payloads)
    pointer = (root / "CURRENT.json").read_bytes()
    real_fsync = bundle.os.fsync
    calls = 0

    def interrupted_fsync(fd):
        nonlocal calls
        calls += 1
        # One fsync per member, then manifest, then the temporary pointer.
        target = 1 if failure == "member_fsync" else len(replacement_payloads) + 2
        if failure != "cross_volume" and calls == target:
            raise OSError(errno.ENOSPC, "injected disk full")
        return real_fsync(fd)

    def cross_volume(*_args):
        raise OSError(errno.EXDEV, "injected cross-volume replacement")

    with monkeypatch.context() as patch:
        patch.setattr(bundle.os, "fsync", interrupted_fsync)
        if failure == "cross_volume":
            patch.setattr(bundle.os, "replace", cross_volume)
        with pytest.raises(OSError):
            bundle.write_bundle_generation(root, replacement, replacement_payloads)
    assert (root / "CURRENT.json").read_bytes() == pointer
    restored, restored_payloads = bundle.read_bundle_generation(root)
    assert restored == first and restored_payloads == payloads


@pytest.mark.parametrize("attack", ["traversal", "missing_generation", "wrong_hash", "truncated_member"])
def test_corrupt_generation_never_reads_as_success(tmp_path, attack):
    manifest, payloads = make_manifest()
    root = tmp_path / "store"
    receipt = bundle.write_bundle_generation(root, manifest, payloads)
    pointer_path = root / "CURRENT.json"
    pointer = json.loads(pointer_path.read_bytes())
    if attack == "truncated_member":
        name = next(iter(payloads))
        member = root / "generations" / receipt["generation"] / name
        member.write_bytes(member.read_bytes()[:-1])
    else:
        if attack == "traversal":
            pointer["generation"] = "../outside"
        elif attack == "missing_generation":
            pointer["generation"] = "g-" + "0" * 32
        else:
            pointer["generation_sha256"] = "0" * 64
        pointer_path.write_text(json.dumps(pointer), encoding="utf-8")
    with pytest.raises(InputError):
        bundle.read_bundle_generation(root)


@pytest.mark.parametrize("attack", ["extra", "hash", "plan", "request", "oversized", "truncated"])
def test_export_closure_rejects_tampering(attack):
    blob = export_geometry(parse_request(encode(request())))
    obj = json.loads(blob)
    if attack == "extra":
        obj["owner_path"] = "../../private"
    elif attack == "hash":
        obj["generation_sha256"] = "a"*64
    elif attack == "plan":
        obj["plan"]["claims"]["full_method_accepted"] = True
    elif attack == "request":
        obj["request"] += " "
    elif attack == "oversized":
        blob = b" "*16777217
    else:
        blob = blob[:-1]
    if attack not in {"oversized", "truncated"}:
        blob = json.dumps(obj).encode()
    with pytest.raises(InputError):
        import_geometry(blob)


@pytest.mark.parametrize("attack", ["extra", "claims", "unit", "partition", "bytes"])
def test_rehashed_hostile_export_cannot_upgrade_plan(attack):
    from magnetic_survey_support import digest
    doc = json.loads(export_geometry(parse_request(encode(request()))))
    if attack == "extra":
        doc["plan"]["engine_accepted"] = True
    elif attack == "claims":
        doc["plan"]["claims"]["field_source_verified"] = True
    elif attack == "unit":
        doc["plan"]["inventory"]["receivers_m"]["dtype"] = "float32"
    elif attack == "partition":
        doc["plan"]["partition"]["outer_rows"]["data"] = [0]
    else:
        doc["request_bytes"] = float(doc["request_bytes"])
    doc.pop("generation_sha256")
    doc["generation_sha256"] = digest(doc)
    with pytest.raises(InputError):
        import_geometry(json.dumps(doc).encode())


def test_sparse_refit_history_recomputes_terms_from_accepted_model_states(monkeypatch):
    import numpy as np
    import magnetic_fit_assembly
    from magnetic_regularization import SPARSE_EPSILON_Q

    class Objective:
        def evaluate(self, q):
            return {"phi_d": float(q @ q)}

    class Regularizer:
        parameter_count = 2

        def evaluate_sparse(self, q, epsilon_q):
            return {"true_fixed_epsilon_psi": float(epsilon_q * (q @ q))}

    monkeypatch.setattr(magnetic_fit_assembly, "assemble_magnetic_fit_objective", lambda *_: {
        "fit_rows": np.array([1, 3], dtype=np.int64),
        "objective": Objective(), "regularizer": Regularizer(),
    })
    selected = {"id": "beta-0p1-sparse_smallness", "beta": 0.1}
    q = np.array([0.5, 0.25], dtype=np.float64)
    history = []
    stages = []
    for epsilon in SPARSE_EPSILON_Q:
        history.append({
            "epsilon_q": epsilon, "outer_iteration": 1, "inner_iterations": 2,
            "core_certificate": True, "monotonicity_pass": True,
            "projected_gradient_inf": 1e-8,
            "true_objective": float(q @ q + 0.1 * epsilon * (q @ q)),
            "model_q": q.tolist(),
        })
        stages.append({"epsilon_q": epsilon, "outer_updates": 1, "status": "converged"})
    last_epsilon = SPARSE_EPSILON_Q[-1]
    last_phi_d = float(q @ q)
    last_phi_m = float(last_epsilon * (q @ q))
    fit = {
        "stages": stages, "history": history, "model_q": q.tolist(),
        "objective": {"phi_d": last_phi_d, "phi_m_true_fixed_epsilon": last_phi_m,
                      "phi_engine_true_fixed_epsilon": last_phi_d + 0.1 * last_phi_m,
                      "epsilon_q": last_epsilon},
    }

    records = bundle._sparse_refit_history(fit, selected, object(), [1, 3])
    assert len(records) == len(SPARSE_EPSILON_Q)
    assert records[0]["phase"] == "irls_fixed"
    assert records[0]["phi_d"] == float(q @ q)
    assert records[0]["phi_regularizer"] == pytest.approx(SPARSE_EPSILON_Q[0] * (q @ q))
    assert records[-1]["status"] == "converged"
    assert all(record["status"] == "iterating" for record in records[:-1])
    assert records[-1]["model_sha256"]


def test_sparse_refit_history_rejects_receipt_objective_mismatch(monkeypatch):
    import numpy as np
    import magnetic_fit_assembly
    from magnetic_regularization import SPARSE_EPSILON_Q

    class Objective:
        def evaluate(self, q):
            return {"phi_d": float(q @ q)}

    class Regularizer:
        parameter_count = 1

        def evaluate_sparse(self, q, epsilon_q):
            return {"true_fixed_epsilon_psi": float(epsilon_q * (q @ q))}

    monkeypatch.setattr(magnetic_fit_assembly, "assemble_magnetic_fit_objective", lambda *_: {
        "fit_rows": np.array([2], dtype=np.int64),
        "objective": Objective(), "regularizer": Regularizer(),
    })
    stages = [{"epsilon_q": epsilon, "outer_updates": 1, "status": "converged"}
              for epsilon in SPARSE_EPSILON_Q]
    history = [{
        "epsilon_q": epsilon, "outer_iteration": 1, "inner_iterations": 1,
        "core_certificate": True, "monotonicity_pass": True,
        "projected_gradient_inf": 0., "true_objective": 999., "model_q": [0.5],
    } for epsilon in SPARSE_EPSILON_Q]
    with pytest.raises(InputError, match="independently assembled terms"):
        bundle._sparse_refit_history({"stages": stages, "history": history},
                                     {"id": "beta-1-sparse", "beta": 1.0}, object(), [2])
