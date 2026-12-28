"""User-byte binding and executable M04 local workflow controls."""
from __future__ import annotations

import csv
import copy
import builtins
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from magnetic_survey_support import encode, request, rehash


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "data-pipeline" / "run_magnetic_survey.py"


def _source_csv(document) -> bytes:
    width = 3 if document["observations"]["quantity"] == "secondary_enu_nT" else 1
    columns = ["E_nT", "N_nT", "U_nT"] if width == 3 else ["value_nT"]
    values = document["observations"]["values"]["data"]
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["row_id", *columns])
    for index, row_id in enumerate(document["acquisition"]["row_ids"]):
        writer.writerow([row_id, *[repr(float(value)) for value in values[index * width:(index + 1) * width]]])
    return output.getvalue().encode("utf-8")


def _request_for_original(original: bytes, document=None) -> bytes:
    document = request() if document is None else document
    digest = hashlib.sha256(original).hexdigest()
    document["source"]["original_sha256"] = digest
    document["source"]["original_bytes"] = len(original)
    document["processing"]["nodes"][0]["input_sha256"] = digest
    return encode(document)


def _run(args, data_root: Path):
    env = os.environ.copy()
    env["GEOPHYSICS_LOCAL_DATA_ROOT"] = str(data_root)
    return subprocess.run([sys.executable, "-B", str(SCRIPT), *map(str, args)],
                          capture_output=True, text=True, env=env, timeout=30)


def test_actual_user_bytes_and_reproduction(tmp_path):
    data_root = tmp_path / "research-data"
    data_root.mkdir()
    document = request()
    original = _source_csv(document)
    original_path = tmp_path / "original.dat"
    original_path.write_bytes(original)
    request_raw = _request_for_original(original)
    request_path = tmp_path / "request.json"
    request_path.write_bytes(request_raw)

    first_path = data_root / "run-a" / "geometry.json"
    first_path.parent.mkdir()
    first = _run(["validate", "--request", request_path, "--original", original_path,
                  "--output", first_path], data_root)
    assert first.returncode == 0, first.stdout + first.stderr
    first_receipt = json.loads(first.stdout)
    assert first_receipt["status"] == "validated"
    assert first_receipt["eligible_for_local_processing"] is True
    assert all(value is False for value in first_receipt["claims"].values())
    assert original_path.read_bytes() == original
    assert b"row_id,E_nT,N_nT,U_nT" not in first_path.read_bytes()

    second_path = data_root / "run-b" / "geometry.json"
    second_path.parent.mkdir()
    second = _run(["validate", "--request", request_path, "--original", original_path,
                   "--output", second_path], data_root)
    assert second.returncode == 0, second.stdout + second.stderr
    second_receipt = json.loads(second.stdout)
    assert second_receipt["geometry_seal_sha256"] == first_receipt["geometry_seal_sha256"]
    assert second_receipt["configuration_sha256"] == first_receipt["configuration_sha256"]
    assert second_path.read_bytes() == first_path.read_bytes()

    wrong_original = tmp_path / "wrong-original.dat"
    wrong_original.write_bytes(original + b"changed\n")
    rejected_output = data_root / "run-c" / "geometry.json"
    rejected_output.parent.mkdir()
    rejected = _run(["validate", "--request", request_path, "--original", wrong_original,
                     "--output", rejected_output], data_root)
    assert rejected.returncode == 2
    assert "do not match" in json.loads(rejected.stdout)["message"]
    assert not rejected_output.exists()


