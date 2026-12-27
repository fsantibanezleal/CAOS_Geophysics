"""Local bundle envelope integrity and atomic pointer controls."""

import copy

import pytest

import magnetic_survey_bundle as bundle
from magnetic_survey_json import InputError, digest
from magnetic_bundle_support import make_complete_schema_fixture, make_manifest


@pytest.mark.parametrize("penalty,phase", [("l2", "l2"), ("sparse_smallness", "irls_fixed")])
def test_exact_final_history_preserves_unweighted_regularizer(penalty, phase):
    selected = {"id": "candidate", "beta": 1000., "penalty": penalty}
    solver = {"iterations": 4, "phi_engine": 16., "kkt_normalized": 1e-9,
              "stages": [{"epsilon_q": .1}], "history": [{"projected_gradient_inf": 1e-8}]}
    record = bundle._exact_history_record(selected, solver, "a" * 64, 6.)
    assert record["phase"] == phase
    assert record["epsilon_q"] == (0. if penalty == "l2" else .1)
    assert record["phi_regularizer"] == .01
    assert record["objective"] == record["phi_d"] + record["beta"] * record["phi_regularizer"]


def test_exact_final_history_refuses_negative_regularization():
    with pytest.raises(InputError, match="smaller than its data term"):
        bundle._exact_history_record({"id": "candidate", "beta": 1., "penalty": "l2"},
                                     {"iterations": 0, "phi_engine": 1., "kkt_normalized": 0.},
                                     "a" * 64, 2.)


def test_validates_generation_identity_and_history_inventory():
    manifest, payloads = make_manifest()
    report = bundle.validate_bundle_container(manifest, payloads)
    assert report["generation_sha256"] == manifest["generation_sha256"]
    assert report["members"] == len(manifest["members"])
    tampered = copy.deepcopy(manifest)
    tampered["result"]["status"] = "complete"
    with pytest.raises(InputError):
        bundle.validate_bundle_container(tampered, payloads)


def test_completed_status_is_rejected_until_the_closed_result_schema_is_present():
    manifest, payloads = make_manifest(status="complete")
    with pytest.raises(InputError, match="result/identity"):
        bundle.validate_bundle_container(manifest, payloads)


def test_completed_schema_fixture_roundtrips_without_upgrading_acceptance_claims(tmp_path):
    manifest, payloads = make_complete_schema_fixture()
    report = bundle.validate_bundle_container(manifest, payloads)
    assert report["generation_sha256"] == manifest["generation_sha256"]
    assert manifest["result"]["status"] == "complete"
    assert all(value is False for value in manifest["result"]["claims"].values())
    root = tmp_path / "completed-result"
    bundle.write_bundle_generation(root, manifest, payloads)
    reopened, reopened_payloads = bundle.read_bundle_generation(root)
    assert reopened == manifest
    assert reopened_payloads == payloads


def test_local_result_view_projects_exact_rows_model_mesh_and_history_without_acceptance_claims():
    manifest, payloads = make_complete_schema_fixture()
    view = bundle.build_local_result_view(manifest, payloads)
    assert view["schema"] == "magnetic-local-result-view-2"
    assert view["sensitivity"] is None
    assert view["generation_sha256"] == manifest["generation_sha256"]
    assert view["source"]["original_sha256"] == manifest["original"]["sha256"]
    assert len(view["rows"]) == 288
    assert view["mesh"]["widths_x_m"]["shape"] == [11]
    assert view["model"]["chi_si"]["dtype"] == "float64"
    assert view["history"] == []  # The schema fixture has no solver evaluations to display.
    assert view["claims"] == {
        "full_method_accepted": False, "field_source_verified": False,
        "geology_truth_known": False, "online_admitted": False,
    }
    for row in view["rows"]:
        if row["usable"]:
            assert row["predicted_nT"] is not None
            assert row["residual_nT"] == [
                observed - predicted
                for observed, predicted in zip(row["observed_nT"], row["predicted_nT"], strict=True)
            ]
        else:
            assert row["predicted_nT"] is None
            assert row["residual_nT"] is None


