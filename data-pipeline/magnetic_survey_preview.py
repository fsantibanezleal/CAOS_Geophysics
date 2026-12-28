"""Bounded M04 intake and preliminary geometry preview. No solver or partition seal."""
import csv
import io

from magnetic_survey import _eligibility, _extent, _units
from magnetic_survey_intake import _number, assemble
from magnetic_survey_json import parse_request


def preview(metadata_raw: bytes, table_raw: bytes) -> dict:
    """Validate the same intake bytes as the CLI and inspect geometry only."""
    request, _, receipt = assemble(metadata_raw, table_raw)
    handle = parse_request(request)
    meta = handle.metadata()
    # The closed parser defers noise values. Check the CSV's declared SDs here
    # so a preview cannot hide a nonpositive uncertainty behind a valid shape.
    reader = csv.DictReader(io.StringIO(table_raw.decode("utf-8"), newline=""), strict=True)
    sd_keys = [key for key in reader.fieldnames if key.startswith("sd_")]
    for row in reader:
        if any(_number(row[key]) <= 0 for key in sd_keys):
            raise ValueError("All declared standard deviations must be positive")
    xyz = _extent(meta)
    units, _, _ = _units(meta, xyz)
    flags = meta["geometry"]["usable"]["data"]
    usable = [point for point, flag in zip(xyz, flags, strict=True) if flag]
    extent = [[min(p[i] for p in usable), max(p[i] for p in usable)] for i in range(3)] if usable else None
    eligibility = _eligibility(meta)
    blockers = []
    if not eligibility["local_processing"]:
        blockers.append("local_rights_unresolved")
    if len(usable) < 50:
        blockers.append("fewer_than_50_usable_rows")
    if len(units) < 12:
        blockers.append("fewer_than_12_group_block_units")
    import json
    return dict(schema="magnetic-survey-preview-1", inputs=json.loads(receipt)["inputs"],
                source_id=meta["source"]["id"], source_kind=meta["source"]["kind"],
                rights=meta["source"]["rights"], scope=meta["source"]["scope"],
                quantity=meta["processing"]["quantity"], crs=meta["frame"]["crs"],
                vertical_datum=meta["frame"]["vertical_datum"], rows=len(xyz), usable_rows=len(usable),
                excluded_rows=len(xyz)-len(usable), group_count=len(set(meta["acquisition"]["group_ids"])),
                group_block_units=len(units), usable_extent_enu_m=extent,
                preliminary_blockers=blockers, local_processing_declared=eligibility["local_processing"],
                partition_validated=False, inversion_run=False, field_source_verified=False,
                online_admitted=False, method_accepted=False)