def test_prepare_binds_uploaded_csv_into_a_closed_request(tmp_path):
    data_root = tmp_path / "research-data"
    data_root.mkdir()
    template = request()
    measured = copy.deepcopy(template)
    measured_values = [((index % 29) - 14) * 0.125 for index in range(864)]
    measured["observations"]["values"]["data"] = measured_values
    rehash(measured, "observations/values")
    original = _source_csv(measured)
    original_path = tmp_path / "owner-survey.csv"
    original_path.write_bytes(original)
    template_path = tmp_path / "metadata-template.json"
    template_path.write_bytes(encode(template))

    prepared_path = data_root / "prepared" / "survey-request.json"
    prepared_path.parent.mkdir()
    prepared = _run(["prepare", "--template", template_path, "--original", original_path,
                     "--output", prepared_path], data_root)
    assert prepared.returncode == 0, prepared.stdout + prepared.stderr
    receipt = json.loads(prepared.stdout)
    assert receipt["status"] == "prepared"
    assert receipt["method_accepted"] is False
    assert receipt["online_admitted"] is False
    assert receipt["source_sha256"] == hashlib.sha256(original).hexdigest()
    assert receipt["source_bytes"] == len(original)

    prepared_document = json.loads(prepared_path.read_bytes())
    assert prepared_document["observations"]["values"]["data"] == measured_values
    assert prepared_document["source"]["original_sha256"] == hashlib.sha256(original).hexdigest()
    assert prepared_document["source"]["original_bytes"] == len(original)
    assert template_path.read_bytes() == encode(template)

    geometry_path = data_root / "prepared" / "geometry.json"
    replay = _run(["validate", "--request", prepared_path, "--original", original_path,
                   "--output", geometry_path], data_root)
    assert replay.returncode == 0, replay.stdout + replay.stderr
    assert json.loads(replay.stdout)["status"] == "validated"

    duplicate = _run(["prepare", "--template", template_path, "--original", original_path,
                      "--output", prepared_path], data_root)
    assert duplicate.returncode == 5
    assert json.loads(duplicate.stdout)["code"] == "durability"


def test_hash_bound_source_cannot_be_paired_with_different_observations(tmp_path):
    data_root = tmp_path / "research-data"
    data_root.mkdir()
    document = request()
    original = _source_csv(document)
    original_path = tmp_path / "original.csv"
    original_path.write_bytes(original)
    document["source"]["original_sha256"] = hashlib.sha256(original).hexdigest()
    document["source"]["original_bytes"] = len(original)
    document["processing"]["nodes"][0]["input_sha256"] = document["source"]["original_sha256"]
    document["observations"]["values"]["data"][0] = 1.0
    rehash(document, "observations/values")
    request_path = tmp_path / "mismatched-request.json"
    request_path.write_bytes(encode(document))

    output = data_root / "mismatch" / "geometry.json"
    output.parent.mkdir()
    result = _run(["validate", "--request", request_path, "--original", original_path,
                   "--output", output], data_root)
    assert result.returncode == 2
    assert "do not match the sealed observations" in json.loads(result.stdout)["message"]
    assert not output.exists()


@pytest.mark.parametrize("bad_csv", [
    lambda raw: b"\xef\xbb\xbf" + raw,
    lambda raw: raw.replace(b"\n", b"\r\n"),
    lambda raw: raw[:-1],
    lambda raw: raw.replace(b",0.0,", b",NaN,", 1),
    lambda raw: raw + b"extra,0,0,0\n",
    lambda raw: raw.replace(b"row_id,E_nT,N_nT,U_nT", b"row_id,N_nT,E_nT,U_nT", 1),
])
def test_owner_csv_rejection_never_publishes_prepared_request(tmp_path, monkeypatch, capsys, bad_csv):
    import run_magnetic_survey as cli

    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("GEOPHYSICS_LOCAL_DATA_ROOT", str(root))
    template = request()
    template_path, original = tmp_path / "template.json", tmp_path / "owner.csv"
    template_path.write_bytes(encode(template))
    raw = _source_csv(template)
    original.write_bytes(bad_csv(raw))
    output = root / "prepared.json"
    code = cli.main(["prepare", "--template", str(template_path), "--original", str(original), "--output", str(output)])
    error = json.loads(capsys.readouterr().out)
    assert code == 2 and error["schema"] == "magnetic-local-error-1"
    assert not output.exists() and original.read_bytes() == bad_csv(raw)


@pytest.mark.parametrize("wall", ["0", "-1", "120.01", "nan", "inf"])
def test_calibration_rejects_invalid_wall_cap_before_solver(tmp_path, monkeypatch, capsys, wall):
    import run_magnetic_survey as cli

    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("GEOPHYSICS_LOCAL_DATA_ROOT", str(root))
    doc = request()
    original = _source_csv(doc)
    source, config = tmp_path / "owner.csv", tmp_path / "request.json"
    source.write_bytes(original)
    config.write_bytes(_request_for_original(original, doc))
    original_import = builtins.__import__

    def guard(name, *args, **kwargs):
        if name in {"magnetic_candidate_matrix", "magnetic_exact_matrix", "magnetic_final_refit"}:
            raise AssertionError(f"solver imported for invalid cap: {name}")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guard)
    output = root / "calibration"
    code = cli.main(["calibrate", "--request", str(config), "--original", str(source),
                     "--output-dir", str(output), "--wall-seconds", wall])
    error = json.loads(capsys.readouterr().out)
    assert code == 2 and "wall-seconds" in error["message"]
    assert not output.exists() and source.read_bytes() == original


