"""Verify the Poncha Springs original line archive and inventory its geometry.

This establishes byte custody and line membership only. It cannot qualify
measurement uncertainty, correction independence or induced magnetization.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import zipfile

ARCHIVE_SHA256 = "1a1733325160f30c4b8fb74c6bae0f949f104f08849d0f4ad5e97932105df681"
ARCHIVE_BYTES = 31422374
MEMBER = "linedata_poncha_springs.XYZ"
MEMBER_BYTES = 126427693
MEMBER_CRC32 = 1328217629
SOURCE_URL = "https://pubs.usgs.gov/of/2009/1089/downloads/linedata/ps_linedata.zip"
FORMAT_URL = "https://pubs.usgs.gov/of/2009/1089/downloads/linedata/ps_linedatainfo.TXT"


def file_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024*1024), b""):
            digest.update(block)
    return digest.hexdigest()


def reserved_lines(line_ids):
    if len(line_ids) < 12 or len(set(line_ids)) != len(line_ids):
        raise ValueError("at least twelve unique line IDs required")
    ordered = sorted(line_ids, key=lambda line: (hashlib.sha256(
        ("poncha-custody-lines-1|104729|" + line).encode("ascii")).hexdigest(), line))
    return ordered[:math.ceil(len(ordered)/5)]


def scan_lines(stream, expected_bytes):
    """Stream original fixed-width records without decoding magnetic channels."""
    digest = hashlib.sha256()
    groups = {}
    size = rows = invalid_geometry = unassigned = 0
    while True:
        raw = stream.readline(351)
        if not raw:
            break
        size += len(raw)
        if size > expected_bytes or not raw.endswith(b"\n"):
            raise ValueError("member exceeds size or fixed-width record is unterminated")
        record = raw[:-2] if raw.endswith(b"\r\n") else raw[:-1]
        if len(record) != 347:
            raise ValueError(f"unexpected record width at row {rows}")
        digest.update(raw)
        rows += 1
        try:
            line = str(int(record[5:13]))
        except ValueError:
            unassigned += 1
            continue
        group = groups.setdefault(line, {"rows": 0, "hash": hashlib.sha256(), "invalid_geometry": 0,
                                          "latitude": [], "longitude": [], "gps_height": []})
        group["rows"] += 1
        group["hash"].update(raw)
        try:
            lat = float(record[54:67])
            lon = float(record[67:80])
            height = float(record[164:172])
            if not all(math.isfinite(x) for x in (lat, lon, height)) or not (-90 <= lat <= 90 and -180 <= lon <= 180) or height <= -1000:
                raise ValueError("invalid geographic geometry")
        except ValueError:
            group["invalid_geometry"] += 1
            invalid_geometry += 1
            continue
        for name, value in (("latitude", lat), ("longitude", lon), ("gps_height", height)):
            limits = group[name]
            group[name] = [min(limits[0], value), max(limits[1], value)] if limits else [value, value]
    if size != expected_bytes:
        raise ValueError("member byte count differs from expected size")
    inventory = [{"line_id": line, "rows": group["rows"], "sha256": group["hash"].hexdigest(),
                  "invalid_geometry_rows": group["invalid_geometry"], "latitude_deg": group["latitude"],
                  "longitude_deg": group["longitude"], "gps_height_m": group["gps_height"]}
                 for line, group in sorted(groups.items(), key=lambda item: int(item[0]))]
    return {"bytes": size, "rows": rows, "sha256": digest.hexdigest(), "lines": inventory,
            "invalid_geometry_rows": invalid_geometry, "unassigned_rows": unassigned}


def audit_archive(archive):
    archive = Path(archive)
    if archive.is_symlink() or archive.stat().st_size != ARCHIVE_BYTES or file_sha(archive) != ARCHIVE_SHA256:
        raise ValueError("archive differs from pinned USGS source")
    with zipfile.ZipFile(archive) as source:
        members = source.infolist()
        if (len(members) != 1 or members[0].filename != MEMBER or members[0].file_size != MEMBER_BYTES
                or members[0].CRC != MEMBER_CRC32 or members[0].flag_bits & 1):
            raise ValueError("archive member identity differs from pinned source")
        with source.open(members[0]) as stream:
            inventory = scan_lines(stream, MEMBER_BYTES)
    ids = [line["line_id"] for line in inventory["lines"]]
    reserved = reserved_lines(ids)
    for line in inventory["lines"]:
        line["role"] = "reserved_not_scored" if line["line_id"] in reserved else "development"
    return {"schema": "m04-poncha-custody-1", "source_url": SOURCE_URL, "format_url": FORMAT_URL,
            "archive_sha256": ARCHIVE_SHA256, "archive_bytes": ARCHIVE_BYTES, "member": MEMBER,
            "member_crc32": MEMBER_CRC32, "inventory": inventory, "reserved_line_ids": reserved,
            "partition_policy": "whole line ID hash, seed 104729, no magnetic values",
            "field_inversion_eligible": False, "field_accepted": False, "predictive_score": None,
            "reasons": ["Contractor redistribution rights require adjudication",
                        "Inducing field vector and epoch not established",
                        "Per-observation uncertainty and correction dependence not established",
                        "Provider levelling may couple reserved and development lines",
                        "Vertical datum and sensor location require independent qualification"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(Path("E:/_Temp").resolve()) or output.exists():
        parser.error("output must be a new file under E:/_Temp")
    result = audit_archive(args.archive)
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")
    print(json.dumps({"rows": result["inventory"]["rows"], "lines": len(result["inventory"]["lines"]),
                      "member_sha256": result["inventory"]["sha256"], "field_accepted": False}))


if __name__ == "__main__":
    main()
