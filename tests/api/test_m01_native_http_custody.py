"""Opt-in Linux M01 HTTP-to-child custody integration on a POSIX metadata mount.

Use pytest --basetemp on a disposable private Linux filesystem. This test never
installs a supervisor or changes host configuration. The local scientific
authority is explicitly scoped to this TestClient instance.
"""

import asyncio
from contextvars import Context
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys
import tempfile
from uuid import uuid4

import pytest

pytestmark = pytest.mark.skipif(
    sys.platform != 'linux' or not os.environ.get('GEOPHYSICS_M01_NATIVE_TEST_ROOT'),
    reason='requires explicit disposable Linux metadata filesystem',
)

from alembic import command
from fastapi.testclient import TestClient
from fastapi_users.password import PasswordHelper
from app.config import Settings
from app.physical_assembly import PhysicalAssembly
from app.physical_bootstrap import initialize_private_locks
from app.physical_contract import CORRECTION, TRANSFORM, byte_sha, canonical, digest
from app.physical_dispatcher import dispatch_m01_once
from app.physical_leases import WriterLeases
from app.physical_linux_local import LinuxLocalScientificSupervisor, PinnedLocalScientificAuthority
from app.physical_participation import WorkerExclusion
from app.physical_successor import REVISION
from app.server import create_app
from tests.api.test_physical_deleted_inventory import POLICY
from tests.api.test_physical_dispatcher import source_hash
from tests.api.test_physical_successor import successor as successor
from tests.api.test_physical_transform_publication import actual_transforms as actual_transforms
from tests.api.test_physical_upload import metadata


@pytest.fixture(scope='session', autouse=True)
def require_native_metadata():
    base = Path(os.environ['GEOPHYSICS_M01_NATIVE_TEST_ROOT']).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='m01-metadata-', dir=base) as name:
        root = Path(name)
        root.chmod(0o700)
        info = root.stat()
        assert info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700, (
            'native custody requires working POSIX ownership and mode metadata')


