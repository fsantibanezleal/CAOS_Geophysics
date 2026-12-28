"""Discover and screen a fixed licensed field survey. Never run an inverse."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
from urllib.parse import urlparse
from urllib.request import urlopen

import numpy as np

from mt_field_qc import MTFieldQCError, _line_value, _raw_tensor, _sections, inspect_edi, tensor_gate

BASE = "https://ausmt.auscope.org.au/data/"
SURVEY = "auslamp-sa-eyre-ki-2014"
MAX_EDI = 1_000_000
MAX_INDEX = 64 * 1024 * 1024
ID = re.compile(r"[A-Za-z0-9_-]{1,80}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fetch(url: str, limit: int) -> bytes:
    if not url.startswith(BASE):
        raise ValueError("unapproved source origin")
    with urlopen(url, timeout=30) as response:
        final = urlparse(response.geturl())
        if final.scheme != "https" or final.netloc != "ausmt.auscope.org.au":
            raise ValueError("unexpected source redirect")
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("source exceeds byte bound")
    return data


def discover() -> dict:
    """Snapshot every EDI in the preselected survey, in station-ID order."""
    cat_bytes = fetch(BASE + "mtcat.json", MAX_INDEX)
    index_bytes = fetch(BASE + "manifest.json", MAX_INDEX)
    cat, index = json.loads(cat_bytes), json.loads(index_bytes)
    if cat["portal"]["schema"] != "mtcat" or cat["portal"]["version"] != "2.0":
        raise ValueError("unsupported catalogue schema")
    surveys = [s for s in cat["surveys"] if s["survey_id"] == SURVEY]
    if len(surveys) != 1 or surveys[0]["license"] != "CC-BY-4.0" or surveys[0]["access"] != "open":
        raise ValueError("survey rights unresolved")
    survey = surveys[0]
    ids = sorted(s["station_id"] for s in cat["stations"] if s["survey_id"] == SURVEY)
    files = [f for f in index["files"] if f.get("format") == "edi" and f.get("ausmt_id") in ids]
    by_id = {}
    for f in files:
        sid = f["ausmt_id"]
        if sid in by_id:
            raise ValueError("duplicate station EDI")
        by_id[sid] = f
    if not ids or len(ids) != len(set(ids)) or len(ids) != survey["n_stations"]:
        raise ValueError("incomplete survey catalogue")
    rows = []
    for sid in ids:
        f = by_id.get(sid)
        if not f:
            rows.append({"station_id": sid, "edi": None})
            continue
        rows.append({"station_id": sid, "edi": {k: f[k] for k in
            ("station", "url", "size", "sha256", "license", "custodian")}})
    result = {"schema": "m06-field-candidate-manifest/1", "survey_id": SURVEY,
              "survey_title": survey["title"], "organisation": survey["organisation"],
              "contributors": survey.get("contributors", []),
              "related_identifiers": survey.get("related_identifiers", []),
              "license": survey["license"], "access": survey["access"],
              "catalogue_sha256": sha(cat_bytes), "download_index_sha256": sha(index_bytes),
              "catalogue_generated_at": cat["portal"].get("generated_at"), "stations": rows}
    validate_manifest(result)
    return result


def validate_manifest(manifest: dict) -> None:
    if manifest.get("schema") != "m06-field-candidate-manifest/1" or manifest.get("survey_id") != SURVEY:
        raise ValueError("unexpected survey")
    if manifest.get("license") != "CC-BY-4.0" or manifest.get("access") != "open":
        raise ValueError("unresolved rights")
    for key in ("catalogue_sha256", "download_index_sha256"):
        if not SHA.fullmatch(manifest[key]):
            raise ValueError("invalid index hash")
    rows = manifest["stations"]
    if not 1 <= len(rows) <= 100:
        raise ValueError("station count outside bound")
    seen = set()
    for row in rows:
        sid, edi = row["station_id"], row["edi"]
        if not re.fullmatch(r"au\." + re.escape(SURVEY) + r"\.[A-Za-z0-9_-]{1,80}", sid) or sid in seen:
            raise ValueError("invalid or duplicate station identity")
        seen.add(sid)
        if edi is None:
            continue
        station = edi["station"]
        if (not ID.fullmatch(station) or sid != "au." + SURVEY + "." + station or
            edi["url"] != "edi/" + SURVEY + "/" + station + ".edi" or
            edi["license"] != "CC-BY-4.0" or not edi["custodian"] or
            type(edi["size"]) is not int or not 0 < edi["size"] <= MAX_EDI or
            not SHA.fullmatch(edi["sha256"])):
            raise ValueError("invalid EDI identity or rights")
    if [r["station_id"] for r in rows] != sorted(seen):
        raise ValueError("station order is not canonical")


def verify_bytes(data: bytes, edi: dict) -> None:
    if len(data) != edi["size"] or sha(data) != edi["sha256"]:
        raise ValueError("EDI byte identity mismatch")


def station_provenance(manifest: dict) -> dict:
    """Check custodian-input identity against each public station record."""
    validate_manifest(manifest)
    records = []
    for row in manifest["stations"]:
        edi = row["edi"]
        if edi is None:
            records.append({"station_id": row["station_id"], "status": "no_licensed_edi"})
            continue
        url = BASE + "products/" + SURVEY + "/" + edi["station"] + "/station.json"
        raw = fetch(url, 256 * 1024)
        station = json.loads(raw)
        distribution, provenance = station["distribution"], station["provenance"]
        if (station["ausmt_id"] != row["station_id"] or
            distribution["license"] != "CC-BY-4.0" or not distribution["edi_available"] or
            distribution["edi_path"] != edi["url"] or provenance["input_sha256"] != edi["sha256"]):
            raise ValueError("station provenance mismatch: " + row["station_id"])
        records.append({"station_id": row["station_id"], "station_record_sha256": sha(raw),
                        "input_sha256": provenance["input_sha256"], "license": distribution["license"],
                        "input_file": provenance["input_file"]})
    return {"schema": "m06-field-station-provenance/1", "survey_id": SURVEY, "stations": records}


def numeric_sections(raw: bytes) -> tuple[dict, int]:
    """Permit untyped legacy measurement headers for numeric diagnostics only.

    Removing these headers from the numeric view never supplies channel types,
    orientations or identities. Full frame validation still uses original bytes.
    """
    lines = raw.splitlines(keepends=True)
    retained, untyped = [], 0
    for line in lines:
        stripped = line.strip()
        if re.match(rb">NONE(?:\s|$)", stripped):
            tokens = stripped.split()[1:]
            if (not tokens or b"CHTYPE=None" not in tokens or
                any(not re.fullmatch(rb"(?:ID|CHTYPE|X|Y|X2|Y2|AZM|ACQCHAN)=[^\s]+", t)
                    for t in tokens)):
                raise MTFieldQCError("Unrecognized untyped measurement header")
            untyped += 1
        else:
            retained.append(line)
    blocks, _ = _sections(b"".join(retained))
    return blocks, untyped


def compare_parser(path: Path, frequency: np.ndarray, tensor: np.ndarray, variance: np.ndarray) -> None:
    """Check original numeric values against the pinned community reader."""
    if importlib.metadata.version("mt-metadata") != "1.0.10":
        raise MTFieldQCError("Require mt-metadata 1.0.10")
    from mt_metadata.transfer_functions.io.edi import EDI

    parsed = EDI(fn=path)
    a, b = np.argsort(frequency), np.argsort(np.asarray(parsed.frequency))
    try:
        np.testing.assert_allclose(frequency[a], np.asarray(parsed.frequency)[b], rtol=1e-12, atol=0)
        np.testing.assert_allclose(tensor[a], np.asarray(parsed.z)[b], rtol=1e-12, atol=1e-15)
        np.testing.assert_allclose(variance[a], np.asarray(parsed.z_err)[b] ** 2, rtol=1e-12, atol=1e-25)
    except (AssertionError, IndexError) as error:
        raise MTFieldQCError("Community parser disagrees with original impedance blocks") from error


def screen(manifest: dict, directory: Path, download: bool = False) -> dict:
    validate_manifest(manifest)
    results = []
    for row in manifest["stations"]:
        edi = row["edi"]
        item = {"station_id": row["station_id"], "status": "unavailable", "inversion_performed": False}
        results.append(item)
        if edi is None:
            item["reason"] = "no_licensed_edi_in_index"
            continue
        item.update(source_sha256=edi["sha256"], source_bytes=edi["size"])
        path = directory / (edi["station"] + ".edi")
        try:
            if not path.exists() and download:
                data = fetch(BASE + edi["url"], edi["size"])
                verify_bytes(data, edi)
                directory.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as f:
                    f.write(data)
            with path.open("rb") as f:
                raw = f.read(edi["size"] + 1)
            verify_bytes(raw, edi)
            blocks, untyped = numeric_sections(raw)
            if _line_value(blocks["HEAD"], "DATAID") != edi["station"]:
                raise MTFieldQCError("EDI station identity differs from manifest")
            # Legacy TROT is named differently from the approved tipper dialect.
            # The necessary impedance null does not use tipper values.
            legacy_tipper = "TROT" in blocks
            if legacy_tipper:
                expected = {"TROT", "TXR.EXP", "TXI.EXP", "TXVAR.EXP",
                            "TYR.EXP", "TYI.EXP", "TYVAR.EXP"}
                actual = {k for k in blocks if k.startswith(("TX", "TY", "TROT"))}
                if actual != expected:
                    raise MTFieldQCError("Unrecognized legacy tipper layout")
            impedance_blocks = {k: v for k, v in blocks.items() if not
                                (legacy_tipper and k.startswith(("TX", "TY", "TROT")))}
            frequency, tensor, variance, _, _ = _raw_tensor(impedance_blocks)
            compare_parser(path, frequency, tensor, variance)
            with path.open("rb") as f:
                verify_bytes(f.read(edi["size"] + 1), edi)
            item["parser_agreement"] = "all_frequency_impedance_variance_mt_metadata_1.0.10"
            gate = tensor_gate(tensor, variance)
            item["tensor_wrms"] = gate["wrms"]
            item["tensor_pass"] = bool(gate["passes"])
            item["frequency_count"] = len(frequency)
            if legacy_tipper:
                item["tipper_status"] = "not_validated_legacy_layout"
            if untyped:
                item["untyped_measurement_headers"] = untyped
                item["frame_status"] = "rejected_untyped_measurement_headers"
                item["status"] = "tensor_ineligible" if not gate["passes"] else "frame_rejected"
                continue
            # Even failed tensor screens retain their scores. Full frame/parser checks
            # cannot convert a failed tensor into an eligible inverse.
            checked = inspect_edi(path)
            if checked["id"] != edi["station"] or checked["source_sha256"] != edi["sha256"]:
                raise MTFieldQCError("station identity mismatch")
            item["frequency_count"] = checked["frequency_count"]
            item["status"] = "tensor_ineligible" if not gate["passes"] else "requires_convention_review"
            item["unresolved_for_absolute_inverse"] = checked["unresolved_for_absolute_inverse"]
        except (OSError, ValueError, KeyError, OverflowError) as exc:
            item["status"] = "screen_rejected"
            item["reason"] = str(exc).replace(str(path), "<source>").replace(str(directory), "<data>").splitlines()[0][:300]
    return {"schema": "m06-field-candidate-screen/1", "survey_id": SURVEY,
            "manifest_sha256": sha(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()),
            "threshold_wrms": 3.0, "all_frequencies": True, "inversion_performed": False,
            "runtime_eligible": False, "results": results}


def write_new(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    discover_cmd = sub.add_parser("discover")
    discover_cmd.add_argument("--output", type=Path, required=True)
    provenance_cmd = sub.add_parser("provenance")
    provenance_cmd.add_argument("--manifest", type=Path, required=True)
    provenance_cmd.add_argument("--output", type=Path, required=True)
    run_cmd = sub.add_parser("screen")
    run_cmd.add_argument("--manifest", type=Path, required=True)
    run_cmd.add_argument("--data-dir", type=Path, required=True)
    run_cmd.add_argument("--report", type=Path, required=True)
    run_cmd.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    if args.action == "discover":
        write_new(args.output, discover())
    else:
        with args.manifest.open("rb") as f:
            raw_manifest = f.read(1024 * 1024 + 1)
        if len(raw_manifest) > 1024 * 1024:
            parser.error("manifest exceeds 1 MiB")
        manifest = json.loads(raw_manifest)
        if args.action == "provenance":
            write_new(args.output, station_provenance(manifest))
        else:
            write_new(args.report, screen(manifest, args.data_dir, args.fetch))


if __name__ == "__main__":
    main()
