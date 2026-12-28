"""Compare browser and native CLI MSW outputs for one identical input."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np


FIELDS = ("distance_m", "depth_positive_down_m", "residue_real", "residue_imag")
SHARED_SETTINGS = (
    "source_sha256",
    "source_profile_gzip_sha256",
    "source_profile_decoded_sha256",
    "continuation_height_m",
    "source_count_per_window",
    "sample_count_per_window",
    "sample_stride_and_window_advance",
)
ABSOLUTE_TOLERANCES = np.asarray((1e-5, 1e-5, 1e-6, 1e-6), dtype=np.float64)


def read_candidates(path: Path) -> tuple[dict[str, str], np.ndarray]:
    metadata: dict[str, str] = {}
    rows: list[list[float]] = []
    header: list[str] | None = None
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        for line in stream:
            if line.startswith("# "):
                key, separator, value = line[2:].partition(":")
                if not separator or not key or key in metadata:
                    raise ValueError(f"{path}: malformed or duplicate metadata")
                metadata[key.strip()] = value.strip()
                continue
            if not line.strip():
                continue
            cells = next(csv.reader([line], strict=True))
            if header is None:
                header = cells
                if tuple(header) != FIELDS:
                    raise ValueError(f"{path}: candidate columns differ from {FIELDS}")
            else:
                if len(cells) != len(FIELDS):
                    raise ValueError(f"{path}: malformed candidate row {len(rows) + 2}")
                values = [float(value) for value in cells]
                if not np.all(np.isfinite(values)):
                    raise ValueError(f"{path}: nonfinite candidate row")
                rows.append(values)
    if header is None:
        raise ValueError(f"{path}: candidate table is empty")
    return metadata, np.asarray(sorted(rows, key=lambda row: (row[0], row[1], row[2], row[3])), dtype=np.float64)


def _setting(metadata: dict[str, str], key: str) -> str:
    if key not in metadata:
        raise ValueError(f"missing shared setting {key}")
    value = metadata[key]
    try:
        decoded = json.loads(value)
    except json.JSONDecodeError:
        return value
    return str(decoded)


def compare(browser_path: Path, local_path: Path) -> dict:
    browser_metadata, browser = read_candidates(browser_path)
    local_metadata, local = read_candidates(local_path)
    for key in SHARED_SETTINGS:
        if _setting(browser_metadata, key) != _setting(local_metadata, key):
            raise ValueError(f"browser/local run setting differs: {key}")
    if browser.shape != local.shape:
        raise ValueError(f"candidate row counts differ: browser={len(browser)}, local={len(local)}")
    error = np.abs(browser - local)
    relative = error / np.maximum(np.abs(local), 1e-30)
    maximum_error = error.max(axis=0) if len(error) else np.zeros(len(FIELDS))
    return {
        "schema": "caos-geophysics.msw-cross-runtime-parity/v1",
        "browser_rows": int(len(browser)),
        "local_rows": int(len(local)),
        "shared_settings": {key: _setting(browser_metadata, key) for key in SHARED_SETTINGS},
        "absolute_tolerance_by_field": dict(zip(FIELDS, ABSOLUTE_TOLERANCES.tolist(), strict=True)),
        "maximum_absolute_error_by_field": dict(zip(FIELDS, maximum_error.tolist(), strict=True)),
        "maximum_relative_error_by_field": dict(zip(FIELDS, (relative.max(axis=0) if len(error) else np.zeros(len(FIELDS))).tolist(), strict=True)),
        "parity_passed": bool(np.all(maximum_error <= ABSOLUTE_TOLERANCES)),
        "interpretation": "Cross-runtime agreement for the same source and formulation; not an independent algorithm or geological validation.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("browser_csv", type=Path)
    parser.add_argument("local_csv", type=Path)
    arguments = parser.parse_args()
    try:
        result = compare(arguments.browser_csv, arguments.local_csv)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0 if result["parity_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
