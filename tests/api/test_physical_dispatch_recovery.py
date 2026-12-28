"""Authenticated M01 failure recovery with real custody SQL and file inventory."""

from contextlib import closing
import asyncio
import json
import sqlite3

import pytest
from sqlalchemy import update

from app.models import ProcessingJob
from app.physical_contract import CORRECTION, byte_sha, canonical, digest
from app.physical_dispatcher import (
    PhysicalScientificSupervisor, ScientificBinding, ScientificStopped, dispatch_m01_once,
)
from app.physical_producer import PINS
from app.physical_linux_local import LinuxLocalScientificSupervisor, LinuxRuntimeBinding, LinuxScientificAuthority
from tests.api.test_physical_classifier import classify
from tests.api.test_physical_root_route import http_root, root_case, survey, successor


class StoppingSupervisor(PhysicalScientificSupervisor):
    def __init__(self, manifest, mode, sessions):
        self.manifest, self.mode, self.sessions = manifest, mode, sessions

    def authorize(self, method_id, approved_manifests):
        if method_id == CORRECTION and approved_manifests.get(digest(self.manifest)) == self.manifest:
            return ScientificBinding(self.manifest, 'b'*64)

    async def execute(self, prepared, files, cancelled):
        stage = files.root/prepared['stage']
        (stage/'scientific.json').write_bytes(b'partial scientific output')
        if self.mode == 'cancel':
            # Simulate the durable running-job cancellation racing with the child.
            async with self.sessions() as session:
                await session.execute(update(ProcessingJob).where(
                    ProcessingJob.id == prepared['request']['job_id']).values(cancel_requested=True))
                await session.commit()
            assert await cancelled()
        if self.mode == 'unknown':
            raise RuntimeError('child extinction unproven')
        if self.mode == 'extra':
            (stage/'unexpected').write_bytes(b'unknown')
        if self.mode == 'spool':
            (stage/'input.json').write_bytes(b'changed')
        request_hash = digest(prepared['request']) if self.mode != 'forged' else '0'*64
        raise ScientificStopped(request_hash, 'b'*64,
                                'physical_cancelled' if self.mode == 'cancel' else 'physical_execution_failed')


@pytest.mark.parametrize('http_root', ['0005_physical_forest'], indirect=True)
@pytest.mark.parametrize('mode', ['failure', 'cancel', 'unknown', 'forged', 'extra', 'spool', 'no-stage'])
def test_dispatch_retires_only_proven_closed_inventory(http_root, mode):
    settings, physical, client, headers, project, asset, *_ = http_root
    files = physical.leases.files
    original_read = files.read

    def read(key, *, cap, expected_bytes=None, expected_sha256=None):
        if expected_bytes is None or expected_sha256 is None:
            path = files.root/key
            assert path.resolve().is_relative_to(files.root.resolve()) and path.stat().st_size <= cap
            body = path.read_bytes()
            expected_bytes = len(body) if expected_bytes is None else expected_bytes
            expected_sha256 = byte_sha(body) if expected_sha256 is None else expected_sha256
        return original_read(key, cap=cap, expected_bytes=expected_bytes, expected_sha256=expected_sha256)

    def absent(key):
        assert not (files.root/key).exists()

    files.read, files.require_absent = read, absent
    manifest = dict(schema='geophysics.physical-modules/v1', parser_sha256='1'*64,
        wrapper_sha256='2'*64, adapter_sha256='3'*64, core_sha256='4'*64, transform_sha256=None,
        runtime_manifest=dict(python='3.12.1', python_implementation='CPython', packages=PINS))
    registry = json.loads(physical.participant.registration)
    registry['approved_manifests'] = {digest(manifest): manifest}
    physical.participant.registration = canonical(registry)
    physical.scientific_supervisor = StoppingSupervisor(manifest, mode, client.app.state.sessions)
    base = f'/api/projects/{project}'
    root = client.post(base+'/datasets', json={'asset_id': asset['asset_id']}, headers=headers).json()['dataset_id']
    response = client.post(base+'/jobs', json=dict(dataset_id=root, method_id=CORRECTION,
        parameters=dict(target='gravity_disturbance', uncertainty_model='independent_first_order')), headers=headers)
    assert response.status_code == 202, response.text
    job_id = response.json()['job_id']
    if mode == 'no-stage':
        create = files.create_directory
        def fail(key, **kwargs):
            if key == '.job-staging/'+job_id:
                raise OSError('injected allocation failure')
            return create(key, **kwargs)
        files.create_directory = fail

    async def run_one():
        async with physical.leases.acquire():
            async with physical.worker.acquire_processing():
                return await dispatch_m01_once(settings, client.app.state.sessions, physical, 'fixture')

    if mode in ('unknown', 'forged', 'extra', 'spool'):
        with pytest.raises((ValueError, RuntimeError, ScientificStopped)):
            client.portal.call(run_one)
    else:
        assert client.portal.call(run_one).id == job_id
    with closing(sqlite3.connect(settings.database_path)) as db:
        state, code, wall, cpu, rss, scratch = db.execute(
            'SELECT state,error_code,wall_ms,physical_cpu_ms,peak_rss_bytes,scratch_bytes '
            'FROM processing_jobs WHERE id=?', (job_id,)).fetchone()
        batch_state, charge = db.execute(
            'SELECT state,charged_bytes FROM physical_custody_batches WHERE stage_id=?', (job_id,)).fetchone()
        reserved = db.execute('SELECT permanent_reservation_bytes FROM physical_job_controls WHERE job_id=?',
                              (job_id,)).fetchone()[0]
        assert db.execute('SELECT count(*) FROM physical_dataset_productions').fetchone() == (0,)
        assert db.execute('PRAGMA foreign_key_check').fetchall() == []
        if mode in ('unknown', 'forged', 'extra', 'spool'):
            assert (state, code, batch_state) == ('running', None, 'reserved')
            assert charge == 256*1048576 and reserved == 80*1048576
        else:
            assert (state, code) == (('cancelled', 'physical_cancelled') if mode == 'cancel'
                                     else ('failed', 'physical_execution_failed'))
            assert (wall, cpu, rss, scratch) == (None, None, None, None) and reserved == 0
            if mode == 'no-stage':
                assert (batch_state, charge) == ('removed', 0)
            else:
                assert batch_state == 'cleanup_pending'
                assert charge == sum(p.stat().st_size for p in (files.root/'.job-staging'/job_id).iterdir())
            db.row_factory = None
            result = classify(db, files, manifests=registry['approved_manifests'])
            assert result.classification == 'coherent_committed', result.reason


