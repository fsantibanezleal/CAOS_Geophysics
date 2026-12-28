"""Compare real authenticated and local gravity CSV parsing on identical bytes."""
import hashlib
from pathlib import Path

import pytest

from ingest_gravity_csv import ingest
from app.processing_contract import GravityCsvError, read_gravity_csv
from tests.api.conftest import PROCESSED_GRAVITY_CSV, processed_gravity_metadata


@pytest.mark.parametrize("grouped", [False, True])
def test_local_and_owned_gravity_csv_share_values_and_row_order(harness, tmp_path: Path, grouped):
    body = PROCESSED_GRAVITY_CSV
    if grouped:
        lines = body.decode().splitlines()
        body = (lines[0] + ",line\n" + "\n".join(f"{line},L{i % 2}" for i, line in enumerate(lines[1:])) + "\n").encode()
    source = tmp_path / "stations.csv"
    source.write_bytes(body)
    local = ingest(source, ["station", "x", "y", "z", "g", "sigma"], "line" if grouped else None)
    harness.account()
    project = harness.project()
    metadata = processed_gravity_metadata(body)
    if grouped:
        metadata["physical"]["geometry"]["ordinary_l2"] = {"partition_group_column": "line"}
    asset = harness.upload(project["id"], body, metadata)
    assert asset.status_code == 201, asset.text
    result = harness.request("POST", f"/api/projects/{project['id']}/datasets", json={"asset_id": asset.json()["asset_id"]})
    assert result.status_code == 201, result.text
    dataset = harness.client.get(f"/api/projects/{project['id']}/datasets/{result.json()['dataset_id']}").json()
    assert dataset["parent_raw_sha256"] == local["source_sha256"] == hashlib.sha256(body).hexdigest()
    for key, value in local["table"].items():
        assert dataset[key] == value


def test_gravity_csv_preserves_declared_mapping_with_reordered_header():
    body = b"sigma,g,z,y,x,station\n0.2,4,10,2,1,A\n0.3,5,11,3,2,B\n0.4,6,12,4,3,C\n0.5,7,13,5,4,D\n"
    table = read_gravity_csv(body, ["station", "x", "y", "z", "g", "sigma"], None, 4)
    assert table["station_ids"] == ["A", "B", "C", "D"]
    assert table["xyz_m"] == [[1, 2, 10], [2, 3, 11], [3, 4, 12], [4, 5, 13]]
    assert table["observed_mgal"] == [4, 5, 6, 7]
    assert table["sigma_mgal"] == [.2, .3, .4, .5]


@pytest.mark.parametrize("damage,code", [
    (lambda b: b.replace(b"S5,40,0,100,100,0.1", b"S1,40,0,100,100,0.1"), "dataset_station_invalid"),
    (lambda b: b.replace(b"S5,40,0,100,100,0.1", b"S5,30,0,100,100,0.1"), "dataset_geometry_invalid"),
    (lambda b: b.replace(b"S5,40,0,100,100,0.1", b"S5,40,0,100,NaN,0.1"), "dataset_value_invalid"),
    (lambda b: b.replace(b"S5,40,0,100,100,0.1", b"S5,40,0,100,100,0"), "dataset_uncertainty_invalid"),
])
def test_gravity_csv_rejects_invalid_measurements(damage, code):
    with pytest.raises(GravityCsvError) as error:
        read_gravity_csv(damage(PROCESSED_GRAVITY_CSV), ["station", "x", "y", "z", "g", "sigma"], None, 4096)
    assert error.value.code == code
