"""Normalize a declared gravity CSV using the same parser as the project API."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.processing_contract import GravityCsvError, read_gravity_csv  # noqa: E402

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 4096


def ingest(path: Path, columns: list[str], group_column: str | None = None) -> dict:
    if len(columns) != 6 or len(set(columns)) != 6 or any(not x.strip() for x in columns):
        raise ValueError("Declare six distinct nonblank column names")
    if group_column is not None and (not group_column.strip() or group_column in columns):
        raise ValueError("Group column must be distinct and nonblank")
    if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("Input must be a regular file within the 2 MiB limit")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Input exceeds the 2 MiB limit")
    table = read_gravity_csv(raw, columns, group_column, MAX_ROWS)
    return {"schema": "geophysics.gravity-csv-normalized/v1", "source_sha256": hashlib.sha256(raw).hexdigest(),
            "source_bytes": len(raw), "columns": columns, "group_column": group_column, "table": table}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--columns", nargs=6, required=True, metavar=("ID", "X", "Y", "Z", "MGAL", "SIGMA"))
    parser.add_argument("--group-column")
    args = parser.parse_args()
    try:
        result = ingest(args.input, args.columns, args.group_column)
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(result, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            stream.write("\n")
    except (OSError, ValueError, GravityCsvError) as error:
        print(str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