def test_local_resolution_projection_checks_free_face_and_flattens_members():
    import numpy as np
    from magnetic_survey_json import digest

    manifest, payloads = make_complete_schema_fixture()
    result = manifest["result"]
    a = len(bundle.decode_array_member(
        next(m for m in manifest["members"] if m["name"] == result["model"]["chi_si"]["member"]),
        payloads[result["model"]["chi_si"]["member"]]))
    selected = np.asarray([i*(a-1)//7 for i in range(8)], dtype=np.int64)
    refs = dict(free_indices=None, matrix=None, diagonal=None, singular_values=None)
    for name, values, unit in (("selected_indices", selected, "index"),
                               ("point_spread", np.zeros((a, 8)), "1")):
        descriptor, raw = bundle.encode_array_member(values, name=f"resolution-{name}.npy", unit=unit)
        manifest["members"].append(descriptor)
        payloads[descriptor["name"]] = raw
        refs[name] = {"member": descriptor["name"]}
    result["diagnostics"] = dict(reason=None, resolution_kind="local_fixed_objective",
                                 resolution_arrays=refs, resources=None)
    manifest.pop("generation_sha256")
    manifest["generation_sha256"] = digest(manifest)
    view = bundle.build_local_result_view(manifest, payloads)
    point = view["diagnostics"]["resolution_arrays"]["point_spread"]
    assert point["shape"] == [a * 8] and point["data"] == [0.] * (a * 8)
    sensitivity = view["sensitivity"]
    assert sensitivity["kind"] == "development_column_l2"
    for name in ("physical_nT_per_si", "whitened_per_si"):
        assert sensitivity[name]["shape"] == [a]
        assert np.isfinite(sensitivity[name]["data"]).all()
        assert np.min(sensitivity[name]["data"]) >= 0
    assert view["claims"]["online_admitted"] is False


def test_rehashed_complete_result_cannot_change_residual_sign_or_prediction_rows():
    from magnetic_survey_json import digest

    for field in ("residual_nT", "rows"):
        manifest, payloads = make_complete_schema_fixture()
        manifest["result"]["prediction"][field] = {"member": "history-index.npy"}
        manifest.pop("generation_sha256")
        manifest["generation_sha256"] = digest(manifest)
        with pytest.raises(InputError):
            bundle.validate_bundle_container(manifest, payloads)


def test_rehashed_model_change_cannot_retain_old_predictions():
    manifest, payloads = make_complete_schema_fixture()
    payloads = dict(payloads)
    result = manifest["result"]
    member_name = result["model"]["chi_si"]["member"]
    descriptor = next(member for member in manifest["members"]
                      if member["name"] == member_name)
    model = bundle.decode_array_member(descriptor, payloads[member_name])
    model[0] = 0.001
    updated, raw = bundle.encode_array_member(model, name=member_name, unit="SI")
    index = next(index for index, member in enumerate(manifest["members"])
                 if member["name"] == member_name)
    manifest["members"][index] = updated
    payloads[member_name] = raw
    import hashlib
    import numpy as np
    result["model"]["sha256"] = hashlib.sha256(
        np.asarray(model, dtype="<f8", order="C").tobytes()).hexdigest()
    manifest.pop("generation_sha256")
    manifest["generation_sha256"] = digest(manifest)
    with pytest.raises(InputError, match="Prediction does not reproduce"):
        bundle.validate_bundle_container(manifest, payloads)


@pytest.mark.parametrize("mutation", ["original", "claims", "reference", "member_name", "unit", "request_semantics"])
def test_container_rejects_identity_claim_and_member_inventory_changes(mutation):
    manifest, payloads = make_manifest()
    changed = copy.deepcopy(manifest)
    if mutation == "original":
        changed["original"]["sha256"] = "b"*64
    elif mutation == "claims":
        changed["result"]["claims"]["online_admitted"] = True
    elif mutation == "reference":
        changed["result"]["history"]["index"]["member"] = "missing.npy"
    elif mutation == "member_name":
        changed["members"][0]["name"] = "../unsafe.npy"
    elif mutation == "unit":
        ref = changed["request_metadata"]["geometry"]["receivers_m"]["member"]
        next(member for member in changed["members"] if member["name"] == ref)["unit"] = "SI"
    else:
        changed["request_metadata"]["frame"]["vertical_positive"] = "down"
    unsigned = dict(changed)
    unsigned.pop("generation_sha256")
    changed["generation_sha256"] = digest(unsigned)
    with pytest.raises(InputError):
        bundle.validate_bundle_container(changed, payloads)


def test_pointer_swap_keeps_prior_generation_when_replacement_fails(tmp_path, monkeypatch):
    first, first_payloads = make_manifest("local_calibrate", "failed")
    first_written = bundle.write_bundle_generation(tmp_path / "bundles", first, first_payloads)
    current_before, _ = bundle.read_bundle_generation(tmp_path / "bundles")
    assert current_before["generation_sha256"] == first["generation_sha256"]

    second, second_payloads = make_manifest("local_evaluate", "ineligible")
    def reject_pointer_replace(*_args, **_kwargs):
        raise OSError("injected pointer interruption")
    monkeypatch.setattr(bundle.os, "replace", reject_pointer_replace)
    with pytest.raises(OSError, match="injected pointer interruption"):
        bundle.write_bundle_generation(tmp_path / "bundles", second, second_payloads)

    current_after, _ = bundle.read_bundle_generation(tmp_path / "bundles")
    assert current_after["generation_sha256"] == first["generation_sha256"]
    assert current_after["generation_sha256"] != second["generation_sha256"]
    assert (tmp_path / "bundles" / "generations" / first_written["generation"]).is_dir()


def test_partial_generation_write_keeps_prior_pointer(tmp_path, monkeypatch):
    first, first_payloads = make_manifest("local_calibrate", "failed")
    bundle.write_bundle_generation(tmp_path / "bundles", first, first_payloads)
    second, second_payloads = make_manifest("local_evaluate", "ineligible")

    def fail_fsync(_fd):
        raise OSError("injected storage failure")
    monkeypatch.setattr(bundle.os, "fsync", fail_fsync)
    with pytest.raises(OSError, match="injected storage failure"):
        bundle.write_bundle_generation(tmp_path / "bundles", second, second_payloads)
    current, _ = bundle.read_bundle_generation(tmp_path / "bundles")
    assert current["generation_sha256"] == first["generation_sha256"]


def test_read_rejects_member_corruption_and_unlisted_files(tmp_path):
    manifest, payloads = make_manifest()
    written = bundle.write_bundle_generation(tmp_path / "bundles", manifest, payloads)
    directory = tmp_path / "bundles" / "generations" / written["generation"]
    target = directory / manifest["members"][0]["name"]
    raw = target.read_bytes()
    target.write_bytes(raw[:-1] + bytes([raw[-1] ^ 1]))
    with pytest.raises(InputError):
        bundle.read_bundle_generation(tmp_path / "bundles")

    target.write_bytes(raw)
    (directory / "unexpected.bin").write_bytes(b"not in manifest")
    with pytest.raises(InputError):
        bundle.read_bundle_generation(tmp_path / "bundles")
