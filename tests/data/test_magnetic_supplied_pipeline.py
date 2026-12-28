import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
import magnetic_supplied_pipeline as pipeline
from magnetic_reference_correction import COLUMNS


def config(body, mode="levelled_anomaly"):
    return {"schema": "magnetic-supplied-pipeline-config-1",
            "source": {"id": "control", "sha256": pipeline.sha(body), "citation": "Authored planar control",
                       "rights": "local_processing", "kind": "authored_synthetic",
                       "processing_evidence": "Authored field before leveling",
                       "height_reference": "local datum metres", "height_kind": "common_datum_elevation",
                       "height_evidence": "Authored constant height",
                       "crs": "EPSG:26711"},
            "mode": mode, "mapping": None if mode == "aligned_raw_total" else dict(pipeline.MAPPING),
            "settings": {"grid_spacing_m": 10, "holdout_fraction": 0.2, "seed": "supplied-control"},
            "reference_correction": None, "tie_leveling": None, "upstream": []}


def survey(raw=False):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=COLUMNS if raw else pipeline.FIELDS, lineterminator="\n")
    writer.writeheader()
    for role, count in (("flight", 6), ("tie", 3)):
        for line in range(count):
            for step in range(6):
                x, y = (step * 10, line * 10) if role == "flight" else (line * 20 + 10, step * 10)
                anomaly = 100 + 2*x + 3*y + (5 if role == "flight" else 0)
                row = dict(easting=x, northing=y, line_id=f"{role}{line}", line_role=role,
                           sensor_height_m=100, sample_order=step)
                if raw:
                    row.update(total_nt=50000+anomaly, base_nt=50003, base_reference_nt=50000,
                               main_field_nt=49997, total_sigma_nt=1, base_sigma_nt=1,
                               base_reference_sigma_nt=1, main_field_sigma_nt=1)
                else:
                    row["value"] = anomaly
                writer.writerow(row)
    return stream.getvalue().encode()


def leveling():
    return {"heldout_tie_ids": ["tie1"], "max_height_difference_m": 0,
            "max_segment_length_m": 11, "reference_evidence": "Authored common datum and fixed ties",
            "common_vertical_datum": True, "fixed_reference_ties": True}


def test_documented_fixture_runs():
    fixture = ROOT / "tests/fixtures/m03-supplied"
    result = pipeline.run((fixture / "survey.csv").read_bytes(),
                          json.loads((fixture / "config.json").read_text(encoding="utf-8")))
    assert result["tie_leveling"]["validation"]["afterRmse"] == pytest.approx(0)
    assert result["processing"]["heldout_interpolation"]["rmse"] == pytest.approx(0)


def test_leveling_handoff_and_holdout_isolation():
    body = survey()
    cfg = config(body, "prelevel_anomaly")
    cfg["tie_leveling"] = leveling()
    result = pipeline.run(body, cfg)
    fit = result["tie_leveling"]
    assert all(o["offset"] == 5 for o in fit["offsets"])
    assert fit["validation"]["afterRmse"] == pytest.approx(0)
    assert fit["output_rows_sha256"] != fit["parent_rows_sha256"]
    assert result["processing"]["source"]["sha256"] == fit["output_rows_sha256"]
    assert result["processing"]["heldout_interpolation"]["rmse"] == pytest.approx(0)
    rows = list(csv.DictReader(io.StringIO(body.decode())))
    for row in rows:
        if row["line_id"] == "tie1":
            row["value"] = str(float(row["value"]) + 1000)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=pipeline.FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    changed = stream.getvalue().encode()
    cfg["source"]["sha256"] = pipeline.sha(changed)
    other = pipeline.run(changed, cfg)
    assert other["tie_leveling"]["offsets"] == fit["offsets"]
    assert other["tie_leveling"]["validation"]["afterRmse"] > 900


def test_raw_correction_and_refusal_of_double_processing():
    body = survey(raw=True)
    cfg = config(body, "aligned_raw_total")
    cfg["reference_correction"] = {"citation": "Authored aligned channels", "independent_channel_errors": True,
                                   "aligned_channels": True}
    result = pipeline.run(body, cfg)
    assert result["reference_correction"]["rows"][0]["anomaly_nt"] == 105
    assert result["reference_correction"]["rows"][0]["sigma_nt"] == 2
    cfg["reference_correction"]["aligned_channels"] = False
    with pytest.raises(ValueError, match="Aligned"):
        pipeline.run(body, cfg)
    cfg = config(survey())
    cfg["tie_leveling"] = leveling()
    with pytest.raises(ValueError, match="levelled again"):
        pipeline.run(survey(), cfg)
    cfg["tie_leveling"] = None
    cfg["reference_correction"] = {"citation": "invalid"}
    with pytest.raises(ValueError, match="forbidden"):
        pipeline.run(survey(), cfg)


