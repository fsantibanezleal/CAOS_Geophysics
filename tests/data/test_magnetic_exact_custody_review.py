"""Independent small controls for exact bundle replay and receipt custody."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_survey_bundle as bundle  # noqa: E402
import magnetic_exact_outer as legacy  # noqa: E402
import magnetic_final_refit as storage  # noqa: E402
from magnetic_outer_evaluation import _metric  # noqa: E402


@pytest.mark.parametrize('kind', ['diagonal_sd', 'full_covariance'])
def test_exact_export_replays_principal_noise_and_rejects_altered_metrics(kind):
    usable = (1, 3, 5, 8)
    plan = {'partition': {'development_rows': {'data': [1, 5]},
                          'outer_rows': {'data': [3, 8]}}}
    observed = np.array([1., 2., 3., 4.])
    predicted = np.array([0., 1., 1., 1.])
    noise = (np.array([[1.], [2.], [3.], [4.]]) if kind == 'diagonal_sd'
             else np.diag([1., 4., 9., 16.]) + np.full((4, 4), .1))
    doc = {'noise': {'kind': kind, 'cross_partition_dependence': 'declared_absent'}}
    metrics = {}
    for role, indices in [('development', [0, 2]), ('outer', [1, 3])]:
        subset = noise[indices] if kind == 'diagonal_sd' else noise[np.ix_(indices, indices)]
        metrics[role] = _metric(doc, observed[indices], predicted[indices], subset, kind, 1)
    bundle._replay_exact_bundle_metrics(plan, usable, observed, predicted, noise, doc, metrics)
    metrics['outer']['rms_nT'] += .1
    with pytest.raises(ValueError, match='metrics differ'):
        bundle._replay_exact_bundle_metrics(plan, usable, observed, predicted, noise, doc, metrics)


def test_legacy_receipt_rejects_wrong_intent_and_partition_counts(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'local_data_root', lambda: tmp_path)
    monkeypatch.setattr(legacy, 'local_data_root', lambda: tmp_path)
    monkeypatch.setattr(legacy.freeze, 'verify_exact_freeze', lambda *a: {
        'identity': {'matrix_sha256': 'm'}, 'frozen_model_sha256': 'q'})
    monkeypatch.setattr(legacy, 'parse_request', lambda raw: None)
    monkeypatch.setattr(legacy, 'plan_geometry', lambda _: {'partition': {
        'development_rows': {'data': [0, 1]}, 'outer_rows': {'data': [2]}}})
    raw = b'control'
    root = tmp_path/'research-runs'/'m04-exact-outer'
    root.mkdir(parents=True)
    freeze = tmp_path/'freeze'
    freeze.write_bytes(b'freeze')
    key = storage._hash(raw)
    identity = dict(request_sha256=key, matrix_sha256='m', model_sha256='q',
                    freeze_sha256=storage._hash(b'freeze'))
    intent = storage._write_once(root/(key+'.intent.json'), dict(
        schema='magnetic-exact-outer-intent-1', status='started', identity=identity))
    metrics = {role: dict(n_rows=n, n_components=n, phi_d=float(n),
                         normalized_rms=1., rms_nT=1.)
               for role, n in [('development', 2), ('outer', 1)]}
    body = dict(schema='magnetic-exact-outer-result-1', status='complete', identity=identity,
                intent_sha256=intent['receipt_sha256'], metrics=metrics,
                method_accepted=False, online_admitted=False, field_validation=False)
    path = root/(key+'.result.json')
    storage._write_once(path, body)
    legacy.verify_exact_outer(raw, tmp_path, freeze)
    import json
    for change in ('intent', 'count'):
        modified = dict(body)
        if change == 'intent':
            modified['intent_sha256'] = 'wrong'
        else:
            modified['metrics'] = dict(metrics, outer=dict(metrics['outer'], n_rows=2))
        modified['receipt_sha256'] = storage._receipt_hash(modified)
        path.write_text(json.dumps(modified))
        with pytest.raises(ValueError):
            legacy.verify_exact_outer(raw, tmp_path, freeze)
