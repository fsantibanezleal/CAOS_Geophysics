"""Development-only final refit after independently replayed M04 selection."""
import json
from pathlib import Path

import magnetic_exact_calibration as calibration
import magnetic_mixed_calibration as mixed
from magnetic_candidate_matrix import _canonical, _hash, _jsonable, _receipt_with_hash
from magnetic_fold_score import model_q_sha256
from magnetic_mixed_matrix import SCHEMA, _directory, _identity, _sparse_fit
from magnetic_survey import plan_geometry
from magnetic_survey_json import parse_request

import numpy as np


def freeze(raw, directory):
    directory = _directory(directory)
    identity = _identity(raw, directory)
    matrix_path = directory/'matrix.json'
    matrix = json.loads(matrix_path.read_bytes())
    replay = json.loads((directory/'independent-replay.json').read_bytes())
    from magnetic_final_refit import _receipt_hash
    from magnetic_mixed_replay import __file__ as replay_file
    if (matrix.get('schema') != SCHEMA or matrix.get('identity') != identity
        or replay.get('schema') != 'm04-mixed-independent-replay-1'
        or replay.get('receipt_sha256') != _receipt_hash(replay)
        or replay.get('matrix_sha256') != _hash(matrix_path.read_bytes())
        or replay.get('replay_source_sha256') != _hash(Path(replay_file).read_bytes())
        or replay.get('outer_evaluation_performed') is not False
        or not replay.get('selected') or replay['selected'] != matrix['selected']):
        raise ValueError('verified independent selection replay required')
    selected = next(c for c in matrix['candidates'] if c['id'] == replay['selected'])
    if selected['status'] != 'complete':
        raise ValueError('selected candidate must have three converged folds')
    output = directory/f"final-refit-{selected['id']}.json"
    if output.exists():
        raise ValueError('refit receipt already exists')
    beta = float(selected['beta'])
    if selected['penalty'] == 'l2':
        initial = calibration._fit(raw, -1, beta)
        solved = initial['solver']
        q = solved['q']
        status, reason = solved['status'], solved['reason']
        evidence = dict(history=solved['history'], source_inventory=initial['source_inventory'])
    elif selected['penalty'] == 'sparse_smallness':
        result, q, initial = mixed.fit_refit(raw, beta)
        if result is None:
            status, reason, q = 'nonconverged', 'same_fold_l2_failed', None
            evidence = dict(source_inventory=initial['source_inventory'])
        else:
            status, reason = result['status'], result['reason']
            evidence = {k: result[k] for k in ('history', 'stages', 'source_inventory', 'allocation_sha256')}
    else:
        raise ValueError('unsupported selected penalty')
    plan = plan_geometry(parse_request(raw))
    rows = plan['final_refit_rows']['data']
    if initial['fit_rows'] != rows or set(rows).intersection(plan['partition']['outer_rows']['data']):
        raise ValueError('refit must use development rows only')
    success = status == 'converged'
    receipt = _receipt_with_hash(_jsonable(dict(schema='m04-mixed-final-refit-1', status=status, reason=reason,
        matrix_sha256=_hash(matrix_path.read_bytes()), replay_sha256=_hash((directory/'independent-replay.json').read_bytes()),
        freeze_source_sha256=_hash(Path(__file__).read_bytes()),
        request_sha256=_hash(raw), selected=selected['id'], fit_rows=rows, evidence=evidence,
        model_q=q, model_sha256=model_q_sha256(np.asarray(q, dtype=np.float64)) if success else None,
        model_frozen_before_outer_evaluation=success, outer_evaluation_performed=False,
        field_validation=False, method_accepted=False)))
    with output.open('xb') as stream:
        stream.write(_canonical(receipt) + b'\n')
    return receipt