def test_owner_unresolved_rights_and_oversized_request_fail_closed(tmp_path, monkeypatch, capsys):
    import run_magnetic_survey as cli

    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("GEOPHYSICS_LOCAL_DATA_ROOT", str(root))
    doc = request()
    doc["source"]["rights"] = "unresolved"
    original = _source_csv(doc)
    source, config = tmp_path / "owner.csv", tmp_path / "request.json"
    source.write_bytes(original)
    config.write_bytes(_request_for_original(original, doc))
    output = root / "run"
    args = ["run", "--request", str(config), "--original", str(source), "--output-dir", str(output)]
    assert cli.main(args) == 2
    assert "rights" in json.loads(capsys.readouterr().out)["message"]
    assert not output.exists()
    with config.open("wb") as stream:
        stream.truncate(cli.MAX_REQUEST_BYTES + 1)
    assert cli.main(args) == 2
    assert "byte count" in json.loads(capsys.readouterr().out)["message"]
    assert not output.exists() and source.read_bytes() == original


def test_independently_authored_owner_csv_prepare_validate(tmp_path):
    root = tmp_path / "data"
    root.mkdir()
    template = request()
    template["source"].update(id="owner-control", citation="Authored owner CSV control")
    template_path = tmp_path / "template.json"
    template_path.write_bytes(encode(template))
    # Construct measurements independently of the template observation array.
    lines = ["row_id,E_nT,N_nT,U_nT"]
    expected = []
    for i, row_id in enumerate(template["acquisition"]["row_ids"]):
        values = (i * .125, -i * .25, 2.5 + i * .0625)
        expected.extend(values)
        lines.append(",".join([row_id, *(str(v) for v in values)]))
    original = ("\n".join(lines) + "\n").encode("utf-8")
    source, prepared = tmp_path / "owner.csv", root / "request.json"
    source.write_bytes(original)
    result = _run(["prepare", "--template", template_path, "--original", source, "--output", prepared], root)
    assert result.returncode == 0, result.stdout + result.stderr
    bound = json.loads(prepared.read_bytes())
    assert bound["observations"]["values"]["data"] == expected
    assert bound["source"]["original_sha256"] == hashlib.sha256(original).hexdigest()
    result = _run(["validate", "--request", prepared, "--original", source, "--output", root / "geometry.json"], root)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(result.stdout)["claims"]["full_method_accepted"] is False
    assert source.read_bytes() == original


@pytest.mark.parametrize("stage", ["candidate_matrix", "final_refit"])
def test_calibration_failure_exit_never_reports_success(tmp_path, monkeypatch, capsys, stage):
    import magnetic_candidate_matrix
    import magnetic_final_refit
    import run_magnetic_survey as cli

    root = tmp_path / "data"
    root.mkdir()
    monkeypatch.setenv("GEOPHYSICS_LOCAL_DATA_ROOT", str(root))
    doc = request()
    original = _source_csv(doc)
    source, config = tmp_path / "owner.csv", tmp_path / "request.json"
    source.write_bytes(original)
    config.write_bytes(_request_for_original(original, doc))
    def matrix(*_a, **kw):
        assert kw["wall_seconds"] == 120.
        return {"selected": None if stage == "candidate_matrix" else "candidate-01",
                "claims": {"candidate_matrix_complete": stage != "candidate_matrix"}}
    monkeypatch.setattr(magnetic_candidate_matrix, "run_matrix", matrix)
    def failed_refit(*_a, **_kw):
        assert stage == "final_refit"
        return {"status": "failed", "receipt_sha256": "a" * 64, "claims": {"method_accepted": False}}
    monkeypatch.setattr(magnetic_final_refit, "run_final_refit", failed_refit)
    code = cli.main(["calibrate", "--request", str(config), "--original", str(source),
                     "--output-dir", str(root / "run"), "--wall-seconds", "120"])
    receipt = json.loads(capsys.readouterr().out)
    assert code == 3 and receipt["status"] == "failed" and receipt["stage"] == stage
    assert not list(root.rglob("CURRENT.json"))


