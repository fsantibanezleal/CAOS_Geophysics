"""Actual physical producer bytes through portable lineage, including non-pass."""
from contextlib import closing
from copy import deepcopy
import io
import json
from pathlib import Path
import zipfile

import pytest

from app.physical_contract import byte_sha, canonical
from app.physical_lineage_bundle import lineage_zip, read_lineage_members, verify_lineage_zip
from app.physical_publication import publish_correction, publish_transform
from tests.api.test_physical_publication import actual_science as actual_science, publication as publication
from tests.api.test_physical_successor import successor as successor
from tests.api.test_physical_transform_publication import actual_transforms as actual_transforms
from tests.api.test_physical_transform_publication import transform_publication as transform_publication
from tests.api.test_physical_root_intake import wal
from tests.api.test_physical_forest import connect


def read_members(path, files, values, job_id):
    with closing(wal(path)) as db:
        return read_lineage_members(db, files, owner_id=values['owner_id'], project_id=values['project_id'],
                                    job_id=job_id, approved_manifests=values['approved_manifests'])


def test_correction_lineage_roundtrip_and_owner_boundary(publication):
    path, files, values, packet = publication
    with connect(path) as db:
        publish_correction(db, files, **values)
    with closing(wal(path)) as db:
        from app.physical_catalog import lineage_transaction
        from jsonschema import Draft202012Validator
        if not db.in_transaction:
            db.execute('BEGIN')
        lineage = lineage_transaction(db, files, owner_id=values['owner_id'], project_id=values['project_id'],
                                      dataset_id=packet['snapshot']['output_dataset_id'],
                                      approved_manifests=values['approved_manifests'])
        contract = json.loads((Path(__file__).resolve().parents[2] / 'docs/contracts/api.openapi.json').read_text())
        schema = contract['paths']['/api/projects/{project_id}/datasets/{dataset_id}/lineage']['get']['responses']['200']['content']['application/json']['schema']
        Draft202012Validator(schema).validate(lineage)
        db.rollback()
    job = packet['job']['id']
    members = read_members(path, files, values, job)
    archive = lineage_zip(members)
    manifest, restored = verify_lineage_zip(archive)
    assert restored == members
    assert len(manifest['nodes']) == 2 and len(manifest['edges']) == 1
    assert members['datasets/0001.json'] == packet['child_bytes']
    assert members['requests/0001.json'] == packet['request_bytes']
    assert members['results/0001.json'] == packet['result_bytes']
    assert manifest['raw_bytes_included'] is False
    assert lineage_zip(members) == archive
    from uuid import uuid4
    with pytest.raises(ValueError):
        read_members(path, files, dict(values, owner_id=str(uuid4())), job)

    changed = deepcopy(members)
    changed['requests/0001.json'] += b' '
    with pytest.raises(ValueError):
        verify_lineage_zip(_zip(changed))


def _zip(members, compression=zipfile.ZIP_STORED):
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=compression) as archive:
        for name, body in members.items():
            archive.writestr(name, body)
    return output.getvalue()


def test_transform_lineage_binds_all_prior_producers(transform_publication):
    path, files, values, packet = transform_publication
    with connect(path) as db:
        publish_transform(db, files, **values)
    members = read_members(path, files, values, packet['job']['id'])
    manifest, _ = verify_lineage_zip(lineage_zip(members))
    assert len(manifest['nodes']) == 3
    assert members['datasets/0002.json'] == packet['child_bytes']
    assert members['results/0002.json'] == packet['result_bytes']
    assert [e['job_id'] for e in manifest['edges']] == [
        json.loads(members[f'requests/{i:04d}.json'])['job_id'] for i in (1, 2)]
    # Rehashing the manifest cannot conceal a broken producer edge.
    altered = dict(members)
    request = json.loads(altered['requests/0002.json'])
    request['parent_production']['job_id'] = '00000000-0000-0000-0000-000000000000'
    altered['requests/0002.json'] = canonical(request)
    m = json.loads(altered['manifest.json'])
    m['members']['requests/0002.json'] = dict(bytes=len(altered['requests/0002.json']),
                                              sha256=byte_sha(altered['requests/0002.json']))
    altered['manifest.json'] = canonical(m)
    with pytest.raises(ValueError):
        verify_lineage_zip(_zip(altered))
    with pytest.raises(ValueError):
        verify_lineage_zip(_zip(members, zipfile.ZIP_DEFLATED))
    with pytest.raises(ValueError):
        verify_lineage_zip(_zip(dict(members, **{'../escape': b'x'})))


def test_lineage_route_requires_owner_and_physical_child(harness):
    from app.processing_contract import METHOD_ID
    from tests.api.conftest import processed_gravity_metadata

    missing = '/api/projects/00000000-0000-0000-0000-000000000000/jobs/00000000-0000-0000-0000-000000000000/export/lineage'
    assert harness.client.get(missing).status_code == 401
    harness.account()
    project = harness.project()
    _, dataset = harness.processed_dataset(project['id'], metadata=processed_gravity_metadata())
    response = harness.request('POST', f"/api/projects/{project['id']}/jobs", json={
        'dataset_id': dataset['dataset_id'], 'method_id': METHOD_ID, 'parameters': {'threshold': 6}})
    assert response.status_code == 202
    route = f"/api/projects/{project['id']}/jobs/{response.json()['job_id']}/export/lineage"
    response = harness.client.get(route)
    assert response.status_code == 409 and response.json()['code'] == 'lineage_unavailable'
    harness.account(email='foreign-lineage@example.org')
    assert harness.client.get(route).status_code == 404
