"""Stage integration with a real WAL ledger and bounded fixture files.

These controls exercise orchestration, not Linux durability or CPU admission.
"""
from contextlib import closing
from uuid import uuid4

import pytest

from app.physical_contract import CORRECTION, byte_sha, canonical, digest
from app.physical_job_intake import reserve_physical_job_transaction, seal_physical_job_transaction
from app.physical_job_stage import (prepare_physical_stage, complete_physical_stage,
    reserve_stage_publication_transaction, install_stage_publication)
from tests.api.test_physical_job_intake import physical_root as physical_root
from tests.api.test_physical_root_intake import wal
from tests.api.test_physical_roots import root_case as root_case
from tests.api.test_physical_successor import successor as successor
from tests.api.test_physical_wire import survey as survey


class StageFiles:
    def __init__(self, fixture):
        self.fixture, self.root = fixture, fixture.root

    def read(self, key, *, cap, expected_bytes=None, expected_sha256=None):
        body = (self.root / key).read_bytes()
        assert len(body) <= cap
        if expected_bytes is not None:
            if len(body) != expected_bytes or byte_sha(body) != expected_sha256:
                raise ValueError('fixture_file_changed')
        return body

    def create_directory(self, key, *, exist_ok=False):
        (self.root / key).mkdir(exist_ok=exist_ok)

    def write_new(self, key, body, *, cap, allow_empty=False):
        assert (0 if allow_empty else 1) <= len(body) <= cap
        with (self.root / key).open('xb') as stream:
            stream.write(body)

    def verify_directory(self, key, *, expected_files):
        self.fixture.verify_directory(key, expected_files=expected_files)

    def install(self, source, target, *, cap, expected_bytes, expected_sha256):
        body = self.read(source, cap=cap, expected_bytes=expected_bytes, expected_sha256=expected_sha256)
        path = self.root / target
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(body)


def test_reserved_stage_to_sealed_inventory(physical_root, monkeypatch):
    path, fixture, values = physical_root
    files = StageFiles(fixture)
    manifest = dict(schema='geophysics.physical-modules/v1', parser_sha256='a'*64,
        wrapper_sha256='b'*64, adapter_sha256='c'*64, core_sha256='d'*64, transform_sha256=None,
        runtime_manifest=dict(python='3.12.10', python_implementation='CPython',
            packages=dict(boule='0.5.0', harmonica='0.7.0', numpy='2.2.6', scipy='1.15.2')))
    job, batch = str(uuid4()), str(uuid4())
    common = dict(owner_id=values['owner_id'], project_id=values['project_id'], job_id=job, batch_id=batch)
    with closing(wal(path)) as db:
        reservation = reserve_physical_job_transaction(db, files, **common,
            dataset_id=values['root_dataset_id'], method_id=CORRECTION,
            parameters=dict(target='gravity_disturbance', uncertainty_model='independent_first_order'),
            approved_manifest=manifest, approved_manifests={digest(manifest):manifest},
            admission_receipt_sha256='e'*64, quota_bytes=1024*1048576, created_us=10,
            created_at='2026-10-08 01:02:00', profile_records=None, approved_installations=None)
        db.execute("UPDATE processing_jobs SET state='running' WHERE id=?", (job,))
        db.commit()
    with closing(wal(path)) as db:
        with pytest.raises(ValueError, match='forest_identity_not_found'):
            prepare_physical_stage(db, files, **dict(common, owner_id=str(uuid4())))
    with closing(wal(path)) as db:
        prepared = prepare_physical_stage(db, files, **common)
    assert prepared['child_dataset_id'] == reservation['child_dataset_id']
    assert prepared['proposed_version'] == 2
    stage = fixture.root / prepared['stage']
    science = {'authored':'transport control'}
    sci = canonical(science, scientific=True)
    completion = dict(schema='geophysics.physical-child-completion/v1', job_id=job, method_id=CORRECTION,
        scientific_request_sha256=prepared['request']['scientific_request_sha256'],
        scientific_result_sha256=digest(science, scientific=True), output_bytes=len(sci),
        output_sha256=byte_sha(sci), scientific_verdict='passed')
    (stage/'scientific.json').write_bytes(sci)
    (stage/'complete.json').write_bytes(canonical(completion))
    # Publication of real scientific payloads is exercised by the child tests.
    child = canonical(dict(dataset_id=prepared['child_dataset_id'], version=prepared['proposed_version'], payload=science))
    result = canonical(dict(job_id=job, output_dataset_sha256=byte_sha(child), scientific_result=science))
    monkeypatch.setattr('app.physical_compute.package_physical_outputs', lambda **kwargs: (child, result))
    targets = complete_physical_stage(files, prepared, version=2, metrics={}, stdout=b'', stderr=b'')
    assert {t['kind'] for t in targets} == {'dataset','result'}
    with closing(wal(path)) as db:
        inventory = seal_physical_job_transaction(db, files, **common, sealed_us=20)
        assert len(inventory['initial_files']) == 8
        assert (stage/'stdout.txt').read_bytes() == (stage/'stderr.txt').read_bytes() == b''
        db.commit()
    intent = str(uuid4())
    with closing(wal(path)) as db:
        reserved_targets = reserve_stage_publication_transaction(db, files, **{
            k:v for k,v in common.items() if k != 'batch_id'}, intent_id=intent, created_us=30)
        assert reserved_targets == targets
        db.commit()
    with closing(wal(path)) as db:
        assert install_stage_publication(db, files, **{k:v for k,v in common.items() if k != 'batch_id'},
                                         intent_id=intent) == targets
        db.commit()
    for target in targets:
        assert byte_sha((fixture.root / target['storage_key']).read_bytes()) == target['sha256']