def test_sparse_selected_bundle_import_and_view(tmp_path):
    from magnetic_bundle_support import make_complete_schema_fixture
    import magnetic_survey_bundle as bundle

    root = tmp_path / "data"
    root.mkdir()
    manifest, payloads = make_complete_schema_fixture(sparse_selected=True, small_mesh=True)
    source, destination = root / "source", root / "imported"
    bundle.write_bundle_generation(source, manifest, payloads)
    imported = _run(["import", "--bundle-dir", source, "--output-dir", destination], root)
    assert imported.returncode == 0, imported.stdout + imported.stderr
    assert json.loads(imported.stdout)["selected"] == "candidate-01"
    reopened, arrays = bundle.read_bundle_generation(destination)
    assert reopened == manifest and arrays == payloads
    output = root / "view.json"
    view = _run(["view", "--bundle-dir", destination, "--output", output], root)
    assert view.returncode == 0, view.stdout + view.stderr
    projected = json.loads(output.read_bytes())
    assert projected["selected"] == "candidate-01"
    assert projected["history"][0]["phase"] == "irls_fixed"
    assert projected["claims"]["full_method_accepted"] is False


def test_calibration_orchestration_records_unaccepted_science(monkeypatch, tmp_path, capsys):
    import magnetic_candidate_matrix
    import magnetic_final_refit
    import run_magnetic_survey

    document = request()
    original = _source_csv(document)
    original_path = tmp_path / "original.dat"
    original_path.write_bytes(original)
    request_path = tmp_path / "request.json"
    request_path.write_bytes(_request_for_original(original, document))
    data_root = tmp_path / "research-data"
    data_root.mkdir()
    monkeypatch.setenv("GEOPHYSICS_LOCAL_DATA_ROOT", str(data_root))
    calls = []

    def matrix(raw, output, *, wall_seconds):
        calls.append((raw, output, wall_seconds))
        output.mkdir(parents=True)
        return {"selected": "candidate-01", "claims": {"candidate_matrix_complete": True}}

    def final_refit(raw, matrix_dir, output, *, wall_seconds):
        calls.append((raw, matrix_dir, output, wall_seconds))
        return {"status": "converged", "receipt_sha256": "a" * 64}

    monkeypatch.setattr(magnetic_candidate_matrix, "run_matrix", matrix)
    monkeypatch.setattr(magnetic_final_refit, "run_final_refit", final_refit)
    monkeypatch.setattr(magnetic_final_refit, "verify_final_refit",
                        lambda *args: {"status": "converged", "receipt_sha256": "a" * 64})
    result = run_magnetic_survey.main([
        "calibrate", "--request", str(request_path), "--original", str(original_path),
        "--output-dir", str(data_root / "run-01"),
    ])
    payload = json.loads(capsys.readouterr().out)
    assert result == 0
    assert payload["status"] == "calibrated"
    assert payload["method_accepted"] is False
    assert payload["online_admitted"] is False
    assert calls[0][0] == request_path.read_bytes()
    assert calls[1][0] == request_path.read_bytes()
    assert calls[1][2].name == "final-refit-candidate-01.json"


def test_output_cannot_escape_external_data_root(tmp_path):
    data_root = tmp_path / "research-data"
    data_root.mkdir()
    document = request()
    original = _source_csv(document)
    original_path = tmp_path / "original.dat"
    original_path.write_bytes(original)
    request_path = tmp_path / "request.json"
    request_path.write_bytes(_request_for_original(original, document))
    outside = tmp_path / "outside.json"
    result = _run(["validate", "--request", request_path, "--original", original_path,
                   "--output", outside], data_root)
    assert result.returncode == 2
    assert not outside.exists()


def test_closed_request_rejection_precedes_numerical_import(monkeypatch, tmp_path, capsys):
    import run_magnetic_survey

    data_root = tmp_path / "research-data"
    data_root.mkdir()
    request_path = tmp_path / "invalid-request.json"
    request_path.write_bytes(b"{}")
    original_path = tmp_path / "original.csv"
    original_path.write_bytes(b"unparsed source bytes\n")
    monkeypatch.setenv("GEOPHYSICS_LOCAL_DATA_ROOT", str(data_root))
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        if name in {"numpy", "magnetic_survey", "magnetic_survey_bundle", "magnetic_candidate_matrix"}:
            raise AssertionError(f"numerical module imported before request admission: {name}")
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    code = run_magnetic_survey.main([
        "validate", "--request", str(request_path), "--original", str(original_path),
        "--output", str(data_root / "rejected.json"),
    ])
    assert code == 2
    error = json.loads(capsys.readouterr().out)
    assert error["schema"] == "magnetic-local-error-1"
    assert error["code"] == "type"
    assert not (data_root / "rejected.json").exists()


