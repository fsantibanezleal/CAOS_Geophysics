"""Reproduce bounded M06 intake; never fit or admit a field inverse.

Raw EDI and receipts live outside the checkout. The frozen QC implementation
owns all scientific gates. A failed prerequisite is not a dimensionality score.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

import mt_field_qc as qc

MANIFEST = Path(__file__).with_name("mt_field_intake_sources.json")


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def verify(raw: bytes, size: int | None, digest: str) -> bytes:
    if (size is not None and len(raw) != size) or sha(raw) != digest:
        raise ValueError("Pinned source size or SHA-256 differs")
    return raw


def fetch(url: str, limit: int) -> bytes:
    import requests

    with requests.get(url, timeout=45, stream=True) as response:
        response.raise_for_status()
        chunks, size = [], 0
        for chunk in response.iter_content(65536):
            size += len(chunk)
            if size > limit:
                raise ValueError("Source exceeds intake byte limit")
            chunks.append(chunk)
        return b"".join(chunks)


def save_pinned(path: Path, raw: bytes, size: int | None, digest: str) -> None:
    verify(raw, size, digest)
    if path.exists():
        verify(path.read_bytes(), size, digest)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def acquire(manifest: dict, root: Path) -> None:
    a = manifest["paralana"]
    for s in a["stations"]:
        base = "https://ausmt.auscope.org.au/data"
        record = verify(fetch(f"{base}/products/paralana-2012/{s['id']}/station.json", 1_000_000),
                        None, s["station_sha256"])
        metadata = json.loads(record)
        if (metadata["distribution"]["license"] != a["license"]
                or metadata["distribution"]["edi_path"] != "edi/paralana-2012/" + s["file"]
                or metadata["provenance"]["input_sha256"] != s["sha256"]):
            raise ValueError("Provider metadata differs from pinned source")
        folder = root / "m06-paralana-2012"
        save_pinned(folder / (s["id"] + "-station.json"), record, None, s["station_sha256"])
        save_pinned(folder / (s["id"] + ".edi"), fetch(f"{base}/edi/paralana-2012/{s['file']}", 10_000_000),
                    s["bytes"], s["sha256"])
    a = manifest["mountain_pass"]
    folder = root / "m06-mountain-pass"
    raw = verify(fetch(a["archive_url"], a["archive_bytes"]), a["archive_bytes"], a["archive_sha256"])
    save_pinned(folder / a["archive_file"], raw, a["archive_bytes"], a["archive_sha256"])
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for s in a["stations"]:
            save_pinned(folder / s["file"], archive.read(s["file"]), s["bytes"], s["sha256"])


def screen(path: Path, station: dict) -> dict:
    raw = verify(path.read_bytes(), station["bytes"], station["sha256"])
    result = {"station": station["id"], "sha256": sha(raw), "bytes": len(raw),
              "inversion_performed": False, "one_d_inversion_eligible": False,
              "methods": {}, "predicted": None, "heldout_metrics": None, "truth": None}
    try:
        blocks, measures = qc._sections(raw)
        result["edi_id"] = qc._line_value(blocks["HEAD"], "DATAID")
        result["frequency_count"] = int(qc._line_value(blocks["MTSECT"], "NFREQ"))
        for name, check in (("frame", lambda: qc._layout(blocks, measures)),
                            ("tensor_blocks", lambda: qc._raw_tensor(blocks))):
            try:
                check()
                result[name] = {"status": "pass"}
            except (ValueError, KeyError) as error:
                result[name] = {"status": "blocked", "reason": str(error)}
        try:
            rotation = blocks["ZROT"]
            count = result["frequency_count"]
            values, _ = qc._numeric(rotation, count, float(qc._line_value(blocks["HEAD"], "EMPTY")))
            result["observed_zrot_degrees"] = sorted(set(values.tolist()))
        except (ValueError, KeyError) as error:
            result["rotation_diagnostic_error"] = str(error)
        try:
            full = qc.inspect_edi(path)
            result["tensor_1d"] = full["tensor_1d"]
            result["phase_tensor"] = full["phase_tensor"]
            result["unresolved_for_absolute_inverse"] = full["unresolved_for_absolute_inverse"]
            result["status"] = "unresolved" if full["tensor_1d"]["passes"] else "ineligible"
        except (ValueError, KeyError) as error:
            result["status"] = "ineligible"
            result["screen_blocker"] = str(error)
    except (ValueError, KeyError) as error:
        result["status"] = "ineligible"
        result["screen_blocker"] = str(error)
    return result


def run(manifest: dict, root: Path) -> dict:
    rows = []
    for s in manifest["paralana"]["stations"]:
        folder = root / "m06-paralana-2012"
        metadata = json.loads(verify((folder / (s["id"] + "-station.json")).read_bytes(),
                                     None, s["station_sha256"]))
        if (metadata["ausmt_id"] != "au.paralana-2012." + s["id"]
                or metadata["distribution"]["license"] != "CC-BY-4.0"
                or metadata["provenance"]["input_sha256"] != s["sha256"]
                or metadata["distribution"]["edi_path"] != "edi/paralana-2012/" + s["file"]):
            raise ValueError("Provider metadata identity mismatch")
        rows.append({"source": "paralana", **screen(folder / (s["id"] + ".edi"), s)})
    a = manifest["mountain_pass"]
    folder = root / "m06-mountain-pass"
    raw = verify((folder / a["archive_file"]).read_bytes(), a["archive_bytes"], a["archive_sha256"])
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for s in a["stations"]:
            verify(archive.read(s["file"]), s["bytes"], s["sha256"])
            rows.append({"source": "mountain_pass", **screen(folder / s["file"], s)})
    return {"schema": "inverse-earth/m06-intake-receipt/v1", "manifest_sha256": sha(MANIFEST.read_bytes()),
            "qc_source_sha256": sha(Path(qc.__file__).read_bytes()), "stations": rows,
            "limitation": "Bounded intake; no inverse admission or geological truth. Frozen frame failures precede WRMS."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True, help="External E:/_Datos/CAOS_Geophysics directory")
    parser.add_argument("--fetch", action="store_true", help="Acquire only the pinned provider objects")
    parser.add_argument("--receipt", type=Path, help="Write receipt under the data root; otherwise print to stdout")
    args = parser.parse_args()
    root = args.data_root.resolve()
    if not root.is_relative_to(Path("E:/_Datos").resolve()) or root.is_relative_to(qc.ROOT):
        parser.error("data root must be outside the checkout under E:/_Datos")
    if args.receipt and not args.receipt.resolve().is_relative_to(root):
        parser.error("receipt must be under the data root")
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if args.fetch:
        acquire(manifest, root)
    payload = json.dumps(run(manifest, root), indent=2, allow_nan=False) + "\n"
    if args.receipt:
        args.receipt.parent.mkdir(parents=True, exist_ok=True)
        args.receipt.write_text(payload, encoding="utf-8", newline="\n")
    else:
        print(payload, end="")


if __name__ == "__main__":
    main()
