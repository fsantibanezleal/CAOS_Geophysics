"""Compare real authenticated and local gravity CSV parsing on identical bytes."""
import hashlib
from pathlib import Path

import pytest

from ingest_gravity_csv import ingest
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
