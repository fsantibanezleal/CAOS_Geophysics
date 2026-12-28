"""Audit the CC BY 4.0 Madoi anomaly grid and independent rock observations."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

PINS = {
    "UAV aeromagnetic anomaly.xlsx": (364268, "ec3a731e73b72686161125002f1886c565ba3a8560fc28e89b6a917f523d6369"),
    "Field rock susceptibility.xlsx": (21208, "e17d5b4b277762ceb769068b9cffe0230efe28129b7186df270c034526c1cf37"),
}
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def sheet_rows(path):
    """Read only stored cell values, preserving sheet and cell coordinates."""
    path = Path(path)
    size, sha = PINS[path.name]
    if path.stat().st_size != size or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError("Madoi source differs from pinned Zenodo file")
    with zipfile.ZipFile(path) as archive:
        if sum(item.file_size for item in archive.infolist()) > 32_000_000:
            raise ValueError("workbook expansion exceeds bound")
        strings = ["".join(t.text or "" for t in si.iter(NS+"t"))
                   for si in ET.fromstring(archive.read("xl/sharedStrings.xml"))]
        sheets = sorted(name for name in archive.namelist() if re.fullmatch(r"xl/worksheets/sheet[0-9]+\.xml", name))
        result = []
        for name in sheets:
            tree = ET.fromstring(archive.read(name))
            rows, values = [], {}
            for row in tree.find(NS+"sheetData"):
                cells = {}
                for cell in row:
                    value = cell.findtext(NS+"v")
                    if value is not None:
                        cells[cell.attrib["r"]] = strings[int(value)] if cell.get("t") == "s" else value
                if cells:
                    rows.append(cells)
                    values.update(cells)
            # Coordinates shared by several rock samples are Excel merged cells.
            # Expand only explicitly declared vertical merges, never forward-fill.
            merges = tree.find(NS+"mergeCells")
            for merge in (() if merges is None else merges):
                match = re.fullmatch(r"([A-Z]+)(\d+):\1(\d+)", merge.get("ref", ""))
                if not match:
                    continue
                col, start, end = match.groups()
                source = col + start
                if source not in values or int(end)-int(start) > 2048:
                    continue
                for row in rows:
                    index = re.search(r"\d+", next(iter(row))).group()
                    if int(start) <= int(index) <= int(end):
                        row.setdefault(col+index, values[source])
            result.append(rows)
        return result


def audit(directory):
    root = Path(directory)
    grid_rows = sheet_rows(root / "UAV aeromagnetic anomaly.xlsx")[0]
    grid = []
    masked = 0
    for row in grid_rows[1:]:
        index = re.search(r"\d+", next(iter(row))).group()
        lon, lat, anomaly = (float(row[col+index]) for col in "ABC")
        if not all(map(math.isfinite, (lon, lat, anomaly))) or not -180 <= lon <= 180 or not -90 <= lat <= 90:
            raise ValueError("invalid geographic grid cell")
        if anomaly == -1e32:
            masked += 1
        else:
            grid.append([int(index), lon, lat, anomaly])
    rocks = []
    for sheet in sheet_rows(root / "Field rock susceptibility.xlsx"):
        for row in sheet:
            index = re.search(r"\d+", next(iter(row))).group()
            if int(index) <= 3 or "I"+index not in row or "K"+index not in row:
                continue
            location = [float(row[col+index]) if col+index in row else None for col in "DEF"]
            if any(v is None for v in location) and not all(v is None for v in location):
                raise ValueError("partially specified rock location")
            lon, lat, elevation = location
            mean, count = (float(row[col+index]) for col in "IK")
            rocks.append(dict(sheet_row=int(index), id=row.get("H"+index), site=row.get("C"+index),
                              longitude=lon, latitude=lat, elevation_m=elevation,
                              susceptibility_si=mean*1e-3, range_reported_1e_3_si=row.get("J"+index),
                              measurements=int(count), lithology=row.get("G"+index)))
    if not grid or not rocks or len({(r[1], r[2]) for r in grid}) != len(grid):
        raise ValueError("missing or duplicate grid coordinates")
    return dict(schema="m04-madoi-field-audit-1", doi="10.5281/zenodo.14942171",
                license="CC BY 4.0", attribution="Jiao, Liguo, UAV aeromagnetic anomaly and rock susceptibility of Madoi, China",
                source_sha256={name: pin[1] for name, pin in PINS.items()}, grid=grid, masked_cells=masked,
                rocks=rocks, anomaly_unit="not_declared_in_workbook",
                field_inversion_eligible=False, reasons=["gridded_downward_continued_observations",
                "no_receiver_altitude_or_inducing_field", "no_independent_noise_covariance",
                "rock_samples_are_not_a_3d_susceptibility_model"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--browser-output", type=Path)
    args = parser.parse_args()
    result = audit(args.source_dir)
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(result, out, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        out.write("\n")
    if args.browser_output:
        # Public CC BY projection, with original worksheet row IDs and mask count.
        with args.browser_output.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(result, out, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            out.write("\n")
