"""Regression for exact-total CLI routing without running an inversion."""
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_local_workflow as workflow  # noqa: E402


def test_newton_resume_verifies_instead_of_rescoring(tmp_path, monkeypatch):
    root = tmp_path/'data'
    matrix = root/'run'/'matrix'
    matrix.mkdir(parents=True)
    (matrix/'matrix.json').write_text('{"selected":"beta-1-l2"}')
    (matrix/'final-refit-beta-1-l2.json').write_text('{"schema":"magnetic-newton-final-refit-freeze-1"}')
    import hashlib
    key = hashlib.sha256(b'request').hexdigest()
    ledger = root/'research-runs'/'m04-exact-outer'
    ledger.mkdir(parents=True)
    (ledger/(key+'.result.json')).write_text('{}')
    handle = SimpleNamespace(metadata=lambda: {'processing': {'quantity': 'exact_total_anomaly_nT'}})
    monkeypatch.setattr('magnetic_survey_json.parse_request', lambda _: handle)
    monkeypatch.setattr('magnetic_survey.plan_geometry', lambda _: {'identity': {}})
    seen = []
    monkeypatch.setattr('magnetic_newton_outer.verify', lambda *args: seen.append('verified'))
    monkeypatch.setattr('magnetic_newton_outer.evaluate', lambda *args: pytest.fail('rescored'))
    # Stop immediately after the custody check, before bundle projection.
    def stage(operation, options):
        if operation == 'verify':
            return {'selected': 'beta-1-l2'}
        raise RuntimeError('projection reached')
    with pytest.raises(RuntimeError, match='projection reached'):
        workflow.run_local(b'request', tmp_path/'request', tmp_path/'original', root/'run', 120., root, stage)
    assert seen == ['verified']
