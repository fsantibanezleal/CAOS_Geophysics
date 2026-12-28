"""Exercise immutable source ownership through the real authenticated API."""

import hashlib

from tests.api.conftest import GRAVITY_CSV, harness, make_harness  # noqa: F401


def test_raw_immutable_and_owner_scoped(harness):
    harness.account("source-owner@example.org")
    project = harness.project()
    first = harness.upload(project["id"])
    second = harness.upload(project["id"])
    assert first.status_code == second.status_code == 201
    a, b = first.json(), second.json()
    assert a["asset_id"] != b["asset_id"]
    assert a["source"]["source_id"] != b["source"]["source_id"]
    assert (a["source"]["version"], b["source"]["version"]) == (1, 2)
    assert a["sha256"] == b["sha256"] == hashlib.sha256(GRAVITY_CSV).hexdigest()
    for asset in (a, b):
        download = harness.client.get(asset["download_url"])
        assert download.content == GRAVITY_CSV
        assert download.headers["X-Content-SHA256"] == asset["sha256"]
    assert harness.request("POST", "/api/auth/cookie/logout").status_code == 204
    harness.account("other-owner@example.org")
    for asset in (a, b):
        assert harness.client.get(asset["download_url"]).status_code == 404
        assert harness.client.get(f"/api/projects/{project['id']}/assets/{asset['asset_id']}").status_code == 404


def test_transform_dag_roundtrip(tmp_path):
    import json
    from copy import deepcopy
    import numpy as np
    from gravity_processing import digest
    from gravity_transform_controls import control_request
    from gravity_transforms import export_bundle, replay_grid, transform_survey

    request, _ = control_request(0)
    original = deepcopy(request)
    result = transform_survey(request)
    assert request == original
    assert result["original_correction_result"] == original["correction_result"]
    assert result["provenance"]["request_sha256"] == digest(original)
    assert result["provenance"]["source_sha256"] == original["correction_result"]["dataset"]["metadata"]["source_sha256"]
    assert result["config"] == original["config"]
    assert result["geometry"]["mask"] == original["geometry"]["mask"]
    assert result["uncertainty"]["kind"] == "conditional_linear_noise_propagation"
    assert result["uncertainty"]["error_model"] == original["config"]["error_model"]
    out = tmp_path / "transform"
    export_bundle(request, result, out)
    restored = json.loads((out / "result.json").read_text(encoding="utf-8"))
    assert restored == result
    assert json.loads((out / "request.json").read_text(encoding="utf-8")) == original
    replay = replay_grid(restored, 0)
    grid = restored["grids"][0]
    assert [value is not None for value in replay] == grid["covered"]
    np.testing.assert_allclose([v for v in replay if v is not None],
                               [v for v in grid["predicted_mgal"] if v is not None], rtol=1e-9, atol=1e-9)
