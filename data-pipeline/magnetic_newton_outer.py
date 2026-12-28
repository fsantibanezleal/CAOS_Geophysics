"""One-time outer evaluation of a verified Newton exact-total freeze.

Shares the exact-total consumption ledger with the earlier solver. A different
solver or matrix cannot reopen the same request's sealed observations.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import time

import numpy as np

import magnetic_newton_freeze as freeze
import magnetic_final_refit as storage
import magnetic_inverse
from magnetic_outer_evaluation import _metric
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_survey import plan_geometry
from magnetic_survey_json import parse_request
from sources import local_data_root


def _paths(raw):
    key = storage._hash(raw)
    root = local_data_root() / 'research-runs' / 'm04-exact-outer'
    return (storage._safe_data_path(root / (key + '.intent.json'), must_exist=False),
            storage._safe_data_path(root / (key + '.result.json'), must_exist=False))


def _identity(raw, directory, freeze_path, frozen):
    return dict(request_sha256=storage._hash(raw),
                matrix_sha256=storage._hash((directory / 'matrix.json').read_bytes()),
                freeze_sha256=storage._hash(freeze_path.read_bytes()),
                model_sha256=frozen['frozen_model_sha256'],
                runner_sha256=storage._hash(Path(__file__).read_bytes()))


def verify(raw, directory, freeze_path):
    """Check custody and identity without accessing or rescoring outer values."""
    frozen = freeze.verify_exact_freeze(raw, directory, freeze_path)
    intent_path, result_path = _paths(raw)
    records = []
    for path in (intent_path, result_path):
        if path.is_symlink() or not path.is_file():
            raise ValueError('missing Newton outer custody')
        record = json.loads(path.read_bytes())
        if record.get('receipt_sha256') != storage._receipt_hash(record):
            raise ValueError('Newton outer receipt integrity')
        records.append(record)
    intent, result = records
    identity = _identity(raw, directory, freeze_path, frozen)
    if (intent.get('schema') != 'magnetic-newton-outer-intent-1'
            or intent.get('status') != 'started' or intent.get('identity') != identity
            or result.get('schema') != 'magnetic-newton-outer-result-1'
            or result.get('status') != 'complete' or result.get('identity') != identity
            or result.get('intent_sha256') != intent['receipt_sha256']
            or any(result.get(k) is not False for k in
                   ('method_accepted', 'online_admitted', 'field_validation'))):
        raise ValueError('Newton outer receipt identity mismatch')
    plan = plan_geometry(parse_request(raw))
    for role in ('development', 'outer'):
        metric = result['metrics'][role]
        count = len(plan['partition'][role + '_rows']['data'])
        if (type(metric.get('n_rows')) is not int or metric['n_rows'] != count or count <= 0
                or type(metric.get('n_components')) is not int or metric['n_components'] != count
                or any(not np.isfinite(metric[k]) or metric[k] < 0 for k in
                       ('phi_d', 'rms_nT', 'normalized_rms'))):
            raise ValueError('invalid Newton outer metric')
        if not np.isclose(metric['normalized_rms']**2 * count, metric['phi_d'], rtol=3e-12, atol=1e-12):
            raise ValueError('inconsistent Newton outer metric')
    return result


def evaluate(raw, directory, freeze_path):
    """Consume sealed observations exactly once after verifying the frozen model."""
    frozen = freeze.verify_exact_freeze(raw, directory, freeze_path)
    handle = parse_request(raw)
    if handle.metadata()['processing']['quantity'] != 'exact_total_anomaly_nT':
        raise ValueError('exact-total quantity required')
    plan = plan_geometry(handle)
    development = tuple(plan['partition']['development_rows']['data'])
    outer = tuple(plan['partition']['outer_rows']['data'])
    if not development or not outer or set(outer).intersection(development):
        raise ValueError('disjoint sealed outer partition required')
    intent_path, result_path = _paths(raw)
    intent_path.parent.mkdir(parents=True, exist_ok=True)
    if result_path.exists() or result_path.is_symlink():
        raise FileExistsError('exact-total outer evaluation already consumed')
    identity = _identity(raw, directory, freeze_path, frozen)
    intent = storage._write_once(intent_path, dict(schema='magnetic-newton-outer-intent-1',
        status='started', identity=identity, captured_at_utc=datetime.now(timezone.utc).isoformat()))
    common = dict(schema='magnetic-newton-outer-result-1', identity=identity,
                  intent_sha256=intent['receipt_sha256'], method_accepted=False,
                  online_admitted=False, field_validation=False)
    try:
        q = np.asarray(frozen['fit']['solver']['q'], dtype=np.float64)
        metrics = {}
        for role, rows in (('development', development), ('outer', outer)):
            operator = magnetic_inverse.build_operator(raw, rows, deadline=time.monotonic()+120.)
            if operator.quantity != 'exact_total_anomaly_nT' or operator.parameters != q.size:
                raise ValueError('frozen exact-total geometry mismatch')
            prediction = operator.evaluate(q)['prediction_nT']
            doc, observed, noise = read_selected_likelihood(handle, rows, plan['identity']['seal_sha256'])
            metrics[role] = _metric(doc, observed, prediction, noise, doc['noise']['kind'], 1)
        body = common | dict(status='complete', metrics=metrics)
    except (ValueError, ArithmeticError, RuntimeError, OSError) as error:
        body = common | dict(status='failed', reason=type(error).__name__ + ': ' + str(error)[:256])
    return storage._write_once(result_path, body)