def test_native_http_correction_transform_and_custody(successor, actual_transforms, tmp_path):
    base = Path(os.environ['GEOPHYSICS_M01_NATIVE_TEST_ROOT']).resolve(strict=True)
    assert tmp_path.resolve().is_relative_to(base), 'pytest base must be inside the explicit test root'
    private = tmp_path / 'private'
    private.mkdir(mode=0o700)
    private.chmod(0o700)
    info = private.stat()
    assert info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700, (
        'native custody requires working POSIX ownership and mode metadata')

    config, database = successor
    command.upgrade(config, REVISION)
    owner, foreign = str(uuid4()), str(uuid4())
    password = 'native isolated fixture password'
    with closing(sqlite3.connect(database)) as db:
        for user in (owner, foreign):
            db.execute('INSERT INTO user VALUES(?,?,?,1,0,1)',
                       (user, user+'@example.org', PasswordHelper().hash(password)))
        db.commit()

    packet = actual_transforms['False']
    requests = {method: json.loads(packet[key]['request_bytes']) for method, key in
                ((CORRECTION, 'correction'), (TRANSFORM, 'transform'))}
    manifests = {method: dict(request['module_manifest'],
        parser_sha256=source_hash('app/physical_contract.py'),
        wrapper_sha256=source_hash('app/physical_compute.py')) for method, request in requests.items()}
    python = Path(os.environ['GEOPHYSICS_SCIENCE_TEST_PYTHON'])
    descriptor = canonical(dict(schema='geophysics.local-scientific-runtime/v1', purpose='local_scientific_only',
        python=str(python), python_sha256=hashlib.sha256(python.read_bytes()).hexdigest(),
        launcher_sha256=source_hash('scripts/physical_local_child.py'),
        child_sha256=source_hash('scripts/process_physical_job.py'),
        methods={method: digest(manifest) for method, manifest in manifests.items()}))
    descriptor_path = tmp_path/'local-runtime.json'
    descriptor_path.write_bytes(descriptor)
    descriptor_path.chmod(0o600)
    supervisor = LinuxLocalScientificSupervisor(PinnedLocalScientificAuthority(descriptor_path, byte_sha(descriptor)))
    locks = initialize_private_locks(private)
    leases = WriterLeases(private, **locks['.physical-writers.lock'])
    worker = WorkerExclusion(leases, **locks['.processing-worker.lock'])
    native = {name: dict(cap=1, bytes=1, sha256=byte_sha(marker), required=True)
              for name, marker in (('.physical-writers.lock', b'\0'), ('.processing-worker.lock', b'0'))}
    physical = PhysicalAssembly(leases, worker, source_policy_sha256=POLICY,
        approved_manifests={digest(m): m for m in manifests.values()}, approved_installations={},
        native_metadata=native, scientific_supervisor=supervisor, allow_local_science=True)
    settings = Settings(data_dir=private, db_path=database,
        auth_secret='isolated-native-http-fixture-secret-123456789',
        public_origin='http://testserver', cookie_secure=False, auth_mode='local')

    with TestClient(create_app(settings, physical=physical)) as client:
        headers = {'Origin': 'http://testserver',
                   'X-CSRF-Token': client.get('/api/auth/csrf').json()['csrf_token']}
        def login(user):
            response = client.post('/api/auth/cookie/login',
                data={'username': user+'@example.org', 'password': password}, headers=headers)
            assert response.status_code == 204, response.text

        login(owner)
        response = client.post('/api/projects', json={'name': 'Native M01 custody'}, headers=headers)
        assert response.status_code == 201, response.text
        project = response.json()['id']
        base_url = f'/api/projects/{project}'
        raw = canonical(json.loads(packet['correction']['input_bytes'])['payload'])
        meta = metadata()
        meta['source'].update(expected_bytes=len(raw), expected_sha256=byte_sha(raw))
        response = client.post(base_url+'/assets', content=raw, headers={**headers,
            'Content-Type': 'application/json', 'X-Asset-Metadata': json.dumps(meta)})
        assert response.status_code == 201, response.text
        asset = response.json()
        assert client.get(asset['download_url']).content == raw
        response = client.post(base_url+'/datasets', json={'asset_id': asset['asset_id']}, headers=headers)
        assert response.status_code == 201, response.text
        dataset = response.json()['dataset_id']

        async def run_one():
            async with leases.acquire():
                async with worker.acquire_processing():
                    return await dispatch_m01_once(settings, client.app.state.sessions, physical, 'native-test')

        async def lock_contention():
            async with leases.acquire():
                async with worker.acquire_processing():
                    worker.require_processing_held()
                    async def contender():
                        with pytest.raises(ValueError, match='physical_writer_busy'):
                            async with leases.acquire(exclusive=True, timeout=0):
                                pass
                        async with leases.acquire():
                            with pytest.raises(ValueError, match='physical_worker_busy'):
                                async with worker.acquire_processing():
                                    pass
                    await asyncio.create_task(contender(), context=Context())

        client.portal.call(lock_contention)
        for method, key in ((CORRECTION, 'correction'), (TRANSFORM, 'transform')):
            response = client.post(base_url+'/jobs', json=dict(dataset_id=dataset, method_id=method,
                parameters=requests[method]['parameters']), headers=headers)
            assert response.status_code == 202, response.text
            job = response.json()['job_id']
            assert client.portal.call(run_one).id == job
            result = client.get(base_url+'/jobs/'+job+'/result')
            assert result.status_code == 200, result.text
            assert result.json()['scientific_verdict'] == 'passed'
            dataset = result.json()['output_dataset_id']
        assert client.portal.call(run_one) is None
        client.post('/api/auth/cookie/logout', headers=headers)
        login(foreign)
        assert client.get(base_url+'/jobs/'+job+'/result').status_code == 404

    with closing(sqlite3.connect(database)) as db:
        assert db.execute('SELECT count(*) FROM physical_dataset_productions').fetchone() == (2,)
        assert db.execute('SELECT count(*) FROM physical_publication_intents').fetchone() == (0,)
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
        assert db.execute("SELECT count(*) FROM physical_custody_batches WHERE state='cleanup_pending'").fetchone()[0] >= 3
        datasets = db.execute('SELECT storage_key, byte_count, sha256 FROM observation_datasets').fetchall()
        stages = db.execute("SELECT b.stage_id, f.leaf, f.actual_bytes, f.actual_sha256 "
            "FROM physical_custody_batches b JOIN physical_custody_files f ON f.batch_id=b.batch_id "
            "WHERE b.state='cleanup_pending' AND f.state='present' AND f.location='stage'").fetchall()
    assert len(datasets) == 3 and stages
    for path, size, expected in [(private/key, size, expected) for key, size, expected in datasets] + [
            (private/'.job-staging'/stage/leaf, size, expected) for stage, leaf, size, expected in stages]:
        info = path.lstat()
        assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.geteuid()
        assert stat.S_IMODE(info.st_mode) == 0o600 and info.st_size == size
        assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    for name in ('.physical-writers.lock', '.processing-worker.lock'):
        assert stat.S_IMODE((private/name).stat().st_mode) == 0o600
