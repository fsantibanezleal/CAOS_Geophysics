"""Actual authenticated HTTP → custody → scientific child → publication.

Only the host supervisor and native file/lock transport are test doubles.
The scientific child, source hashes, SQL and HTTP routes are real.
"""

import asyncio
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

import pytest

from app.physical_contract import CORRECTION, TRANSFORM, byte_sha, canonical, digest
from app.physical_dispatcher import (
    PhysicalScientificSupervisor, ScientificBinding, ScientificExecution, dispatch_m01_once,
)
from app.physical_linux_local import LinuxLocalScientificSupervisor, PinnedLocalScientificAuthority
from tests.api.test_physical_root_route import http_root, root_case, survey
from tests.api.test_physical_successor import successor
from tests.api.test_physical_transform_publication import actual_transforms
from tests.api.test_physical_upload import metadata

ROOT = Path(__file__).resolve().parents[2]


def source_hash(path):
    return sha256((ROOT/path).read_bytes()).hexdigest()


class TestSupervisor(PhysicalScientificSupervisor):
    """Portable test transport only. Never installed by the application.

    Fixture metrics exercise the custody contract, not host qualification.
    """
    __test__ = False

    def __init__(self, manifests):
        self.manifests = manifests
        self.calls = []

    def authorize(self, method_id, approved_manifests):
        manifest = self.manifests.get(method_id)
        if manifest is None or approved_manifests.get(digest(manifest)) != manifest:
            return None
        return ScientificBinding(manifest, byte_sha(b'portable test supervisor only'))

    async def execute(self, prepared, files, cancelled):
        assert not await cancelled()
        self.calls.append(prepared['request']['method_id'])
        stage = files.root / prepared['stage']
        command = [os.environ['GEOPHYSICS_SCIENCE_TEST_PYTHON'], '-I', '-B',
                   str(ROOT/'scripts/process_physical_job.py'), str(stage)]
        result = await asyncio.to_thread(subprocess.run, command, cwd=stage,
            capture_output=True, timeout=120, check=False)
        assert result.returncode == 0, result.stderr.decode(errors='replace')
        assert len(result.stdout) <= 65536 and len(result.stderr) <= 65536
        return ScientificExecution(digest(prepared['request']),
            prepared['request']['admission_receipt_sha256'],
            dict(wall_ms=20, cpu_ms=10, peak_rss_bytes=1048576, scratch_peak_bytes=4096),
            result.stdout, result.stderr)


@pytest.mark.parametrize('http_root', ['0005_physical_forest'], indirect=True)
@pytest.mark.parametrize('backend', ['portable', pytest.param('linux', marks=pytest.mark.skipif(
    sys.platform != 'linux', reason='Linux x86-64 native local execution'))])
