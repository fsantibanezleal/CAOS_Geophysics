"""Provider references remain metadata, never a server-side fetch."""

import pytest
from pydantic import ValidationError

from app.schemas import SourceInput
from tests.api.conftest import GRAVITY_CSV, gravity_metadata


@pytest.mark.parametrize("url", [
    "http://survey.example/data", "https://user:pass@survey.example/data",
    "https://survey.example/data#part", "https://survey.example:9999/data",
    "https://survey.example/with space", "https://survey.example\\other",
])
def test_source_url_rejects_unsafe_references(url):
    with pytest.raises(ValidationError):
        SourceInput.model_validate({**gravity_metadata()["source"], "exact_url": url})


def test_source_url_roundtrips_without_fetching(harness):
    harness.account("source-url-owner@example.org")
    project = harness.project()
    metadata = gravity_metadata()
    url = "https://survey.example/data?version=2"
    metadata["source"]["exact_url"] = url
    response = harness.upload(project["id"], metadata=metadata)
    assert response.status_code == 201, response.text
    asset = response.json()
    assert asset["source"]["location"] == {"kind": "upload", "filename": "stations.csv", "exact_url": url}
    assert harness.client.get(asset["receipt"]).json()["source"]["location"]["exact_url"] == url
    assert harness.client.get(asset["download_url"]).content == GRAVITY_CSV
    metadata["source"]["exact_url"] = "file:///etc/passwd"
    assert harness.upload(project["id"], metadata=metadata).status_code == 422
    assert len(harness.client.get(f"/api/projects/{project['id']}/assets").json()["assets"]) == 1
