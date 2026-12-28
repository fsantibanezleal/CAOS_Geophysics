"""Resumable frozen development grid with stable Newton and bounded sparse mixing."""
import json
import os
from pathlib import Path
import platform
import subprocess

import magnetic_exact_calibration as calibration
import magnetic_mixed_calibration as mixed
from magnetic_candidate_matrix import (BETAS, FOLDS, CELL_SCHEMA, _canonical, _hash, _jsonable,
    _receipt_with_hash, _validate_existing, _fold_metric, _score_fit, _summarize_fit,
    candidate_id, aggregate_candidates)
from magnetic_newton_matrix import _adapt
from magnetic_survey import plan_geometry
from magnetic_survey_json import parse_request, digest
from sources import local_data_root

SCHEMA = 'magnetic-m04-mixed-development-matrix-1'


def identity_for(raw):
    plan = plan_geometry(parse_request(raw))
    if not plan['eligibility']['local_processing'] or parse_request(raw).metadata()['processing']['quantity'] != 'exact_total_anomaly_nT':
        raise ValueError('eligible exact-total survey required')
    root = Path(__file__).resolve().parents[1]
    names = ('magnetic_mixed_matrix.py', 'magnetic_mixed_calibration.py', 'magnetic_stable_newton.py',
             'magnetic_exact_calibration.py', 'magnetic_bounded_newton.py', 'magnetic_exact_newton.py',
             'magnetic_nonlinear_objective.py', 'magnetic_candidate_matrix.py', 'magnetic_fold_score.py',
             'magnetic_newton_matrix.py')
    sources = calibration.calibration._source_inventory(raw, plan['identity']['seal_sha256'])
    sources.update({name: _hash((root/'data-pipeline'/name).read_bytes()) for name in names})
    pin = root/'docs/design/features/m04-survey-inversion/exact-newton-pins.json'
    sources[pin.name] = _hash(pin.read_bytes())
    return dict(product_commit=subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'],
                check=True, capture_output=True, text=True).stdout.strip(),
                request_sha256=_hash(raw), geometry_seal_sha256=plan['identity']['seal_sha256'],
                partition_sha256=plan['partition']['sha256'], sources=sources, wall_seconds=120.)


def _directory(directory):
    root = local_data_root().resolve()
    path = Path(directory).resolve()
    if not Path(directory).is_absolute() or root not in path.parents:
        raise ValueError('absolute external data-root directory required')
    return path


def _identity(raw, directory):
    identity = identity_for(raw)
    existing = sorted(directory.glob('beta-*-fold-*.json')) if directory.exists() else []
    if existing:
        from magnetic_final_refit import _is_ancestor
        anchor = json.loads(existing[0].read_bytes())['identity']['product_commit']
        if not _is_ancestor(anchor, identity['product_commit']):
            raise ValueError('matrix source anchor is not an ancestor')
        identity['product_commit'] = anchor
        _validate_existing(existing[0], identity)
    return identity


def _sparse_fit(result, q, rows):
    last = result['history'][-1] if result['history'] else None
    kkt = (last['projected_gradient_inf'] / max(1., last['gradient_limit']/1e-7)
           if last else None)
    return dict(schema='magnetic-mixed-sparse-fold-1', status=result['status'], reason=result['reason'],
                fit_rows=rows, model_q=q, normalized_projected_kkt_inf=kkt,
                normalized_projected_gradient_inf=kkt, source_inventory=result['source_inventory'],
                source_inventory_sha256=digest(result['source_inventory']), stages=result['stages'],
                history=result['history'], claims=dict(method_accepted=False, outer_evaluation_performed=False))


def run(raw, directory, *, only=None, aggregate=False):
    directory = _directory(directory)
    if only is not None and (type(only) is not tuple or len(only) != 2 or
            type(only[0]) is not int or only[0] not in range(len(BETAS)) or
            type(only[1]) is not int or only[1] not in FOLDS):
        raise ValueError('one frozen beta index and fold required')
    identity = _identity(raw, directory)
    handle = parse_request(raw)
    directory.mkdir(parents=True, exist_ok=True)
    rows = []
    for index, beta in enumerate(BETAS):
        for fold in FOLDS:
            if only is not None and (index, fold) != only:
                continue
            path = directory / f'beta-{index:02d}-fold-{fold}.json'
            if path.exists():
                rows.append(_validate_existing(path, identity)['row'])
                continue
            if aggregate:
                raise ValueError('all frozen cells required for aggregation')
            sparse, q, start = mixed.fit_development(raw, fold, float(beta))
            l2 = _adapt(start)
            sf = (_sparse_fit(sparse, q, start['fit_rows']) if sparse is not None else
                  dict(status='failed', reason='same_fold_l2_failed'))
            candidates = {}
            for key, penalty, fit in (('l2', 'l2', l2), ('sparse', 'sparse_smallness', sf)):
                score = _score_fit(handle, fit, fold)
                candidates[key] = dict(id=candidate_id(float(beta), penalty),
                    metric=_fold_metric(fit, score, fold), fit=_summarize_fit(fit, score))
            row = _jsonable(dict(beta=float(beta), fold=fold, candidates=candidates))
            receipt = _receipt_with_hash(dict(schema=CELL_SCHEMA, complete=True, identity=identity,
                row=row, runtime=dict(python=platform.python_version())))
            temporary = path.with_suffix('.json.part')
            with temporary.open('xb') as stream:
                stream.write(_canonical(receipt) + b'\n')
            os.replace(temporary, path)
            rows.append(row)
            print(f'beta={beta:g} fold={fold} l2={l2["status"]} sparse={sf["status"]}', flush=True)
    if only is not None:
        return None
    candidates, selected = aggregate_candidates(rows)
    matrix = dict(schema=SCHEMA, identity=identity, candidates=candidates, selected=selected,
        cell_receipts=[dict(path=p.name, sha256=_hash(p.read_bytes())) for p in
            (directory/f'beta-{i:02d}-fold-{f}.json' for i in range(len(BETAS)) for f in FOLDS)],
        claims=dict(candidate_matrix_complete=True, final_refit_performed=False,
                    outer_evaluation_performed=False, method_accepted=False))
    path = directory/'matrix.json'
    encoded = _canonical(matrix) + b'\n'
    if path.exists():
        if path.read_bytes() != encoded:
            raise ValueError('existing matrix differs from reconstructed receipts')
    else:
        with path.open('xb') as stream:
            stream.write(encoded)
    return matrix
