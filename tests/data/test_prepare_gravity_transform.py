"""Station-keyed transform preparation preserves native correction lineage."""
from copy import deepcopy
import csv
import io
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-pipeline"))
from gravity_transform_controls import control_request
from prepare_gravity_transform import prepare


def test_prepare_station_keyed_geometry():
    request, _ = control_request(0)
    g = request["geometry"]
    declarations = {key: g[key] for key in ("metric_crs", "mapping_citation", "source_free_citation", "geometry_error_citation")}
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["station_id", "easting_m", "northing_m", "mask", "mask_reason"])
    for i in reversed(range(len(g["station_ids"]))):
        writer.writerow([g["station_ids"][i], g["easting_m"][i], g["northing_m"][i],
                         str(g["mask"][i]).lower(), g["mask_reasons"][i] or ""])
    source = stream.getvalue()
    before = deepcopy(request["correction_result"])
    prepared = prepare(before, source, declarations, request["config"])
    assert prepared == request
    assert before == request["correction_result"]
    with pytest.raises(ValueError, match="exactly"):
        prepare(before, source.replace(g["station_ids"][0], "unknown"), declarations, request["config"])
    with pytest.raises(ValueError, match="masked"):
        prepare(before, source.replace("true,", "false,", 1), declarations, request["config"])
