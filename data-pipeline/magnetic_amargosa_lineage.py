"""Private, source-bound Amargosa channel lineage and optional residual tie fit."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

from magnetic_amargosa import DEFAULT_BOUNDS, select_tracks
from magnetic_amargosa_full import SOURCE_ID, audit_and_select
from magnetic_processing import Observation, _crossover_interpolation, _strict_json
from magnetic_tie_leveling import level_magnetic_ties
from sources import load_ledger, local_data_root


STAGES = ("uncorrected_tmi_nT", "diurnally_corrected_tmi_nT", "igrf_removed_tmi_nT", "levelled_tmi_nT")
MAX_SIDECAR_BYTES = 16 * 1024 * 1024


def _sha(body):
    return hashlib.sha256(body).hexdigest()


def _number(value, name):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number")
    return float(value)


def _text(value, name):
    if not isinstance(value, str) or not value.strip() or len(value) > 512:
        raise ValueError(f"{name} must be nonempty text of at most 512 characters")
    return value.strip()


def _heights(body, source_hash, indices):
    if type(body) is not bytes or not 0 < len(body) <= MAX_SIDECAR_BYTES:
        raise ValueError("Sensor trajectory must be 1 byte to 16 MiB")
    doc = _strict_json(body)
    if not isinstance(doc, dict) or set(doc) != {
        "schema", "source_sha256", "vertical_datum", "reference", "sensor_position_basis", "heights"
    } or doc["schema"] != "amargosa-sensor-trajectory-1" or doc["source_sha256"] != source_hash:
        raise ValueError("Sensor trajectory must bind the exact source SHA-256 and schema")
    datum = _text(doc["vertical_datum"], "vertical_datum")
    reference = _text(doc["reference"], "reference")
    basis = _text(doc["sensor_position_basis"], "sensor_position_basis")
    if basis != "magnetometer sensor elevation in metres":
        raise ValueError("Only independently established magnetometer sensor elevations are eligible")
    if not isinstance(doc["heights"], list) or len(doc["heights"]) != len(indices):
        raise ValueError("Trajectory must cover exactly the selected track records")
    heights = {}
    for entry in doc["heights"]:
        if not isinstance(entry, dict) or set(entry) != {"source_record_index", "sensor_elevation_m"}:
            raise ValueError("Invalid trajectory record")
        index = entry["source_record_index"]
        if type(index) is not int or index in heights or index not in indices:
            raise ValueError("Unknown or duplicate trajectory source record index")
        heights[index] = _number(entry["sensor_elevation_m"], "sensor_elevation_m")
    return heights, dict(sha256=_sha(body), vertical_datum=datum, reference=reference,
                         sensor_position_basis=basis)


def _residual_fit(tracks, by_index, source_hash, sidecar, heldout_ties, max_height_difference,
                  max_segment_length):
    indices = {row["source_record_index"] for row in tracks}
    heights, receipt = _heights(sidecar, source_hash, indices)
    height_limit = _number(max_height_difference, "max_height_difference")
    segment_limit = _number(max_segment_length, "max_segment_length")
    if height_limit < 0 or segment_limit <= 0:
        raise ValueError("Height tolerance must be nonnegative and segment limit positive")
    points, previous = [], {}
    for row in sorted(tracks, key=lambda r: (r["role"], r["track_id"], r["sample_order"])):
        index = row["source_record_index"]
        key = row["role"], row["track_id"]
        xy = row["E"], row["N"]
        if key in previous and math.dist(previous[key], xy) > segment_limit:
            raise ValueError("Track segment exceeds declared interpolation length; split the ROI")
        previous[key] = xy
        points.append(Observation(*xy, by_index[index]["igrf_removed_tmi_nT"], row["track_id"],
                                  row["role"], heights[index], row["sample_order"]))
    crossings = _crossover_interpolation(points)["crossings"]
    fit = level_magnetic_ties(crossings, sorted({p.line_id for p in points if p.line_role == "flight"}),
                              heldout_ties, height_limit)
    return dict(trajectory=receipt, max_segment_length_m=segment_limit,
                input_channel="igrf_removed_tmi_nT", fit=fit,
                interpretation="Diagnostic residual offsets relative to fixed ties; never applied to provider levelled data")


def process_archive(path, *, bounds=DEFAULT_BOUNDS, sidecar=None, heldout_ties=(),
                    max_height_difference=None, max_segment_length=None, flight_cluster_m=200.,
                    tie_cluster_m=500., orientation_limit_deg=30.):
    """Verify the ledger-pinned archive before deriving any source-bound receipt."""
    if sidecar is None and (heldout_ties or max_height_difference is not None or max_segment_length is not None):
        raise ValueError("Residual leveling requires an independent sensor trajectory")
    if sidecar is not None and (not heldout_ties or max_height_difference is None or max_segment_length is None):
        raise ValueError("Residual leveling requires held-out ties and both physical tolerances")
    record = load_ledger()[SOURCE_ID]
    summary, rows = audit_and_select(Path(path), record, bounds=tuple(bounds))
    if record["rights_decision"] not in {"provider-link-only", "mirror", "derivative-only"} or not rows:
        raise ValueError("Source rights or empty selection prevent local processing")
    data = dict(source_record_indices=[r["source_record_index"] for r in rows],
                line_ids=[r["line_id"] for r in rows],
                easting_m=np.array([r["easting_nad27_utm11_m"] for r in rows]),
                northing_m=np.array([r["northing_nad27_utm11_m"] for r in rows]),
                levelled_anomaly_nT=np.array([r["levelled_tmi_nT"] for r in rows]),
                radar_height_m=np.array([r["radar_clearance_reported_m"] for r in rows]))
    tracks, manifest = select_tracks(data, bounds=tuple(bounds), flight_cluster_m=flight_cluster_m,
                                     tie_cluster_m=tie_cluster_m, orientation_limit_deg=orientation_limit_deg)
    by_index = {r["source_record_index"]: r for r in rows}
    differences = []
    for track in tracks:
        row = by_index[track["source_record_index"]]
        values = [_number(row[key], key) for key in STAGES]
        differences.append(dict(source_record_index=track["source_record_index"], track_id=track["track_id"],
                                stage_differences_nt=[b - a for a, b in zip(values, values[1:])]))
    residual = None if sidecar is None else _residual_fit(
        tracks, by_index, summary["source_sha256"], sidecar, heldout_ties, max_height_difference, max_segment_length)
    return dict(schema="amargosa-correction-lineage-1", source_id=SOURCE_ID,
                source_sha256=summary["source_sha256"], rights_decision=record["rights_decision"],
                citation=record["citation"], selection=manifest, stages=list(STAGES),
                difference_definition="next provider channel minus previous provider channel, nT",
                rows=differences, residual_leveling=residual,
                limitations=["Provider channel differences are observations, not independently reproduced corrections.",
                             "No aligned base reference, uncertainty channels or navigation corrections are supplied.",
                             "Radar clearance and GPS MSL are not magnetometer sensor elevations.",
                             "No correction is reapplied to the provider levelled channel; no inversion or release acceptance."])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="locally supplied pinned gzip")
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="new receipt under external data root")
    parser.add_argument("--bounds", type=float, nargs=4, default=DEFAULT_BOUNDS)
    parser.add_argument("--flight-cluster-m", type=float, default=200.)
    parser.add_argument("--tie-cluster-m", type=float, default=500.)
    parser.add_argument("--orientation-limit-deg", type=float, default=30.)
    parser.add_argument("--sensor-trajectory", type=Path)
    parser.add_argument("--heldout-tie", action="append", default=[])
    parser.add_argument("--max-height-difference", type=float)
    parser.add_argument("--max-segment-length", type=float)
    args = parser.parse_args(argv)
    try:
        root = local_data_root(args.data_root)
        output = args.output.resolve()
        if not output.is_relative_to(root) or output == root or args.output.is_symlink() or output.exists():
            raise ValueError("Output must be a new file under the external data root")
        sidecar = None
        if args.sensor_trajectory:
            with args.sensor_trajectory.open("rb") as stream:
                sidecar = stream.read(MAX_SIDECAR_BYTES + 1)
        result = process_archive(args.input, bounds=args.bounds, sidecar=sidecar, heldout_ties=args.heldout_tie,
                                 max_height_difference=args.max_height_difference,
                                 max_segment_length=args.max_segment_length, flight_cluster_m=args.flight_cluster_m,
                                 tie_cluster_m=args.tie_cluster_m, orientation_limit_deg=args.orientation_limit_deg)
        encoded = json.dumps(result, allow_nan=False, separators=(",", ":")).encode("utf-8")
        with output.open("xb") as stream:
            stream.write(encoded)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(2, f"Lineage processing failed: {error}\n")
    print(json.dumps(dict(rows=len(result["rows"]), sha256=_sha(encoded), residual_fit=result["residual_leveling"] is not None)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