def test_source_pin_geometry_and_cli(tmp_path):
    body = survey()
    cfg = config(body, "prelevel_anomaly")
    cfg["tie_leveling"] = dict(leveling(), max_segment_length_m=5)
    with pytest.raises(ValueError, match="segment"):
        pipeline.run(body, cfg)
    cfg["source"]["height_kind"] = "terrain_clearance"
    with pytest.raises(ValueError, match="common-datum"):
        pipeline.run(body, cfg)
    cfg["source"]["height_kind"] = "common_datum_elevation"
    cfg["tie_leveling"] = None
    with pytest.raises(ValueError, match="SHA-256"):
        pipeline.run(body + b"\n", cfg)
    cfg["source"]["crs"] = "EPSG:4326"
    with pytest.raises(ValueError, match="projected"):
        pipeline.run(body, cfg)
    cfg["source"]["crs"] = "EPSG:26711"
    source, settings, output = (tmp_path / x for x in ("survey.csv", "config.json", "result.json"))
    source.write_bytes(body)
    settings.write_text(json.dumps(cfg), encoding="utf-8")
    command = [sys.executable, "-B", str(ROOT / "data-pipeline/magnetic_supplied_pipeline.py"),
               "--csv", str(source), "--config", str(settings), "--output", str(output)]
    subprocess.run(command, check=True, capture_output=True)
    saved = output.read_bytes()
    assert json.loads(saved)["eligibility"]["field_accuracy_accepted"] is False
    assert subprocess.run(command, capture_output=True).returncode != 0
    assert output.read_bytes() == saved


@pytest.mark.skipif(not os.environ.get("GEOPHYSICS_AMARGOSA_ARCHIVE"), reason="External pinned USGS archive required")
def test_pinned_amargosa_processed_anomaly():
    import magnetic_amargosa as amargosa
    from sources import load_ledger
    record = load_ledger()[amargosa.SOURCE_ID]
    archive = amargosa.read_source(Path(os.environ["GEOPHYSICS_AMARGOSA_ARCHIVE"]), record)
    rows, selection = amargosa.select_tracks(archive)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=pipeline.FIELDS, lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow(dict(easting=r["E"], northing=r["N"], value=r["anomaly_nT"], line_id=r["track_id"],
                             line_role=r["role"], sensor_height_m=r["radar_height_m"], sample_order=r["sample_order"]))
    body = stream.getvalue().encode()
    assert pipeline.sha(body) == "a3875fd1a3c190c23dc5530fefc579f54e63574fd60492a58d5433866de29029"
    cfg = config(body)
    cfg["source"].update(id=amargosa.SOURCE_ID, citation=record["citation"], kind="field_declared",
                         processing_evidence="USGS OFR 00-188 levelled anomaly, no repeated correction",
                         height_reference="radar clearance above terrain", height_kind="terrain_clearance",
                         height_evidence="USGS OFR 00-188",
                         crs="EPSG:26711")
    cfg["settings"].update(grid_spacing_m=100, seed="m03-local-v1")
    cfg["upstream"] = [{"sha256": archive["sha256"], "citation": record["citation"],
                        "transformation": "Pinned fixed-width parse, NAD27 UTM projection and representative track selection"}]
    result = pipeline.run(body, cfg)
    assert archive["sha256"] == "2698b48a79822f28122f7f8bcd49d0d28c3c103340ddc0012fee0228866ec22c"
    assert selection["selected_row_count"] == len(result["processing"]["survey_samples"]) == 1194
    assert result["reference_correction"] is result["tie_leveling"] is None
    score = result["processing"]["heldout_interpolation"]
    assert score["heldout_line_ids"] == ["F006", "F007", "F008"]
    assert score["heldout_row_count"] == 226
    assert score["supported_heldout_row_count"] == 225
    assert score["rmse"] == pytest.approx(33.072451783594346, abs=1e-7)
    assert sum(map(sum, result["processing"]["grid"]["support_mask"])) == 2101
    assert not result["eligibility"]["field_accuracy_accepted"]
