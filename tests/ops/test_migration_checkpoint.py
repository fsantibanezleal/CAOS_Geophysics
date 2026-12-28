"""Qualification checkpoint failures and SQLite WAL receipt coverage."""

from contextlib import closing
from pathlib import Path
import sqlite3
import sys
import time

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import qualify_isolated_api as qualifier  # noqa: E402


def test_snapshot_includes_committed_wal_and_removes_only_its_file(tmp_path):
    path = tmp_path / 'api.sqlite3'
    evidence = tmp_path / 'evidence'
    evidence.mkdir()
    with closing(sqlite3.connect(path)) as writer:
        writer.execute('PRAGMA journal_mode=WAL')
        writer.execute('PRAGMA wal_autocheckpoint=0')
        writer.execute('CREATE TABLE sample(value TEXT)')
        writer.execute("INSERT INTO sample VALUES ('before')")
        writer.commit()
        main_bytes = path.read_bytes()
        first = qualifier.migration_snapshot_digest(path, evidence, time.monotonic() + 30)
        writer.execute("UPDATE sample SET value='after'")
        writer.commit()
        assert path.read_bytes() == main_bytes
        second = qualifier.migration_snapshot_digest(path, evidence, time.monotonic() + 30)
        assert first != second
    assert not (evidence / 'migration-snapshot.sqlite3').exists()


def test_snapshot_preserves_existing_file_and_cleans_up_on_timeout(tmp_path):
    path = tmp_path / 'api.sqlite3'
    with closing(sqlite3.connect(path)) as connection:
        connection.execute('CREATE TABLE sample(value TEXT)')
        connection.commit()
    evidence = tmp_path / 'evidence'
    evidence.mkdir()
    snapshot = evidence / 'migration-snapshot.sqlite3'
    snapshot.write_bytes(b'preserve')
    with pytest.raises(FileExistsError):
        qualifier.migration_snapshot_digest(path, evidence, time.monotonic() + 30)
    assert snapshot.read_bytes() == b'preserve'
    snapshot.unlink()
    with pytest.raises(ValueError, match='budget'):
        qualifier.migration_snapshot_digest(path, evidence, time.monotonic() - 1)
    assert not snapshot.exists()


@pytest.mark.parametrize(('fault', 'code'), [
    ('execution', 'migration_execution_failed'),
    ('validation', 'migration_database_validation_failed'),
    ('digest', 'migration_snapshot_digest_failed'),
])
def test_checkpoint_records_fixed_codes_without_exception_text(tmp_path, monkeypatch, fault, code):
    def fail():
        raise ValueError('private credential or child output')

    class Runner:
        def __init__(self, *_args):
            self.steps = [{'name': 'candidate-migration', 'passed': fault != 'execution'}]

        def run(self, *_args):
            if fault == 'execution':
                fail()

    monkeypatch.setattr(qualifier, 'BootstrapRunner', Runner)
    monkeypatch.setattr(qualifier, 'existing_database', lambda *a, **k: fail() if fault == 'validation' else {})
    monkeypatch.setattr(qualifier, 'migration_snapshot_digest', lambda *a: fail() if fault == 'digest' else 'a' * 64)
    record = {}
    with pytest.raises(qualifier.QualificationStageError) as error:
        qualifier.migration_checkpoint(tmp_path, tmp_path, (1, 2), tmp_path, time.monotonic() + 30,
                                       {'migration_compatibility': {}}, record)
    assert str(error.value) == code
    assert record['migration_steps'][0]['name'] == 'candidate-migration'
