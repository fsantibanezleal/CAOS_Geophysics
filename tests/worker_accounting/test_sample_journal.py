import hashlib

import pytest

from scripts.physical_sample_journal import SampleJournal
from tests.worker_accounting.test_protocol import ATTEMPT, TOKEN, LINUX, sample, encoded


def test_exclusive_journal_hash_and_sequence(tmp_path):
    path = tmp_path / 'samples'
    journal = SampleJournal(path, attempt_id=ATTEMPT, object_token=TOKEN, platform=LINUX)
    frame = encoded(sample(LINUX))
    journal.append(frame)
    receipt = journal.seal()
    assert path.read_bytes() == frame + b'\n'
    assert receipt == dict(sha256=hashlib.sha256(frame + b'\n').hexdigest(), record_count=1, byte_count=len(frame)+1)
    with pytest.raises(FileExistsError):
        SampleJournal(path, attempt_id=ATTEMPT, object_token=TOKEN, platform=LINUX)


def test_replay_holds_partial_evidence(tmp_path):
    path = tmp_path / 'samples'
    journal = SampleJournal(path, attempt_id=ATTEMPT, object_token=TOKEN, platform=LINUX)
    frame = encoded(sample(LINUX))
    journal.append(frame)
    with pytest.raises(ValueError, match='identity'):
        journal.append(frame)
    with pytest.raises(ValueError, match='transition'):
        journal.seal()
    journal.close()
    assert path.read_bytes() == frame + b'\n'
