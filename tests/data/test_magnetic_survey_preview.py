import csv
import hashlib
import io
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
sys.path.insert(0, str(ROOT / "scripts"))
from export_m04_intake_example import example
from magnetic_survey_preview import preview


def table_edit(raw, edit):
    rows = list(csv.reader(io.StringIO(raw.decode())))
    edit(rows)
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue().encode()


def test_preview_binds_actual_inputs_and_preserves_claim_boundaries():
    metadata, table = example()
    result = preview(metadata, table)
    assert result["inputs"] == dict(metadata_sha256=hashlib.sha256(metadata).hexdigest(),
                                    table_sha256=hashlib.sha256(table).hexdigest())
    assert result["rows"] == result["usable_rows"] + result["excluded_rows"] == 288
    assert result["group_block_units"] >= 12
    assert result["preliminary_blockers"] == []
    assert not any(result[k] for k in ("partition_validated", "inversion_run", "field_source_verified",
                                       "online_admitted", "method_accepted"))


def test_preview_reports_rights_and_indivisible_groups():
    metadata, table = example()
    doc = json.loads(metadata)
    doc["source"]["rights"] = "unresolved"
    def one_group(rows):
        for row in rows[1:]:
            row[1] = "one_group"
    result = preview(json.dumps(doc).encode(), table_edit(table, one_group))
    assert result["group_block_units"] == 1
    assert set(result["preliminary_blockers"]) == {"local_rights_unresolved", "fewer_than_12_group_block_units"}


def test_preview_rejects_invalid_sd_duplicate_ids_and_receivers_inside_mesh():
    metadata, table = example()
    for edit in (lambda rows: rows[1].__setitem__(-1, "0"),
                 lambda rows: rows[2].__setitem__(0, rows[1][0])):
        with pytest.raises(ValueError):
            preview(metadata, table_edit(table, edit))
    doc = json.loads(metadata)
    def inside(rows):
        row = next(row for row in rows[1:] if row[5] == "accepted")
        row[2:5] = map(str, doc["mesh"]["origin_m"])
    with pytest.raises(ValueError, match="inside closed full source box"):
        preview(metadata, table_edit(table, inside))
