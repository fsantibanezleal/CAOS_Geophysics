"""Predeclared, source-bound M06 screening of the complete NVP 2019 cohort.

Discovery reads catalogue metadata only. Planning reads frequency coordinates
only. Screening never fits a field inverse.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from urllib.request import urlopen

import numpy as np

import mt_field_qc as qc
from screen_mt_field_candidates import compare_parser

BASE = "https://ausmt.auscope.org.au/data/"
SURVEY = "newer-volcanic-province-2019"
MANIFEST = Path(__file__).with_name("m06_nvp_sources.json")
PLAN_PIN = Path(__file__).with_name("m06_nvp_plan_pin.json")
MAX_EDI = 1_000_000
COUNT = 49


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def fetch(relative, limit):
    with urlopen(BASE + relative, timeout=45) as response:
        url = urlsplit(response.geturl())
        if url.scheme != "https" or url.netloc != "ausmt.auscope.org.au":
            raise ValueError("Unexpected provider redirect")
        raw = response.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Provider response exceeds bound")
    return raw


def external(path, root):
    path = Path(path)
    if not path.is_absolute() or path.resolve().is_relative_to(qc.ROOT):
        raise ValueError("Use an absolute external path")
    if root and not path.resolve().is_relative_to(Path(root).resolve()):
        raise ValueError("Output must be under the data root")
    return path


def write_new(path, value):
    with path.open("xb") as stream:
        stream.write(canonical(value))


def validate(manifest):
    if (manifest.get("schema") != "m06-nvp-cohort/1" or manifest.get("survey") != SURVEY
            or manifest.get("license") != "CC-BY-4.0" or len(manifest["stations"]) != COUNT):
        raise ValueError("Unexpected cohort or rights")
    names = []
    for s in manifest["stations"]:
        name = s["station"]
        if (not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", name) or s["id"] != f"au.{SURVEY}.{name}"
                or s["edi_path"] != f"edi/{SURVEY}/{name}.edi" or s["license"] != "CC-BY-4.0"
                or type(s["bytes"]) is not int or not 0 < s["bytes"] <= MAX_EDI
                or not all(re.fullmatch(r"[0-9a-f]{64}", s[k]) for k in ("sha256", "record_sha256"))):
            raise ValueError("Invalid station contract")
        names.append(name)
    if names != sorted(set(names)):
        raise ValueError("Duplicate or unordered stations")


def discover():
    cat_raw = fetch("mtcat.json", 64 * 1024 * 1024)
    index_raw = fetch("manifest.json", 64 * 1024 * 1024)
    cat, index = json.loads(cat_raw), json.loads(index_raw)
    if cat["portal"]["schema"] != "mtcat" or cat["portal"]["version"] != "2.0":
        raise ValueError("Unexpected catalogue version")
    survey, = [s for s in cat["surveys"] if s["survey_id"] == SURVEY]
    if survey["license"] != "CC-BY-4.0" or survey["access"] != "open" or survey["n_stations"] != COUNT:
        raise ValueError("Survey rights or inventory changed")
    ids = sorted(s["station_id"] for s in cat["stations"] if s["survey_id"] == SURVEY)
    files = {}
    for f in index["files"]:
        if f.get("format") == "edi" and f.get("ausmt_id") in ids:
            if f["ausmt_id"] in files:
                raise ValueError("Duplicate EDI index entry")
            files[f["ausmt_id"]] = f
    if len(ids) != COUNT or set(ids) != set(files):
        raise ValueError("Incomplete licensed EDI inventory")

    def record(identifier):
        f = files[identifier]
        name = f["station"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", name):
            raise ValueError("Invalid station name")
        raw = fetch(f"products/{SURVEY}/{name}/station.json", 256 * 1024)
        item = json.loads(raw)
        distribution, provenance = item["distribution"], item["provenance"]
        if (item["ausmt_id"] != identifier or distribution["license"] != "CC-BY-4.0"
                or not distribution["edi_available"] or distribution["edi_path"] != f["url"]
                or provenance["input_sha256"] != f["sha256"]):
            raise ValueError("Station record differs from index")
        return dict(id=identifier, station=name, edi_path=f["url"], bytes=f["size"],
                    sha256=f["sha256"], license=f["license"], custodian=f["custodian"],
                    record_sha256=sha(raw))

    with ThreadPoolExecutor(max_workers=6) as pool:
        stations = sorted(pool.map(record, ids), key=lambda s: s["station"])
    manifest = dict(schema="m06-nvp-cohort/1", survey=SURVEY, license=survey["license"],
                    title=survey["title"], organisation=survey["organisation"],
                    contributors=survey.get("contributors", []),
                    related_identifiers=survey.get("related_identifiers", []),
                    catalogue_sha256=sha(cat_raw), index_sha256=sha(index_raw),
                    selection="All 49 catalogue stations with licensed EDI; no tensor scores used for selection",
                    stations=stations)
    validate(manifest)
    return manifest


def verify(raw, size, digest):
    if len(raw) != size or sha(raw) != digest:
        raise ValueError("Source byte identity mismatch")
    return raw


def acquire(manifest, root):
    validate(manifest)
    folder = external(root, None) / SURVEY
    folder.mkdir(parents=True, exist_ok=True)
    for s in manifest["stations"]:
        path = folder / (s["station"] + ".edi")
        if path.exists():
            verify(path.read_bytes(), s["bytes"], s["sha256"])
            continue
        raw = verify(fetch(s["edi_path"], s["bytes"]), s["bytes"], s["sha256"])
        with path.open("xb") as stream:
            stream.write(raw)


def load(manifest, root):
    validate(manifest)
    folder = external(root, None) / SURVEY
    entries = []
    for s in manifest["stations"]:
        path = folder / (s["station"] + ".edi")
        if path.is_symlink() or not path.is_file() or path.stat().st_size != s["bytes"]:
            raise ValueError(f"Invalid source file: {s['station']}")
        entries.append((s, path, verify(path.read_bytes(), s["bytes"], s["sha256"])))
    return entries


def frequency_plan(manifest, entries):
    """Freeze sorted frequency indices before any impedance scoring."""
    validate(manifest)
    if len(entries) != len(manifest["stations"]):
        raise ValueError("Incomplete source cohort")
    rows = []
    for expected, (s, _, raw) in zip(manifest["stations"], entries):
        if s != expected:
            raise ValueError("Source order differs from cohort")
        verify(raw, s["bytes"], s["sha256"])
        try:
            blocks, _ = qc._sections(raw)
            count = int(qc._line_value(blocks["MTSECT"], "NFREQ"))
            empty = float(qc._line_value(blocks["HEAD"], "EMPTY"))
            if not 4 <= count <= 512 or not np.isfinite(empty) or empty == 0:
                raise ValueError("Invalid frequency declaration")
            f, _ = qc._numeric(blocks["FREQ"], count, empty)
            if np.any(f <= 0) or len(np.unique(f)) != count:
                raise ValueError("Invalid frequency grid")
            order = np.argsort(f, kind="stable")
            heldout = sorted(int(i) for i in order[4::5])
            training = sorted(set(range(count)) - set(heldout))
            rows.append(dict(station=s["station"], sha256=s["sha256"], frequency_hz=f.tolist(),
                             training_indices=training, heldout_indices=heldout))
        except (ValueError, KeyError) as error:
            rows.append(dict(station=s["station"], sha256=s["sha256"], blocked=str(error)))
    plan = dict(schema="m06-nvp-frequency-plan/1", manifest_sha256=sha(canonical(manifest)),
                policy="Ascending frequency, every fifth withheld starting at index four",
                stations=rows)
    plan["plan_sha256"] = sha(canonical(plan))
    return plan


def screen(manifest, entries, plan):
    expected = frequency_plan(manifest, entries)
    if canonical(plan) != canonical(expected):
        raise ValueError("Frequency plan differs from source-bound replay")
    pin = json.loads(PLAN_PIN.read_bytes())
    if (pin["schema"] != "m06-nvp-frozen-plan/1" or pin["manifest_sha256"] != expected["manifest_sha256"]
            or pin["plan_sha256"] != expected["plan_sha256"]
            or pin["plan_file_sha256"] != sha(canonical(expected))):
        raise ValueError("Frequency plan differs from predeclared pin")
    if importlib.metadata.version("mt-metadata") != "1.0.10":
        raise ValueError("Require mt-metadata 1.0.10")
    results = []
    for (s, path, raw), partition in zip(entries, expected["stations"]):
        item = dict(station=s["station"], sha256=s["sha256"], status="blocked",
                    inversion_performed=False, predicted=None, heldout_metrics=None, truth=None)
        results.append(item)
        if "blocked" in partition:
            item["reason"] = partition["blocked"]
            continue
        try:
            blocks, measures = qc._sections(raw)
            if qc._line_value(blocks["HEAD"], "DATAID") != s["station"]:
                raise ValueError("Station identity differs from source")
            f, z, var, _, _ = qc._raw_tensor(blocks)
            if not np.array_equal(f, partition["frequency_hz"]):
                raise ValueError("Frequency grid differs from plan")
            compare_parser(path, f, z, var)
            verify(path.read_bytes(), s["bytes"], s["sha256"])
            gate = qc.tensor_gate(z, var)
            # The unchanged gate sees every original frequency. Do not expose
            # individual held-out departures in the screen receipt.
            train = partition["training_indices"]
            gate["per_period_normalized"] = {
                k: [values[i] for i in train] for k, values in gate["per_period_normalized"].items()}
            gate["relative_distance_to_1d"] = [gate["relative_distance_to_1d"][i] for i in train]
            gate["per_period_source_indices"] = train
            item.update(parser_agreement=True, tensor_1d=gate)
            try:
                item["frame"] = qc._layout(blocks, measures)
            except (ValueError, KeyError) as error:
                item["frame_blocker"] = str(error)
            item["status"] = ("tensor_ineligible" if not gate["passes"] else
                              "frame_blocked" if "frame_blocker" in item else "requires_inverse_review")
        except (ValueError, KeyError, OSError, OverflowError, AssertionError) as error:
            item["reason"] = str(error).replace(str(path), "<source>")[:300]
    return dict(schema="m06-nvp-screen/1", manifest_sha256=expected["manifest_sha256"],
                plan_sha256=expected["plan_sha256"], qc_sha256=sha(Path(qc.__file__).read_bytes()),
                threshold=qc.WRMS_LIMIT, all_original_frequencies=True, results=results,
                runtime_eligible=False, limitation="Necessary QC only; no independent geological truth or inverse admission.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("discover")
    for action in ("acquire", "plan", "screen"):
        p = sub.add_parser(action)
        p.add_argument("--data-root", type=Path, required=True)
        if action != "acquire":
            p.add_argument("--output", type=Path, required=True)
        if action == "screen":
            p.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.action == "discover":
            write_new(MANIFEST, discover())
            return 0
        manifest = json.loads(MANIFEST.read_bytes())
        root = external(args.data_root, None)
        if not root.resolve().is_relative_to(Path("E:/_Datos").resolve()):
            raise ValueError("Data root must be under E:/_Datos")
        if args.action == "acquire":
            acquire(manifest, root)
        else:
            entries = load(manifest, root)
            if args.action == "plan":
                result = frequency_plan(manifest, entries)
            else:
                plan_path = external(args.plan, None)
                if plan_path.stat().st_size > 2_000_000:
                    raise ValueError("Plan exceeds bound")
                result = screen(manifest, entries, json.loads(plan_path.read_bytes()))
            output = external(args.output, None)
            if not output.resolve().is_relative_to(Path("E:/_Temp").resolve()):
                raise ValueError("Plan and report outputs must be under E:/_Temp")
            write_new(output, result)
            print(result.get("plan_sha256"))
        return 0
    except (OSError, ValueError, KeyError) as error:
        print(f"M06 NVP rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
