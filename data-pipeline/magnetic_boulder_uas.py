"""Source-bound QC for the four USGS Boulder processed UAS flights.

Repeat differences are acquisition diagnostics. They do not estimate independent
measurement covariance or establish an induced susceptibility model.
"""
import argparse
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile
from urllib.request import urlopen
from urllib.parse import urlsplit

import numpy as np
from scipy.spatial import cKDTree

LEDGER = Path(__file__).resolve().parents[1] / "data/m04-boulder-uas-source.json"
FIELDS = ("Line", "utmx84", "utmy84", "Altitude", "CompassX", "CompassY", "CompassZ", "Diurnal", "Mag1Data", "TMI")
LINE = re.compile(r"[LT][0-9]+\Z", re.ASCII)


def pinned(path, pin):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != pin["bytes"]:
        raise ValueError("source size or file type differs from pin")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin["sha256"]:
        raise ValueError("source SHA-256 differs from pin")
    return raw


def acquire(destination, opener=urlopen):
    """Download only the two reviewed provider objects to external storage."""
    from sources import local_data_root
    target = Path(destination)
    root = local_data_root()
    if not target.is_absolute() or not target.resolve().is_relative_to(root):
        raise ValueError("destination must be under GEOPHYSICS_LOCAL_DATA_ROOT")
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    target.mkdir(parents=True, exist_ok=True)
    for pin in (ledger["archive"], ledger["metadata"]):
        url = pin["url"]
        if urlsplit(url).hostname != "www.sciencebase.gov" or Path(pin["name"]).name != pin["name"]:
            raise ValueError("unexpected provider or file name")
        path = target / pin["name"]
        if path.exists():
            pinned(path, pin)
            continue
        with opener(url, timeout=60) as response:
            raw = response.read(pin["bytes"] + 1)
        if len(raw) != pin["bytes"] or hashlib.sha256(raw).hexdigest() != pin["sha256"]:
            raise ValueError("download differs from reviewed source pin")
        with path.open("xb") as stream:
            stream.write(raw)


def parse_flight(raw):
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if tuple(reader.fieldnames or ()) != FIELDS:
        raise ValueError("unexpected Boulder CSV fields")
    lines = {}
    closure = []
    for index, row in enumerate(reader):
        if None in row or not LINE.fullmatch(row["Line"]):
            raise ValueError("invalid original line identity")
        values = np.array([float(row[key]) for key in FIELDS[1:]], dtype=np.float64)
        if not np.isfinite(values).all():
            raise ValueError("nonfinite Boulder sample")
        # Keep original row indices, ENU horizontal coordinates, MSL altitude,
        # and the published diurnally corrected TMI without changing values.
        lines.setdefault(row["Line"], []).append((index, *values[:3], values[-1]))
        closure.append(values[-1] - (values[-2] - values[-3]))
    return {key: np.asarray(value, dtype=np.float64) for key, value in lines.items()}, np.asarray(closure)


def repeat_pairs(left, right, horizontal_limit_m=1., vertical_limit_m=2.):
    """Mutual nearest horizontal matches within predeclared spatial tolerances."""
    if not len(left) or not len(right):
        return {"pairs": 0, "mean_difference_nT": None, "rms_difference_nT": None}
    distance, j = cKDTree(right[:, 1:3]).query(left[:, 1:3])
    _, back = cKDTree(left[:, 1:3]).query(right[:, 1:3])
    keep = ((back[j] == np.arange(len(left))) & (distance <= horizontal_limit_m)
            & (np.abs(left[:, 3] - right[j, 3]) <= vertical_limit_m))
    diff = left[keep, 4] - right[j[keep], 4]
    return {"pairs": len(diff), "mean_difference_nT": float(diff.mean()) if len(diff) else None,
            "rms_difference_nT": float(np.sqrt(np.mean(diff**2))) if len(diff) else None}


