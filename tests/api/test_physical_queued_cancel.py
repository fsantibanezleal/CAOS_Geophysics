"""Queued cancellation preserves custody on unexpected files or conflicting state."""
from contextlib import closing
from uuid import uuid4
import os

import pytest

from app.physical_contract import CORRECTION, digest
from app.physical_queued_cancel import cancel_queued_physical_transaction
from app.physical_job_intake import reserve_physical_job_transaction
from app.physical_persistence import M
from tests.api.test_physical_job_intake import physical_root as physical_root
from tests.api.test_physical_roots import root_case as root_case
from tests.api.test_physical_successor import successor as successor
from tests.api.test_physical_wire import survey as survey
from tests.api.test_physical_classifier import classify
from tests.api.test_physical_root_intake import wal


@pytest.mark.skipif(os.name != 'posix', reason='POSIX descriptor-relative proof')
def test_absence_proof_rejects_existing_and_linked_paths(tmp_path):
    from app.physical_posix import PrivateFiles
    root = tmp_path / 'private'
    root.mkdir(mode=0o700)
    with PrivateFiles(root) as files:
        files.require_absent('.job-staging/missing')
        (root / '.job-staging').mkdir(mode=0o700)
        files.require_absent('.job-staging/missing')
        (root / '.job-staging' / 'present').mkdir(mode=0o700)
        with pytest.raises(ValueError):
            files.require_absent('.job-staging/present')
        (root / 'link').symlink_to(root / '.job-staging', target_is_directory=True)
        with pytest.raises(ValueError):
            files.require_absent('link/missing')


@pytest.mark.parametrize('conflict', ['none', 'stage', 'running', 'slots'])
def test_cancel_before_claim_retires_only_verified_empty_stage(physical_root, conflict):
    path, files, root = physical_root
    manifest = dict(schema='geophysics.physical-modules/v1', parser_sha256='a'*64,
        wrapper_sha256='b'*64, adapter_sha256='c'*64, core_sha256='d'*64, transform_sha256=None,
        runtime_manifest=dict(python='3.12.10', python_implementation='CPython',
            packages=dict(boule='0.5.0', harmonica='0.7.0', numpy='2.2.6', scipy='1.15.2')))
    job, batch = str(uuid4()), str(uuid4())
    common = dict(owner_id=root['owner_id'], project_id=root['project_id'], job_id=job)
    with closing(wal(path)) as db:
        reserve_physical_job_transaction(db, files, **common, dataset_id=root['root_dataset_id'], batch_id=batch,
            method_id=CORRECTION, parameters=dict(target='gravity_disturbance', uncertainty_model='independent_first_order'),
            approved_manifest=manifest, approved_manifests={digest(manifest):manifest}, admission_receipt_sha256='e'*64,
            quota_bytes=1024*M, created_us=10, created_at='2026-10-08 01:02:00',
            profile_records=None, approved_installations=None)
        db.commit()
    stage = files.root / '.job-staging' / job
    def require_absent(key):
        assert key == f'.job-staging/{job}'
        if stage.exists():
            raise ValueError('physical_path_present_or_unsafe')
    files.require_absent = require_absent
    if conflict == 'stage':
        stage.mkdir()
    with closing(wal(path)) as db:
        if conflict == 'running':
            db.execute("UPDATE processing_jobs SET state='running' WHERE id=?", (job,))
        if conflict == 'slots':
            db.execute('DELETE FROM physical_custody_files WHERE batch_id=? AND ordinal=1', (batch,))
        args = dict(common, finished_at='2026-10-08 01:03:00', finished_us=20)
        if conflict != 'none':
            with pytest.raises(ValueError):
                cancel_queued_physical_transaction(db, files, **args)
            assert db.execute('SELECT state FROM physical_custody_batches WHERE batch_id=?',(batch,)).fetchone() == ('reserved',)
            assert db.execute('SELECT permanent_reservation_bytes FROM physical_job_controls WHERE job_id=?',(job,)).fetchone() == (80*M,)
        else:
            cancel_queued_physical_transaction(db, files, **args)
            assert db.execute('SELECT state,error_code FROM processing_jobs WHERE id=?',(job,)).fetchone() == ('cancelled','physical_cancelled')
            assert db.execute('SELECT state,charged_bytes FROM physical_custody_batches WHERE batch_id=?',(batch,)).fetchone() == ('removed',0)
            assert db.execute('SELECT count(*) FROM physical_custody_files WHERE batch_id=?',(batch,)).fetchone() == (0,)
            assert db.execute('SELECT permanent_reservation_bytes FROM physical_job_controls WHERE job_id=?',(job,)).fetchone() == (0,)
            db.commit()
            result = classify(db, files, manifests={digest(manifest):manifest})
            assert result.classification == 'coherent_committed', result.reason
