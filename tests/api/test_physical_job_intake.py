"""Real WAL job reservations against an audited structural root, without host admission."""
from contextlib import closing
from uuid import uuid4

import pytest

from app.physical_contract import CORRECTION, TRANSFORM, digest
from app.physical_persistence import M
from app.physical_job_intake import reserve_physical_job_transaction
from tests.api.test_physical_root_intake import wal
from tests.api.test_physical_roots import root_case, install_fixture, publish_values
from tests.api.test_physical_successor import successor
from tests.api.test_physical_wire import survey
from tests.ops.physical_sql_fixture import insert


@pytest.fixture
def physical_root(root_case):
    from app.physical_roots import prepare_root, publish_root
    from tests.api.test_physical_forest import connect
    path, files, values, body, _ = root_case
    with connect(path) as db:
        prepare_root(db, files, **values)
        install_fixture(files, values, body)
        publish_root(db, files, **publish_values(values))
    return path, files, values


def test_reservation_is_atomic_and_reuses_matching_job(physical_root):
    path, files, values = physical_root
    manifest = dict(schema="geophysics.physical-modules/v1", parser_sha256="a"*64,
        wrapper_sha256="b"*64, adapter_sha256="c"*64, core_sha256="d"*64, transform_sha256=None,
        runtime_manifest=dict(python="3.12.10", python_implementation="CPython",
            packages=dict(boule="0.5.0", harmonica="0.7.0", numpy="2.2.6", scipy="1.15.2")))
    args = dict(owner_id=values["owner_id"], project_id=values["project_id"], dataset_id=values["root_dataset_id"],
        job_id=str(uuid4()), batch_id=str(uuid4()), method_id=CORRECTION,
        parameters=dict(target="gravity_disturbance", uncertainty_model="independent_first_order"),
        approved_manifest=manifest, approved_manifests={digest(manifest): manifest},
        admission_receipt_sha256="e"*64, quota_bytes=1024*M, created_us=10,
        created_at="2026-10-08 01:02:00", profile_records=None, approved_installations=None)
    with closing(wal(path)) as db:
        first = reserve_physical_job_transaction(db, files, **args)
        assert not first["reused"] and first["request"]["dataset_id"] == args["dataset_id"]
        assert db.execute("SELECT state FROM processing_jobs WHERE id=?", (args["job_id"],)).fetchone() == ("queued",)
        assert db.execute("SELECT state,charged_bytes FROM physical_custody_batches WHERE batch_id=?",
            (args["batch_id"],)).fetchone() == ("reserved", 256*M)
        assert db.execute("SELECT count(*) FROM physical_custody_files WHERE batch_id=?",
            (args["batch_id"],)).fetchone() == (8,)
        with closing(__import__("sqlite3").connect(path)) as independent:
            assert independent.execute("SELECT count(*) FROM processing_jobs").fetchone() == (0,)
        db.commit()
    with closing(wal(path)) as db:
        again = reserve_physical_job_transaction(db, files, **dict(args, job_id=str(uuid4()), batch_id=str(uuid4())))
        assert again == dict(job_id=args["job_id"], reused=True)
        assert db.execute("SELECT count(*) FROM processing_jobs").fetchone() == (1,)


def test_reservation_rejects_quota_and_foreign_dataset(physical_root):
    path, files, values = physical_root
    manifest = dict(schema="geophysics.physical-modules/v1", parser_sha256="a"*64,
        wrapper_sha256="b"*64, adapter_sha256="c"*64, core_sha256="d"*64, transform_sha256=None,
        runtime_manifest=dict(python="3.12.10", python_implementation="CPython",
            packages=dict(boule="0.5.0", harmonica="0.7.0", numpy="2.2.6", scipy="1.15.2")))
    args = dict(owner_id=values["owner_id"], project_id=values["project_id"], dataset_id=values["root_dataset_id"],
        job_id=str(uuid4()), batch_id=str(uuid4()), method_id=CORRECTION,
        parameters=dict(target="gravity_disturbance", uncertainty_model="independent_first_order"),
        approved_manifest=manifest, approved_manifests={digest(manifest): manifest},
        admission_receipt_sha256="e"*64, quota_bytes=10*M, created_us=10,
        created_at="2026-10-08 01:02:00", profile_records=None, approved_installations=None)
    with closing(wal(path)) as db:
        for changes in ({}, dict(owner_id=str(uuid4()))):
            with pytest.raises(ValueError):
                reserve_physical_job_transaction(db, files, **dict(args, **changes))
            assert db.execute("SELECT count(*) FROM processing_jobs").fetchone() == (0,)