def audit(archive, metadata):
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    raw = pinned(Path(archive), ledger["archive"])
    pinned(Path(metadata), ledger["metadata"])
    flights, inventory = {}, {}
    with zipfile.ZipFile(io.BytesIO(raw)) as zipped:
        if sorted(zipped.namelist()) != sorted(ledger["members"]):
            raise ValueError("archive member inventory differs from pin")
        for name, pin in ledger["members"].items():
            info = zipped.getinfo(name)
            if info.file_size != pin["bytes"]:
                raise ValueError("archive member size differs from pin")
            content = zipped.read(name)
            if hashlib.sha256(content).hexdigest() != pin["sha256"]:
                raise ValueError("archive member SHA-256 differs from pin")
            lines, closure = parse_flight(content)
            if len(closure) != pin["rows"]:
                raise ValueError("archive member row count differs from pin")
            flights[name] = lines
            inventory[name] = {"rows": len(closure), "line_counts": {k: len(v) for k, v in sorted(lines.items())},
                "max_abs_tmi_closure_nT": float(np.max(np.abs(closure))),
                "rms_tmi_closure_nT": float(np.sqrt(np.mean(closure**2)))}
    repeats = {}
    for height in (25, 40):
        a, b = (f"BOUdata_processedF{height}{suffix}.csv" for suffix in ("a", "b"))
        repeats[str(height)] = {line: repeat_pairs(flights[a][line], flights[b][line])
            for line in sorted(set(flights[a]) & set(flights[b]))}
    return {"schema": "m04-boulder-uas-qc-1", "source": ledger, "inventory": inventory,
            "repeat_by_nominal_height_m": repeats, "matching": {"horizontal_limit_m": 1., "vertical_limit_m": 2.,
            "rule": "mutual nearest within identical line ID and nominal height; original TMI differences"},
            "field_inversion_eligible": False, "geology_truth_known": False,
            "limitations": ["No independent per-row noise covariance", "No inducing field or remanence characterization",
                            "Repeat differences include positioning and temporal effects", "No field inversion or held-out score"]}


def browser_projection(archive, metadata, audit_result, full_output=None):
    """Bounded display samples with original row identities; QC uses every row."""
    ledger = audit_result["source"]
    raw = pinned(Path(archive), ledger["archive"])
    pinned(Path(metadata), ledger["metadata"])
    flights = []
    with zipfile.ZipFile(io.BytesIO(raw)) as zipped:
        for name in ledger["members"]:
            lines, _ = parse_flight(zipped.read(name))
            profiles = []
            for line, samples in sorted(lines.items()):
                take = np.unique(np.linspace(0, len(samples)-1, min(100, len(samples)), dtype=int))
                profiles.append({"id": line, "count": len(samples),
                    "samples": [[int(r[0]), *r[1:].tolist()] for r in samples[take]]})
            flight = {"id": name.removeprefix("BOUdata_processed").removesuffix(".csv"),
                "source_member": name, "profiles": profiles, **audit_result["inventory"][name]}
            if full_output is not None:
                full = {"schema": "m04-boulder-uas-flight-1", "source_member": name,
                        "profiles": {key: [[int(r[0]), *r[1:].tolist()] for r in samples]
                                     for key, samples in sorted(lines.items())}}
                encoded = json.dumps(full, separators=(",", ":"), allow_nan=False).encode("utf-8")
                stream = io.BytesIO()
                with gzip.GzipFile(filename="", fileobj=stream, mode="wb", compresslevel=9, mtime=0) as compressed:
                    compressed.write(encoded)
                payload = stream.getvalue()
                filename = flight["id"] + ".json.gz"
                with (Path(full_output) / filename).open("xb") as out:
                    out.write(payload)
                flight["full"] = {"path": filename, "bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest(),
                                  "uncompressed_bytes": len(encoded)}
            flights.append(flight)
    return {"schema": "m04-boulder-uas-browser-1", "source": ledger, "flights": flights,
            "matching": audit_result["matching"], "repeat_by_nominal_height_m": audit_result["repeat_by_nominal_height_m"],
            "display_sampling": "At most 100 evenly spaced original rows per line, including endpoints",
            "field_inversion_eligible": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-to", type=Path, help="acquire pinned files under the external data root and exit")
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--browser-output", type=Path, help="write a bounded public display projection")
    parser.add_argument("--full-output-dir", type=Path, help="existing empty directory for full-resolution flight projections")
    args = parser.parse_args()
    if args.download_to:
        acquire(args.download_to)
        raise SystemExit(0)
    if not all((args.archive, args.metadata, args.output)):
        parser.error("--archive, --metadata and --output are required for QC")
    result = audit(args.archive, args.metadata)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
    if args.browser_output:
        with args.browser_output.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(browser_projection(args.archive, args.metadata, result, args.full_output_dir), stream, separators=(",", ":"), allow_nan=False)
            stream.write("\n")
