"""Intake preserves acquisition rows and explicit physical metadata."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from magnetic_survey_intake import assemble
from run_magnetic_survey import _verify_original
from magnetic_survey_json import parse_request

ROOT = Path(__file__).resolve().parents[2]


def inputs(quantity="linear_tmi_nT", recorded=False):
    doc = json.loads((ROOT / f"tests/fixtures/magnetic_survey/generated/requests/S2-A-{quantity}.json").read_bytes())
    def data(value):
        return value["data"]
    mesh = doc["geometry"]["mesh"]
    prior = dict(doc["prior"])
    for key in ("lower_si", "upper_si", "start_si", "reference_si", "lengths_m"):
        prior[key] = data(prior[key])
    metadata = dict(source={k: v for k, v in doc["source"].items() if k not in ("original_sha256", "original_bytes")},
                    frame=dict(doc["frame"], origin=data(doc["frame"]["origin"])),
                    inducing_field=doc["inducing_field"], quantity=quantity,
                    timestamp_policy="recorded_utc" if recorded else "unavailable_declared", geometry_basis="Authored test geometry",
                    mesh={k: data(v) for k, v in mesh.items()},
                    partition={"block_width_m": data(doc["geometry"]["partition"]["block_width_m"]),
                               "buffer_m": doc["geometry"]["partition"]["buffer_m"]},
                    prior=prior, noise={k: doc["noise"][k] for k in ("basis", "citation", "cross_partition_dependence")},
                    policy={k: doc["policy"][k] for k in ("resource_profile", "optimizer_binding")})
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    components = ["E_nT", "N_nT", "U_nT"] if quantity == "secondary_enu_nT" else ["value_nT"]
    width = len(components)
    writer.writerow(["row_id", "group_id", "easting_m", "northing_m", "up_m", "qc_reason",
                     *(["timestamp_utc"] if recorded else []), *components, *("sd_"+c for c in components)])
    xyz = data(doc["geometry"]["receivers_m"])
    values = data(doc["observations"]["values"])
    sd = data(doc["noise"]["values"])
    for i, row_id in enumerate(doc["acquisition"]["row_ids"]):
        writer.writerow([row_id, doc["acquisition"]["group_ids"][i], *xyz[3*i:3*i+3],
                         doc["geometry"]["qc_reason"][i], *(["2026-01-01T00:00:00Z"] if recorded else []),
                         *values[width*i:width*(i+1)], *sd[width*i:width*(i+1)]])
    return json.dumps(metadata).encode(), stream.getvalue().encode(), doc


@pytest.mark.parametrize("quantity", ["linear_tmi_nT", "exact_total_anomaly_nT", "secondary_enu_nT"])
@pytest.mark.parametrize("recorded", [False, True])
def test_intake_preserves_measurements_and_binds_both_inputs(quantity, recorded):
    metadata, table, original_doc = inputs(quantity, recorded)
    request, normalized, receipt = assemble(metadata, table)
    handle = parse_request(request)
    _verify_original(handle, request, normalized)
    result = json.loads(request)
    assert result["geometry"] == original_doc["geometry"]
    assert result["observations"] == original_doc["observations"]
    assert result["noise"] == original_doc["noise"]
    assert result["acquisition"]["row_ids"] == original_doc["acquisition"]["row_ids"]
    assert result["acquisition"]["timestamps"] == (["2026-01-01T00:00:00Z"] * 288 if recorded else None)
    assert json.loads(receipt)["inputs"]["table_sha256"] == hashlib.sha256(table).hexdigest()
    assert json.loads(receipt)["outputs"]["observations_sha256"] == hashlib.sha256(normalized).hexdigest()


def test_intake_rejects_ambiguous_and_invalid_inputs():
    metadata, table, _ = inputs()
    for bad in (table.replace(b"easting_m", b"longitude", 1), table.replace(b"\n", b"\r\n"),
                table.replace(b"accepted", b"unknown", 1)):
        with pytest.raises(ValueError):
            assemble(metadata, bad)
    with pytest.raises(ValueError):
        assemble(b'{"source":1,"source":2}', table)


def test_cli_reproduces_intake_and_detects_tampering(tmp_path):
    metadata, table, _ = inputs()
    meta_path, table_path = tmp_path / "metadata.json", tmp_path / "acquisition.csv"
    meta_path.write_bytes(metadata)
    table_path.write_bytes(table)
    root = tmp_path / "data"
    root.mkdir()
    output = root / "intake"
    env = dict(os.environ, GEOPHYSICS_LOCAL_DATA_ROOT=str(root), PYTHONDONTWRITEBYTECODE="1")
    base = [sys.executable, "-B", str(ROOT / "data-pipeline/run_magnetic_survey.py")]
    args = ["--metadata", str(meta_path), "--table", str(table_path)]
    created = subprocess.run([*base, "intake", *args, "--output-dir", str(output)],
                             env=env, capture_output=True, text=True, timeout=30)
    assert created.returncode == 0, created.stdout + created.stderr
    verify = [*base, "verify-intake", *args, "--intake-dir", str(output)]
    valid = subprocess.run(verify, env=env, capture_output=True, text=True, timeout=30)
    assert valid.returncode == 0, valid.stdout + valid.stderr
    (output / "observations.csv").write_bytes(b"altered\n")
    invalid = subprocess.run(verify, env=env, capture_output=True, text=True, timeout=30)
    assert invalid.returncode != 0
