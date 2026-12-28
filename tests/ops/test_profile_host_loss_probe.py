import importlib.util
from pathlib import Path

import pytest


@pytest.fixture
def probe():
    path = Path(__file__).resolve().parents[2] / 'scripts/qualify_profile_host_loss.py'
    spec = importlib.util.spec_from_file_location('profile_loss_probe', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_only_canonical_job_identity_is_accepted(probe):
    job = '2bb77db2-0665-4940-9971-4b97e4622583'
    assert probe.valid_id(job)
    for value in (None, '', job.upper(), '../' + job, 'not-a-uuid'):
        assert not probe.valid_id(value)


def test_intervention_rejects_unknown_targets_before_host_access(probe):
    with pytest.raises(ValueError):
        probe.intervene('not-a-uuid', 'guardian')
    with pytest.raises(ValueError):
        probe.intervene('2bb77db2-0665-4940-9971-4b97e4622583', 'arbitrary')
    with pytest.raises(ValueError):
        probe.process_identity(1, '2bb77db2-0665-4940-9971-4b97e4622583')
