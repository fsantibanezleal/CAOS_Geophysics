"""Authenticated HTTP reads of real scientific transform publication bytes.

The portable fixture supplies file/lease transport and supervisor metrics.
Its isolated publication ledger lacks the original root custody history, so
startup reconciliation is outside this HTTP read test. It does not establish
native Linux containment or host admission.
"""
from contextlib import closing
import json
import sqlite3
from uuid import uuid4

from fastapi.testclient import TestClient
from fastapi_users.password import PasswordHelper

from app.physical_contract import byte_sha, canonical
from app.physical_lineage_bundle import verify_lineage_zip
from app.physical_publication import publish_transform_transaction
from app.server import create_app
from tests.api.test_physical_assembly import bound_fixture
from tests.api.test_physical_root_intake import wal
from tests.api.test_physical_publication import actual_science as actual_science
from tests.api.test_physical_successor import successor as successor
from tests.api.test_physical_transform_publication import actual_transforms as actual_transforms
from tests.api.test_physical_transform_publication import transform_publication as transform_publication


def test_published_transform_lineage_over_owned_http(transform_publication, monkeypatch):
    path, files, values, packet = transform_publication
    with closing(wal(path)) as db:
        child = publish_transform_transaction(db, files, **values)
        db.commit()
    settings, physical = bound_fixture((path, files), monkeypatch)
    registration = json.loads(physical.participant.registration)
    registration['approved_manifests'] = values['approved_manifests']
    physical.participant.registration = canonical(registration)
    async def fixture_startup(settings, sessions):
        # The isolated scientific publication fixture is not a full boot image.
        return None
    monkeypatch.setattr(physical, 'startup', fixture_startup)
    owner, project, job = values['owner_id'], values['project_id'], packet['job']['id']
    foreign, password = str(uuid4()), 'physical lineage fixture password'
    with closing(sqlite3.connect(path)) as db:
        db.execute('UPDATE user SET hashed_password=? WHERE id=?', (PasswordHelper().hash(password), owner))
        db.execute('INSERT INTO user VALUES(?,?,?,1,0,1)',
                   (foreign, foreign+'@example.org', PasswordHelper().hash(password)))
        db.commit()
    with TestClient(create_app(settings, physical=physical)) as client:
        headers = {'Origin': 'http://testserver', 'X-CSRF-Token': client.get('/api/auth/csrf').json()['csrf_token']}
        login = client.post('/api/auth/cookie/login', data={'username': owner+'@example.org', 'password': password}, headers=headers)
        assert login.status_code == 204, login.text
        base = f'/api/projects/{project}'
        response = client.get(f"{base}/datasets/{child['dataset_id']}/lineage")
        assert response.status_code == 200, response.text
        assert response.headers['cache-control'] == 'no-store'
        lineage = response.json()
        assert [n['kind'] for n in lineage['nodes']] == ['root', 'derived', 'derived']
        assert lineage['selected_dataset_id'] == child['dataset_id']
        assert lineage['productions'][-1]['job_id'] == job
        assert lineage['productions'][-1]['scientific_verdict'] == child['production']['scientific_verdict']
        assert lineage['nodes'][-1]['sha256'] == byte_sha(packet['child_bytes'])
        root_id = lineage['nodes'][0]['dataset_id']
        root_response = client.get(f'{base}/datasets/{root_id}/lineage')
        assert root_response.status_code == 200
        assert len(root_response.json()['nodes']) == 1 and root_response.json()['productions'] == []
        parent_id = lineage['nodes'][1]['dataset_id']
        parent_response = client.get(f'{base}/datasets/{parent_id}/lineage')
        assert parent_response.status_code == 200
        assert len(parent_response.json()['nodes']) == 2
        exported = client.get(f'{base}/jobs/{job}/export/lineage')
        assert exported.status_code == 200, exported.text
        manifest, members = verify_lineage_zip(exported.content)
        assert manifest['selected_dataset_id'] == child['dataset_id']
        assert members['datasets/0002.json'] == packet['child_bytes']
        assert members['results/0002.json'] == packet['result_bytes']
        # A changed stored child cannot be reported as a verified lineage.
        stored = files.root / f"derived/{owner}/{project}/datasets/{child['dataset_id']}.json"
        original = stored.read_bytes()
        try:
            stored.write_bytes(original + b' ')
            assert client.get(f"{base}/datasets/{child['dataset_id']}/lineage").status_code == 409
            assert client.get(f'{base}/jobs/{job}/export/lineage').status_code == 409
        finally:
            stored.write_bytes(original)
        assert client.post('/api/auth/cookie/logout', headers=headers).status_code == 204
        assert client.get(f"{base}/datasets/{child['dataset_id']}/lineage").status_code == 401
        login = client.post('/api/auth/cookie/login', data={'username': foreign+'@example.org', 'password': password}, headers=headers)
        assert login.status_code == 204
        assert client.get(f"{base}/datasets/{child['dataset_id']}/lineage").status_code == 404
        assert client.get(f'{base}/jobs/{job}/export/lineage').status_code == 404
