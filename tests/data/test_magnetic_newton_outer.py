"""Focused custody controls for the Newton frozen-model outer handoff."""
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_newton_outer as outer  # noqa: E402


def setup(monkeypatch, tmp_path, fail=False):
    monkeypatch.setattr(outer.storage, 'local_data_root', lambda: tmp_path)
    monkeypatch.setattr(outer, 'local_data_root', lambda: tmp_path)
    directory = tmp_path/'matrix'
    directory.mkdir()
    (directory/'matrix.json').write_bytes(b'matrix')
    path = directory/'final-refit-test.json'
    path.write_bytes(b'freeze')
    frozen = {'fit': {'solver': {'q': [0.1]}}, 'frozen_model_sha256': 'a'*64}
    monkeypatch.setattr(outer.freeze, 'verify_exact_freeze', lambda *args: frozen)
    handle = SimpleNamespace(metadata=lambda: {'processing': {'quantity': 'exact_total_anomaly_nT'}})
    monkeypatch.setattr(outer, 'parse_request', lambda raw: handle)
    monkeypatch.setattr(outer, 'plan_geometry', lambda h: {
        'identity': {'seal_sha256': 'b'*64},
        'partition': {'development_rows': {'data': [0, 1]}, 'outer_rows': {'data': [2]}}})
    calls = []

    def likelihood(h, rows, seal):
        calls.append(rows)
        if fail:
            raise ValueError('controlled failure')
        return {'noise': {'kind': 'diagonal_sd', 'cross_partition_dependence': 'declared_absent'}}, \
            np.ones(len(rows)), np.ones((len(rows), 1))

    monkeypatch.setattr(outer, 'read_selected_likelihood', likelihood)
    operator = SimpleNamespace(quantity='exact_total_anomaly_nT', parameters=1,
                               evaluate=lambda q: {'prediction_nT': np.zeros(1)})

    def build(raw, rows, **kwargs):
        return SimpleNamespace(quantity=operator.quantity, parameters=1,
                               evaluate=lambda q: {'prediction_nT': np.zeros(len(rows))})

    monkeypatch.setattr(outer.magnetic_inverse, 'build_operator', build)
    return directory, path, calls


def test_newton_outer_is_consumed_once_and_verification_does_not_rescore(monkeypatch, tmp_path):
    directory, path, calls = setup(monkeypatch, tmp_path)
    result = outer.evaluate(b'request', directory, path)
    assert result['status'] == 'complete'
    assert result['metrics']['outer']['rms_nT'] == pytest.approx(1.)
    assert calls == [(0, 1), (2,)]
    assert outer.verify(b'request', directory, path) == result
    with pytest.raises(FileExistsError):
        outer.evaluate(b'request', directory, path)
    assert calls == [(0, 1), (2,)]
    (directory/'matrix.json').write_bytes(b'changed')
    with pytest.raises(ValueError, match='identity'):
        outer.verify(b'request', directory, path)


def test_failed_outer_still_consumes_request(monkeypatch, tmp_path):
    directory, path, _ = setup(monkeypatch, tmp_path, fail=True)
    assert outer.evaluate(b'request', directory, path)['status'] == 'failed'
    with pytest.raises(FileExistsError):
        outer.evaluate(b'request', directory, path)
    with pytest.raises(ValueError, match='identity'):
        outer.verify(b'request', directory, path)
