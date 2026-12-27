"""Real scientific child through the WAL stage and publication ledger.

Fixture files and supplied metrics are not native containment or host evidence.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import subprocess
from uuid import uuid4

import pytest

from app.physical_contract import CORRECTION, TRANSFORM, byte_sha, digest
from app.physical_job_intake import reserve_physical_job_transaction, seal_physical_job_transaction
from app.physical_job_stage import (prepare_physical_stage, complete_physical_stage,
    reserve_stage_publication_transaction, install_stage_publication)
from app.physical_publication import publish_correction_transaction, publish_transform_transaction, publish_correction
from app.physical_result_read import read_physical_result_transaction, read_physical_bundle_transaction, physical_bundle_response
from tests.api.test_physical_job_stage import StageFiles
from tests.api.test_physical_publication import actual_science as actual_science
from tests.api.test_physical_publication import publication
from tests.api.test_physical_transform_publication import actual_transforms as actual_transforms
from tests.api.test_physical_wire import survey as structural_survey
from tests.api.test_physical_root_intake import wal
from tests.api.test_physical_roots import root_case as root_case, install_fixture, publish_values
from tests.api.test_physical_successor import successor as successor


@pytest.fixture
def survey(actual_science):
    return json.loads(actual_science['input_bytes'])['payload']


def test_real_child_to_committed_publication(root_case, actual_science):
    from app.physical_roots import prepare_root_transaction, publish_root_transaction
    path, fixture, values, body, _ = root_case
    files = StageFiles(fixture)
    with closing(wal(path)) as db:
        prepare_root_transaction(db, files, **values)
        install_fixture(files, values, body)
        publish_root_transaction(db, files, **publish_values(values))
        db.commit()
    old = json.loads(actual_science['request_bytes'])
    root = Path(__file__).resolve().parents[2]
    source = lambda p: byte_sha((root/p).read_bytes())
    manifest = dict(old['module_manifest'], parser_sha256=source('app/physical_contract.py'),
        wrapper_sha256=source('app/physical_compute.py'), adapter_sha256=source('data-pipeline/gravity_station_adapter.py'),
        core_sha256=source('data-pipeline/gravity_processing.py'))
    manifests = {digest(manifest):manifest}
    job, batch, intent = (str(uuid4()) for _ in range(3))
    common = dict(owner_id=values['owner_id'], project_id=values['project_id'], job_id=job)
    with closing(wal(path)) as db:
        reserve_physical_job_transaction(db, files, **common, batch_id=batch, dataset_id=values['root_dataset_id'],
            method_id=CORRECTION, parameters=old['parameters'], approved_manifest=manifest,
            approved_manifests=manifests, admission_receipt_sha256='e'*64, quota_bytes=1024*1048576,
            created_us=10, created_at='2026-10-08 01:02:00', profile_records=None, approved_installations=None)
        db.execute("UPDATE processing_jobs SET state='running' WHERE id=?", (job,))
        db.commit()
    with closing(wal(path)) as db:
        prepared = prepare_physical_stage(db, files, **common, batch_id=batch)
        db.commit()
    stage = fixture.root / prepared['stage']
    child = subprocess.run([os.environ['GEOPHYSICS_SCIENCE_TEST_PYTHON'], '-I', '-B',
        str(root/'scripts/process_physical_job.py'), str(stage)], capture_output=True, timeout=120)
    assert child.returncode == 0, child.stderr.decode()
    metrics = dict(wall_ms=1000, cpu_ms=500, peak_rss_bytes=1048576, scratch_peak_bytes=4096)
    targets = complete_physical_stage(files, prepared, version=prepared['proposed_version'], metrics=metrics,
                                     stdout=child.stdout, stderr=child.stderr)
    with closing(wal(path)) as db:
        seal_physical_job_transaction(db, files, **common, batch_id=batch, sealed_us=20)
        db.commit()
    with closing(wal(path)) as db:
        assert reserve_stage_publication_transaction(db, files, **common, intent_id=intent, created_us=30) == targets
        db.commit()
    with closing(wal(path)) as db:
        install_stage_publication(db, files, **common, intent_id=intent)
        db.commit()
    with closing(wal(path)) as db:
        snapshot = publish_correction_transaction(db, files, owner_id=common['owner_id'],
            project_id=common['project_id'], intent_id=intent, approved_manifests=manifests,
            metrics=dict(wall_ms=1000, cpu_ms=500, peak_rss_bytes=1048576, scratch_bytes=4096),
            finished_at='2026-10-08 01:03:00')
        assert snapshot['output_dataset_id'] == prepared['child_dataset_id']
        db.commit()
        assert db.execute('SELECT state FROM processing_jobs WHERE id=?', (job,)).fetchone() == ('succeeded',)
    check_result_export(path, files, common, manifests)


@pytest.fixture(params=['False', 'True'], ids=['pass', 'height-nonpass'])
def transform_parent(request, successor, actual_transforms):
    packet = actual_transforms[request.param]
    path, fixture, values, correction = publication.__wrapped__(successor, packet['correction'])
    from tests.api.test_physical_forest import connect
    with connect(path) as db:
        publish_correction(db, fixture, **values)
    return path, StageFiles(fixture), packet['transform'], correction['approved_manifest']


def test_real_transform_to_committed_publication(transform_parent):
    path, files, packet, correction_manifest = transform_parent
    old = json.loads(packet['request_bytes'])
    root = Path(__file__).resolve().parents[2]
    source = lambda p: byte_sha((root/p).read_bytes())
    manifest = dict(old['module_manifest'], parser_sha256=source('app/physical_contract.py'),
        wrapper_sha256=source('app/physical_compute.py'), core_sha256=source('data-pipeline/gravity_processing.py'),
        transform_sha256=source('data-pipeline/gravity_transforms.py'))
    manifests = {digest(manifest):manifest, digest(correction_manifest):correction_manifest}
    job, batch, intent = (str(uuid4()) for _ in range(3))
    common = dict(owner_id=old['owner_id'], project_id=old['project_id'], job_id=job)
    with closing(wal(path)) as db:
        reserve_physical_job_transaction(db, files, **common, batch_id=batch, dataset_id=old['dataset_id'],
            method_id=TRANSFORM, parameters=old['parameters'], approved_manifest=manifest, approved_manifests=manifests,
            admission_receipt_sha256='e'*64, quota_bytes=1024*1048576, created_us=10,
            created_at='2026-10-08 01:02:00', profile_records=None, approved_installations=None)
        db.execute("UPDATE processing_jobs SET state='running' WHERE id=?", (job,))
        db.commit()
    with closing(wal(path)) as db:
        prepared = prepare_physical_stage(db, files, **common, batch_id=batch)
        db.commit()
    child = subprocess.run([os.environ['GEOPHYSICS_SCIENCE_TEST_PYTHON'], '-I', '-B',
        str(root/'scripts/process_physical_job.py'), str(files.root/prepared['stage'])], capture_output=True, timeout=120)
    assert child.returncode == 0, child.stderr.decode()
    metrics = dict(wall_ms=1000, cpu_ms=500, peak_rss_bytes=1048576, scratch_peak_bytes=4096)
    complete_physical_stage(files, prepared, version=prepared['proposed_version'], metrics=metrics,
                            stdout=child.stdout, stderr=child.stderr)
    with closing(wal(path)) as db:
        seal_physical_job_transaction(db, files, **common, batch_id=batch, sealed_us=20)
        db.commit()
    with closing(wal(path)) as db:
        reserve_stage_publication_transaction(db, files, **common, intent_id=intent, created_us=30)
        db.commit()
    with closing(wal(path)) as db:
        install_stage_publication(db, files, **common, intent_id=intent)
        db.commit()
    with closing(wal(path)) as db:
        output = publish_transform_transaction(db, files, owner_id=common['owner_id'], project_id=common['project_id'],
            intent_id=intent, approved_manifests=manifests, metrics=dict(wall_ms=1000, cpu_ms=500,
            peak_rss_bytes=1048576, scratch_bytes=4096), finished_at='2026-10-08 01:03:00')
        expected = json.loads(packet['child_bytes'])['production']['scientific_verdict']
        assert output['production']['scientific_verdict'] == expected
        db.commit()
        assert db.execute('SELECT state FROM processing_jobs WHERE id=?', (job,)).fetchone() == ('succeeded',)
    check_result_export(path, files, common, manifests)


def check_result_export(path, files, common, manifests):
    import io
    import zipfile
    with closing(wal(path)) as db:
        args = dict(common, approved_manifests=manifests)
        result = read_physical_result_transaction(db, files, **args)
        members = read_physical_bundle_transaction(db, files, **args)
        assert members['result.json'] == result
        response = physical_bundle_response(members, common['job_id'])
        with zipfile.ZipFile(io.BytesIO(response.body)) as archive:
            assert {name:archive.read(name) for name in archive.namelist()} == members
        manifest = json.loads(members['manifest.json'])
        assert all(manifest['members'][key]['sha256'] == byte_sha(value)
                   for key, value in members.items() if key != 'manifest.json')
        with pytest.raises(ValueError):
            read_physical_result_transaction(db, files, **dict(args, owner_id=str(uuid4())))
        db.rollback()
    target = files.root / f"derived/{common['owner_id']}/{common['project_id']}/results/{common['job_id']}.json"
    target.write_bytes(b'changed result')
    with closing(wal(path)) as db, pytest.raises(ValueError):
        read_physical_result_transaction(db, files, **args)
