"""Real worker controls in private test storage, with opt-in Linux evidence."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import time

import psutil
import pytest

from app.mt_contract import M05_ID
from app.worker import run_one
from tests.api.test_online_mt import NATIVE, ROOT, complete, submit, upload_dataset

HOST = os.environ.get('GEOPHYSICS_RUN_HOST_ADMISSION') == '1'
CODE = ('app/worker.py', 'app/mt_compute.py', 'app/mt_contract.py',
        'app/processing_contract.py',
        'tests/api/test_worker_operational_admission.py')


def child_for(job_id):
    for child in psutil.Process().children(recursive=True):
        try:
            args = child.cmdline()
            if 'app.mt_compute' in args and job_id in args:
                return child
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return None


def wait_for_child(future, job_id):
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline and not future.done():
        child = child_for(job_id)
        if child is not None:
            return child
        time.sleep(.005)
    raise AssertionError('Scientific child was not observed')


def test_real_worker_controls(make_harness, tmp_path):
    if HOST:
        assert sys.platform == 'linux' and os.geteuid() != 0 and os.environ.get('STATE_DIRECTORY')
        revision = (ROOT / 'admission-source-revision.txt').read_text(encoding='ascii').strip()
        assert re.fullmatch(r'[0-9a-f]{40}', revision)
    harness = make_harness(mt_online_enabled=True, worker_wall_seconds=60)
    harness.account()
    project, _asset, dataset, original = upload_dataset(
        harness, NATIVE, station='HALFSPACE_100_NATIVE', count=24)
    assert original == NATIVE.read_bytes()
    assert hashlib.sha256(original).hexdigest() == '904f1e183f665ed642ff07d42ac3c1d7a4569b9590abe1d111401110db650039'
    cancelled = submit(harness, project, dataset, M05_ID, {})
    route = f"/api/projects/{project['id']}/jobs/{cancelled['job_id']}"
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(lambda: asyncio.run(run_one(harness.settings, poll_interval=.01)))
        child = wait_for_child(future, cancelled['job_id'])
        response = harness.request('POST', route + '/cancel')
        assert response.status_code == 200
        assert future.result(timeout=30) == cancelled['job_id']
    status = harness.client.get(route).json()
    assert status['state'] == 'cancelled' and status['error']['code'] == 'user_cancelled'
    assert not child.is_running() or child.status() == psutil.STATUS_ZOMBIE

    job = submit(harness, project, dataset, M05_ID, {})
    latencies = []
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(lambda: asyncio.run(run_one(harness.settings, poll_interval=.01)))
        wait_for_child(future, job['job_id'])
        while not future.done():
            started = time.perf_counter()
            response = harness.client.get('/api/auth/config', headers={'Cookie': ''})
            latencies.append((time.perf_counter() - started) * 1000)
            assert response.status_code == 200
            assert harness.client.get('/api/projects', headers={'Cookie': ''}).status_code == 401
            time.sleep(.01)
        assert future.result(timeout=30) == job['job_id']
    assert latencies
    status = harness.client.get(f"/api/projects/{project['id']}/jobs/{job['job_id']}").json()
    assert status['state'] == 'succeeded' and re.fullmatch(r'[0-9a-f]{64}', status['result_sha256'])
    p95 = sorted(latencies)[math.ceil(.95 * len(latencies)) - 1]
    assert p95 < 1000

    malformed = tmp_path / 'malformed.edi'
    malformed.write_bytes(original.replace(b'>ZXYR', b'>UNKNOWN', 1))
    bad_project, _asset, bad_data, _ = upload_dataset(
        harness, malformed, station='HALFSPACE_100_NATIVE', count=24)
    bad = submit(harness, bad_project, bad_data, M05_ID, {})
    assert asyncio.run(run_one(harness.settings)) == bad['job_id']
    bad_status = harness.client.get(f"/api/projects/{bad_project['id']}/jobs/{bad['job_id']}").json()
    assert bad_status['state'] == 'failed' and bad_status['result_url'] is None

    harness.account('other-worker-control@example.org')
    assert harness.client.get(f"/api/projects/{project['id']}/jobs/{job['job_id']}").status_code == 404
    assert harness.request('POST', route + '/cancel').status_code == 404
    if HOST:
        value = {
            'schema': 'geophysics.worker-controls/v1', 'source_revision': revision,
            'code_sha256': {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in CODE},
            'fixture_sha256': hashlib.sha256(original).hexdigest(),
            'effective_uid': os.geteuid(), 'method_id': M05_ID, 'public_listener': False,
            'nominal_result_sha256': status['result_sha256'], 'cancelled_child_stopped': True,
            'cancel_code': 'user_cancelled', 'malformed_state': bad_status['state'],
            'cross_owner_status': 404, 'anonymous_read_samples': len(latencies),
            'anonymous_read_p95_ms': p95,
            'scope': 'isolated_authored_control', 'admission_passed': True,
        }
        with (tmp_path / 'worker-controls.json').open('x', encoding='utf-8') as handle:
            json.dump(value, handle, sort_keys=True, allow_nan=False)