def test_local_supervisor_drains_thread_before_reporting_cancellation(monkeypatch, tmp_path):
    import threading
    started, reaped = threading.Event(), threading.Event()
    request = dict(method_id=CORRECTION, module_manifest={'fixture': True}, admission_receipt_sha256='b'*64)
    binding = ScientificBinding(request['module_manifest'], 'b'*64)

    class Authority(LinuxScientificAuthority):
        def authorize(self, method_id, approved_manifests):
            return LinuxRuntimeBinding(binding, tmp_path/'unused', '0'*64, '0'*64, '0'*64)

    def run_owned(_binding, _prepared, _files, stop, extinct):
        started.set()
        assert stop.wait(5)
        extinct.set()
        reaped.set()
        raise ValueError('stopped')

    monkeypatch.setattr('app.physical_linux_local._run', run_owned)

    async def run():
        async def not_cancelled():
            return False
        task = asyncio.create_task(LinuxLocalScientificSupervisor(Authority()).execute(
            {'request': request}, None, not_cancelled))
        while not started.is_set():
            await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(ScientificStopped) as caught:
            await task
        assert reaped.is_set()
        assert caught.value.task_cancelled and caught.value.error_code == 'physical_child_interrupted'
        assert caught.value.request_sha256 == digest(request)

    asyncio.run(run())


def test_local_supervisor_never_attests_uncertain_launch(monkeypatch, tmp_path):
    request = dict(method_id=CORRECTION, module_manifest={'fixture': True}, admission_receipt_sha256='b'*64)
    class Authority(LinuxScientificAuthority):
        def authorize(self, method_id, approved_manifests):
            return LinuxRuntimeBinding(ScientificBinding(request['module_manifest'], 'b'*64),
                                       tmp_path/'unused', '0'*64, '0'*64, '0'*64)
    def uncertain(*args):
        raise RuntimeError('launch state unknown')
    monkeypatch.setattr('app.physical_linux_local._run', uncertain)
    async def not_cancelled():
        return False
    with pytest.raises(RuntimeError, match='launch state unknown'):
        asyncio.run(LinuxLocalScientificSupervisor(Authority()).execute(
            {'request': request}, None, not_cancelled))
