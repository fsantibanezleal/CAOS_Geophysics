"""Source-bound local profile derivatives. No solver or raw-data publication."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile


class ProfileIngestionError(ValueError):
    """A verified raw profile cannot produce a trustworthy local derivative."""


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _encode(value: dict) -> bytes:
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def ingest_profile(record: dict, raw_path: Path, root: Path) -> dict:
    """Parse only reviewed formats, retaining every row and explicit QC limitations."""
    fmt = record["format"]
    if fmt == "pygimli-ert-ohm":
        import ert as engine

        suffix = ".ohm"
    elif fmt == "pygimli-traveltime-sgt":
        import traveltime as engine

        suffix = ".sgt"
    else:
        raise ProfileIngestionError(f"unsupported profile format {fmt}")
    if raw_path.suffix.lower() != suffix:
        raise ProfileIngestionError(f"expected {suffix} original")
    with raw_path.open("rb") as stream:
        raw = stream.read(engine.MAX_INPUT_BYTES + 1)
    if len(raw) > engine.MAX_INPUT_BYTES or len(raw) != record["expected_bytes"] or _sha(raw) != record["sha256"]:
        raise ProfileIngestionError("original byte count or SHA-256 differs from the source ledger")

    if fmt == "pygimli-ert-ohm":
        survey = engine.parse_ohm_bytes(raw)
        arrays = {"sensor_xz_m": survey.sensors_xz_m.tolist(), "abmn_zero_based": survey.abmn.tolist(),
                  "resistance_ohm": survey.resistance_ohm.tolist()}
        frame = "local x/z metres; z positive upward, vertical datum unknown"
        quantity = "signed electrode resistance in ohms"
    else:
        survey = engine.parse_sgt_bytes(raw)
        arrays = {"sensor_xy_m": survey.sensor_xy_m.tolist(), "shot_geophone_zero_based": survey.shot_geophone.tolist(),
                  "time_s": survey.time_s.tolist()}
        frame = "local x/y metres by provider convention; vertical sign and datum unknown"
        quantity = "first-arrival time in seconds by provider convention"

    implementation = {"adapter_sha256": _sha(Path(__file__).read_bytes()),
                      "parser_sha256": _sha(Path(engine.__file__).read_bytes())}
    dataset = {
        "schema": "inverse-earth.local-profile-qc/v1",
        "source": {key: record[key] for key in ("source_id", "format", "sha256", "expected_bytes",
                                                  "rights_decision", "rights_statement", "citation")},
        "implementation": implementation, "coordinate_frame": frame, "quantity": quantity,
        "arrays": arrays, "qc": engine.qc(survey),
        "uncertainty": {"status": "not_supplied", "values": None},
        "inversion_performed": False, "model_eligible": False,
        "limitations": "QC flags retain all rows. Instrument uncertainty and complete datum are not supplied; "
                       "no geological truth or inversion is inferred. Local use only, no raw redistribution.",
    }
    encoded = _encode(dataset)
    digest = _sha(encoded)
    root = root.resolve()
    folder = root / "data/raw/processed" / record["source_id"]
    if not folder.resolve().is_relative_to(root / "data/raw/processed"):
        raise ProfileIngestionError("profile derivative path escapes local processed storage")
    folder.mkdir(parents=True, exist_ok=True)
    output = folder / f"{digest}.profile.json"
    if output.is_symlink():
        raise ProfileIngestionError("profile derivative is a symlink")
    if output.exists():
        if not output.is_file() or output.stat().st_size != len(encoded) or _sha(output.read_bytes()) != digest:
            raise ProfileIngestionError("immutable profile derivative differs from expected bytes")
    else:
        staged = None
        try:
            with tempfile.NamedTemporaryFile(prefix=".profile-", dir=folder, delete=False) as stream:
                staged = Path(stream.name)
                stream.write(encoded)
            try:
                os.link(staged, output)
            except FileExistsError as error:
                raise ProfileIngestionError("concurrent profile publication; rerun to verify") from error
        finally:
            if staged is not None:
                staged.unlink(missing_ok=True)
    return {"schema": "inverse-earth.local-profile-receipt/v1", "source_id": record["source_id"],
            "source_sha256": record["sha256"], "rights_decision": record["rights_decision"],
            "dataset_path": output.relative_to(root).as_posix(), "dataset_sha256": digest,
            "dataset_bytes": len(encoded), "qc": dataset["qc"], "inversion_performed": False,
            "model_eligible": False}
