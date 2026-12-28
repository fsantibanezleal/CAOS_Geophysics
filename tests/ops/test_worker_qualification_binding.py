from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import verify_worker_qualification as worker  # noqa: E402


def example():
    hashes = {name: 'a' * 64 for name in worker.CODE}
    manifest = {'source_revision': 'b' * 40, 'source': {k: {'sha256': v} for k, v in hashes.items()}}
    receipt = {'schema': 'geophysics.worker-controls/v1', 'source_revision': 'b' * 40,
               'code_sha256': hashes, 'fixture_sha256': worker.FIXTURE_SHA256, 'effective_uid': 1001,
               'method_id': 'mt.edi-full-tensor-qc/v1', 'public_listener': False,
               'nominal_result_sha256': 'c' * 64, 'cancelled_child_stopped': True,
               'cancel_code': 'user_cancelled', 'malformed_state': 'failed', 'cross_owner_status': 404,
               'anonymous_read_samples': 2, 'anonymous_read_p95_ms': 25.0,
               'scope': 'isolated_authored_control', 'admission_passed': True}
    return receipt, manifest


def test_worker_receipt_bound_to_candidate():
    receipt, manifest = example()
    worker.validate(receipt, manifest)


@pytest.mark.parametrize(('key', 'value'), [
    ('source_revision', 'd' * 40), ('code_sha256', {}), ('fixture_sha256', 'd' * 64),
    ('effective_uid', 0), ('cancelled_child_stopped', False), ('malformed_state', 'succeeded'),
    ('cross_owner_status', 200), ('anonymous_read_samples', 0),
    ('anonymous_read_p95_ms', float('nan')), ('anonymous_read_p95_ms', 1000),
    ('admission_passed', False), ('public_listener', True),
])
def test_rejects_incomplete_or_changed_worker_receipt(key, value):
    receipt, manifest = example()
    receipt[key] = value
    with pytest.raises(ValueError):
        worker.validate(receipt, manifest)