def test_authenticated_correction_then_transform_dispatch(http_root, actual_transforms, backend, tmp_path):
    settings, physical, client, headers, project, _, _, foreign, password = http_root
    files = physical.leases.files
    original_read = files.read

    def read(key, *, cap, expected_bytes=None, expected_sha256=None):
        # The older portable fixture requires both expectations. Supply them
        # only for newly produced files, as the native bounded reader permits.
        if expected_bytes is None or expected_sha256 is None:
            path = files.root/key
            assert path.resolve().is_relative_to(files.root.resolve()) and path.stat().st_size <= cap
            body = path.read_bytes()
            expected_bytes = len(body) if expected_bytes is None else expected_bytes
            expected_sha256 = byte_sha(body) if expected_sha256 is None else expected_sha256
        return original_read(key, cap=cap, expected_bytes=expected_bytes, expected_sha256=expected_sha256)

    files.read = read
    original_write = files.write_new

    def write(key, body, *, cap, allow_empty=False):
        assert body or allow_empty
        original_write(key, body, cap=cap)

    files.write_new = write
    packet = actual_transforms['False']
    correction = json.loads(packet['correction']['request_bytes'])
    transform = json.loads(packet['transform']['request_bytes'])
    manifests = {}
    for method, request in ((CORRECTION, correction), (TRANSFORM, transform)):
        manifest = dict(request['module_manifest'],
            parser_sha256=source_hash('app/physical_contract.py'),
            wrapper_sha256=source_hash('app/physical_compute.py'))
        manifests[method] = manifest
    registry = json.loads(physical.participant.registration)
    registry['approved_manifests'] = {digest(m): m for m in manifests.values()}
    physical.participant.registration = canonical(registry)
    if backend == 'linux':
        files.root_path = files.root
        python = Path(os.environ['GEOPHYSICS_SCIENCE_TEST_PYTHON'])
        descriptor = canonical(dict(schema='geophysics.local-scientific-runtime/v1',
            purpose='local_scientific_only', python=str(python),
            python_sha256=sha256(python.read_bytes()).hexdigest(),
            launcher_sha256=source_hash('scripts/physical_local_child.py'),
            child_sha256=source_hash('scripts/process_physical_job.py'),
            methods={method: digest(manifest) for method, manifest in manifests.items()}))
        path = tmp_path/'local-runtime.json'
        path.write_bytes(descriptor)
        path.chmod(0o600)
        class RecordingLinuxSupervisor(LinuxLocalScientificSupervisor):
            def __init__(self, authority):
                super().__init__(authority)
                self.calls = []

            async def execute(self, prepared, files, cancelled):
                self.calls.append(prepared['request']['method_id'])
                return await super().execute(prepared, files, cancelled)

        supervisor = RecordingLinuxSupervisor(PinnedLocalScientificAuthority(path, byte_sha(descriptor)))
    else:
        supervisor = TestSupervisor(manifests)
    physical.scientific_supervisor = supervisor

    # Upload the exact authored scientific input, then create its root by HTTP.
    raw = canonical(json.loads(packet['correction']['input_bytes'])['payload'])
    meta = metadata()
    meta['source'].update(expected_bytes=len(raw), expected_sha256=byte_sha(raw))
    base = f'/api/projects/{project}'
    response = client.post(base+'/assets', content=raw, headers={
        **headers, 'Content-Type': 'application/json', 'X-Asset-Metadata': json.dumps(meta)})
    assert response.status_code == 201, response.text
    response = client.post(base+'/datasets', json={'asset_id': response.json()['asset_id']}, headers=headers)
    assert response.status_code == 201, response.text
    root = response.json()['dataset_id']
    methods = client.get(base+'/datasets/'+root+'/methods').json()
    assert [m['method_id'] for m in methods['methods']] == [CORRECTION]

    async def run_one():
        async with physical.leases.acquire():
            async with physical.worker.acquire_processing():
                return await dispatch_m01_once(settings, client.app.state.sessions, physical, 'fixture-worker')

    def submit(dataset, method, params):
        return client.post(base+'/jobs', json=dict(dataset_id=dataset, method_id=method,
                                                   parameters=params), headers=headers)

    assert submit(root, TRANSFORM, transform['parameters']).status_code == 422
    assert submit(root, CORRECTION, {'target': 'invented'}).status_code == 422
    response = submit(root, CORRECTION, correction['parameters'])
    assert response.status_code == 202, response.text
    correction_id = response.json()['job_id']
    assert response.json()['state'] == 'queued'
    assert client.portal.call(run_one).id == correction_id
    job = client.get(base+'/jobs/'+correction_id).json()
    assert job['state'] == 'succeeded', job
    result = client.get(base+'/jobs/'+correction_id+'/result')
    assert result.status_code == 200, result.text
    corrected = result.json()['output_dataset_id']
    assert result.json()['scientific_verdict'] == 'passed'
    response = submit(corrected, TRANSFORM, transform['parameters'])
    assert response.status_code == 202, response.text
    transform_id = response.json()['job_id']
    assert client.portal.call(run_one).id == transform_id
    job = client.get(base+'/jobs/'+transform_id).json()
    assert job['state'] == 'succeeded', job
    result = client.get(base+'/jobs/'+transform_id+'/result')
    assert result.status_code == 200, result.text
    assert result.json()['scientific_verdict'] == 'passed'
    assert supervisor.calls == [CORRECTION, TRANSFORM]
    assert client.portal.call(run_one) is None
    with closing(sqlite3.connect(settings.database_path)) as db:
        assert db.execute('SELECT method_id FROM physical_dataset_productions ORDER BY method_id').fetchall() == [
            (TRANSFORM,), (CORRECTION,)]
        assert db.execute('SELECT count(*) FROM physical_publication_intents').fetchone() == (0,)
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
    client.post('/api/auth/cookie/logout', headers=headers)
    assert client.post('/api/auth/cookie/login', data={'username': foreign+'@example.org',
        'password': password}, headers=headers).status_code == 204
    assert client.get(base+'/jobs/'+transform_id+'/result').status_code == 404


@pytest.mark.parametrize('http_root', ['0005_physical_forest'], indirect=True)
def test_no_supervisor_keeps_physical_lane_closed(http_root):
    _, _, client, headers, project, asset, *_ = http_root
    base = f'/api/projects/{project}'
    root = client.post(base+'/datasets', json={'asset_id': asset['asset_id']}, headers=headers).json()['dataset_id']
    response = client.post(base+'/jobs', json=dict(dataset_id=root, method_id=CORRECTION,
        parameters={'target': 'gravity_disturbance', 'uncertainty_model': 'independent_first_order'}), headers=headers)
    assert response.status_code == 409
    assert response.json()['code'] == 'physical_admission_closed'


def test_local_backend_refuses_unrecognized_platform(monkeypatch, tmp_path):
    monkeypatch.setattr('app.physical_linux_local._platform', lambda: False)
    authority = PinnedLocalScientificAuthority(tmp_path/'absent.json', '0'*64)
    assert LinuxLocalScientificSupervisor(authority).authorize(CORRECTION, {}) is None


@pytest.mark.skipif(sys.platform != 'linux', reason='Linux descriptor permissions')
def test_local_descriptor_rejects_changed_bytes(tmp_path):
    path = tmp_path/'local.json'
    body = canonical(dict(schema='geophysics.local-scientific-runtime/v1', purpose='local_scientific_only',
        python='/usr/bin/python3', python_sha256='0'*64, launcher_sha256='0'*64,
        child_sha256='0'*64, methods={}))
    path.write_bytes(body)
    path.chmod(0o600)
    authority = PinnedLocalScientificAuthority(path, byte_sha(body))
    assert authority.authorize(CORRECTION, {}) is None
    path.write_bytes(body+b' ')
    with pytest.raises(ValueError, match='physical_local_descriptor_pin'):
        authority.authorize(CORRECTION, {})