def test_export_rejects_missing_solver_receipts_before_creating_bundle(tmp_path):
    data_root = tmp_path / "research-data"
    data_root.mkdir()
    matrix_dir = data_root / "matrix"
    matrix_dir.mkdir()
    request_path = tmp_path / "request.json"
    request_path.write_bytes(encode(request()))
    freeze_path = data_root / "freeze.json"
    freeze_path.write_text("{}", encoding="utf-8")
    outer_path = data_root / "outer.json"
    outer_path.write_text("{}", encoding="utf-8")
    output_dir = data_root / "result-bundle"

    result = _run([
        "export", "--request", request_path, "--matrix-dir", matrix_dir,
        "--freeze", freeze_path, "--outer-result", outer_path,
        "--output-dir", output_dir,
    ], data_root)

    assert result.returncode == 2
    error = json.loads(result.stdout)
    assert error["schema"] == "magnetic-local-error-1"
    assert error["code"] == "processing"
    assert not output_dir.exists()


def test_import_revalidates_and_roundtrips_a_completed_bundle(tmp_path):
    from magnetic_bundle_support import make_complete_schema_fixture
    import magnetic_survey_bundle

    data_root = tmp_path / "research-data"
    data_root.mkdir()
    manifest, payloads = make_complete_schema_fixture()
    source = data_root / "exported"
    destination = data_root / "imported"
    magnetic_survey_bundle.write_bundle_generation(source, manifest, payloads)

    result = _run([
        "import", "--bundle-dir", source, "--output-dir", destination,
    ], data_root)

    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "imported"
    assert report["result_status"] == "complete"
    assert report["generation_sha256"] == manifest["generation_sha256"]
    assert report["claims"] == {
        "full_method_accepted": False,
        "field_source_verified": False,
        "geology_truth_known": False,
        "online_admitted": False,
    }
    reopened, reopened_payloads = magnetic_survey_bundle.read_bundle_generation(destination)
    assert reopened == manifest
    assert reopened_payloads == payloads


def test_view_exports_verified_local_result_for_browser_inspection(tmp_path):
    from magnetic_bundle_support import make_complete_schema_fixture
    import magnetic_survey_bundle

    data_root = tmp_path / "research-data"
    data_root.mkdir()
    bundle_dir = data_root / "exported"
    view_path = data_root / "result-view.json"
    manifest, payloads = make_complete_schema_fixture()
    magnetic_survey_bundle.write_bundle_generation(bundle_dir, manifest, payloads)

    result = _run(["view", "--bundle-dir", bundle_dir, "--output", view_path], data_root)

    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(result.stdout)
    view = json.loads(view_path.read_bytes())
    assert report["status"] == "view_exported"
    assert report["generation_sha256"] == manifest["generation_sha256"]
    assert view["schema"] == "magnetic-local-result-view-1"
    assert view["rows"] and view["model"]["chi_si"]["data"] == [0.0] * 528
    assert view["claims"]["full_method_accepted"] is False
    assert not report["online_admitted"]

    repeated = _run(["view", "--bundle-dir", bundle_dir, "--output", view_path], data_root)
    assert repeated.returncode == 5
    assert json.loads(repeated.stdout)["code"] == "durability"


def test_import_refuses_overlapping_and_existing_destination_stores(tmp_path):
    from magnetic_bundle_support import make_manifest
    import magnetic_survey_bundle

    data_root = tmp_path / "research-data"
    data_root.mkdir()
    source = data_root / "exported"
    source.mkdir()
    manifest, payloads = make_manifest()
    magnetic_survey_bundle.write_bundle_generation(source, manifest, payloads)

    overlap = _run(["import", "--bundle-dir", source,
                    "--output-dir", source / "nested"], data_root)
    assert overlap.returncode == 2
    assert "must not overlap" in json.loads(overlap.stdout)["message"]

    existing = _run(["import", "--bundle-dir", source,
                     "--output-dir", source], data_root)
    assert existing.returncode == 5
    assert json.loads(existing.stdout)["code"] == "durability"
