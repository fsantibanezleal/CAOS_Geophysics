"""Verify exact result exports dispatch to the matching custody verifier."""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_survey_bundle as bundle  # noqa: E402
import magnetic_newton_freeze as newton  # noqa: E402
import magnetic_newton_outer as outer  # noqa: E402
import magnetic_exact_freeze as legacy  # noqa: E402


def test_newton_schema_uses_newton_verifiers_only(tmp_path, monkeypatch):
    import magnetic_final_refit
    monkeypatch.setattr(magnetic_final_refit, 'local_data_root', lambda: tmp_path)
    path = tmp_path/'freeze.json'
    path.write_text(json.dumps({'schema': newton.SCHEMA}))
    monkeypatch.setattr(newton, 'verify_matrix', lambda *args: ('matrix', 'selected', 'plan'))
    monkeypatch.setattr(newton, 'verify_exact_freeze', lambda *args: 'frozen')
    monkeypatch.setattr(outer, 'verify', lambda *args: 'outer')
    monkeypatch.setattr(legacy, 'verify_matrix', lambda *args: pytest.fail('wrong solver'))
    assert bundle._verified_exact_receipts(b'request', tmp_path, path) == (
        'matrix', 'selected', 'plan', 'frozen', 'outer')


def test_unknown_schema_is_refused(tmp_path, monkeypatch):
    import magnetic_final_refit
    monkeypatch.setattr(magnetic_final_refit, 'local_data_root', lambda: tmp_path)
    path = tmp_path/'freeze.json'
    path.write_text('{"schema":"unknown"}')
    with pytest.raises(ValueError, match='Unsupported exact-total'):
        bundle._verified_exact_receipts(b'request', tmp_path, path)