@pytest.mark.parametrize("damage", [None, "extra", "request", "completion"])
def test_seal_measures_complete_stage_without_publishing(physical_root, damage):
    from app.physical_contract import byte_sha, canonical
    from app.physical_job_intake import seal_physical_job_transaction
    path, files, values = physical_root
    original_read = files.read
    # The root fixture normally requires expected identities. Stage sealing
    # measures reserved files for the first time, so use the same bounded
    # fixture reader with identities computed from the actual fixture bytes.
    def read_measured(key, *, cap, expected_bytes=None, expected_sha256=None):
        body = (files.root / key).read_bytes()
        return original_read(key, cap=cap, expected_bytes=len(body) if expected_bytes is None else expected_bytes,
                             expected_sha256=byte_sha(body) if expected_sha256 is None else expected_sha256)
    files.read = read_measured
    manifest = dict(schema="geophysics.physical-modules/v1", parser_sha256="a"*64,
        wrapper_sha256="b"*64, adapter_sha256="c"*64, core_sha256="d"*64, transform_sha256=None,
        runtime_manifest=dict(python="3.12.10", python_implementation="CPython",
            packages=dict(boule="0.5.0", harmonica="0.7.0", numpy="2.2.6", scipy="1.15.2")))
    job, batch = str(uuid4()), str(uuid4())
    with closing(wal(path)) as db:
        reserved = reserve_physical_job_transaction(db, files, owner_id=values["owner_id"],
            project_id=values["project_id"], dataset_id=values["root_dataset_id"], job_id=job, batch_id=batch,
            method_id=CORRECTION, parameters=dict(target="gravity_disturbance", uncertainty_model="independent_first_order"),
            approved_manifest=manifest, approved_manifests={digest(manifest):manifest}, admission_receipt_sha256="e"*64,
            quota_bytes=1024*M, created_us=10, created_at="2026-10-08 01:02:00",
            profile_records=None, approved_installations=None)
        db.execute("UPDATE processing_jobs SET state='running' WHERE id=?", (job,))
        db.commit()
    # Transport-only fixture. Publication independently verifies the complete science.
    science = {"authored": "structural fixture"}
    sci_bytes = canonical(science, scientific=True)
    child = canonical(dict(dataset_id=reserved["child_dataset_id"], payload=science))
    result = canonical(dict(job_id=job, output_dataset_sha256=byte_sha(child), scientific_result=science))
    completion = canonical(dict(schema="geophysics.physical-child-completion/v1", scientific_verdict="passed", job_id=job, method_id=CORRECTION,
        scientific_request_sha256=reserved["request"]["scientific_request_sha256"],
        scientific_result_sha256=digest(science, scientific=True), output_bytes=len(sci_bytes),
        output_sha256=byte_sha(sci_bytes)))
    stage = files.root / ".job-staging" / job
    stage.mkdir()
    for leaf, body in {"input.json":reserved["input_bytes"], "request.json":canonical(reserved["request"]),
        "scientific.json":sci_bytes, "complete.json":completion, "stdout.txt":b"", "stderr.txt":b"",
        "dataset.json":child, "result.json":result}.items():
        (stage/leaf).write_bytes(body)
    if damage == "extra": (stage/"extra").write_bytes(b"unexpected")
    if damage == "request": (stage/"request.json").write_bytes(b"{}")
    if damage == "completion": (stage/"complete.json").write_bytes(b"{}")
    with closing(wal(path)) as db:
        args = dict(owner_id=values["owner_id"], project_id=values["project_id"], job_id=job, batch_id=batch, sealed_us=20)
        if damage:
            with pytest.raises((ValueError, KeyError)):
                seal_physical_job_transaction(db, files, **args)
            assert db.execute("SELECT state FROM physical_custody_batches WHERE batch_id=?", (batch,)).fetchone() == ("reserved",)
        else:
            inv = seal_physical_job_transaction(db, files, **args)
            assert len(inv["initial_files"]) == 8
            assert db.execute("SELECT state FROM physical_custody_batches WHERE batch_id=?", (batch,)).fetchone() == ("sealed",)
            assert db.execute("SELECT count(*) FROM physical_dataset_productions").fetchone() == (0,)
