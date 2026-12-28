"""Independent development-score and terminal-gradient replay of a completed grid."""
import json
import math
from pathlib import Path
from time import monotonic

import numpy as np

import magnetic_calibration as calibration
import magnetic_inverse
import magnetic_regularization as regularization
from magnetic_candidate_matrix import (BETAS, FOLDS, _hash, _validate_existing,
    aggregate_candidates, candidate_id)
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_fold_score import model_q_sha256, score_magnetic_validation_fold
from magnetic_likelihood import GaussianWhitener
from magnetic_optimizer_adapter import MagneticRegularizer
from magnetic_survey import plan_geometry
from magnetic_survey_json import parse_request
from magnetic_mixed_matrix import SCHEMA, _directory, _identity


def _close(actual, expected):
    if isinstance(actual, dict) and isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(_close(actual[k], expected[k]) for k in actual)
    if type(actual) is float and type(expected) in (float, int):
        return math.isclose(actual, expected, rel_tol=1e-11, abs_tol=1e-12)
    return actual == expected


def _project(q, gradient, lower, upper):
    g = gradient.copy()
    g[q == lower] = np.minimum(g[q == lower], 0.)
    g[q == upper] = np.maximum(g[q == upper], 0.)
    return float(np.linalg.norm(g, np.inf))


def replay(raw, directory):
    directory = _directory(directory)
    identity = _identity(raw, directory)
    matrix_path = directory/'matrix.json'
    matrix = json.loads(matrix_path.read_bytes())
    if matrix.get('schema') != SCHEMA or matrix.get('identity') != identity:
        raise ValueError('matrix identity mismatch')
    handle = parse_request(raw)
    plan = plan_geometry(handle)
    meta = handle.metadata()
    prior = meta['prior']
    vector = lambda key: np.asarray(prior[key]['data'], dtype=np.float64)
    lower, upper, start, reference = (vector(k)/.01 for k in ('lower_si', 'upper_si', 'start_si', 'reference_si'))
    declarations = matrix['cell_receipts']
    if len(declarations) != len(BETAS)*len(FOLDS):
        raise ValueError('incomplete cell list')
    rows, audits = [], []
    for fold in FOLDS:
        fit_rows = calibration._partition_fit_rows(plan, fold)
        if set(fit_rows).intersection(plan['partition']['outer_rows']['data']):
            raise ValueError('outer overlap')
        operator = magnetic_inverse.build_operator(raw, fit_rows, deadline=monotonic()+120.)
        doc, observed, noise = read_selected_likelihood(handle, fit_rows, plan['identity']['seal_sha256'])
        whitener = GaussianWhitener(doc['noise']['kind'], noise, np.arange(len(fit_rows), dtype=np.int64))
        reg = MagneticRegularizer(calibration._mesh(meta), reference, vector('lengths_m')).source

        def data_gradient(q):
            state = operator.evaluate(q)
            residual = whitener.whiten(state['prediction_nT'] - observed.reshape(-1))
            return 2. * whitener.whiten(state['jacobian_nT_per_q']).T @ residual

        for index, beta in enumerate(BETAS):
            name = f'beta-{index:02d}-fold-{fold}.json'
            declaration = declarations[index*len(FOLDS)+fold]
            path = directory/name
            if declaration != dict(path=name, sha256=_hash(path.read_bytes())) or path.is_symlink():
                raise ValueError('cell file identity mismatch: ' + name)
            row = _validate_existing(path, identity)['row']
            if row['beta'] != beta or row['fold'] != fold:
                raise ValueError('cell coordinates mismatch')
            for key, penalty in (('l2', 'l2'), ('sparse', 'sparse_smallness')):
                candidate = row['candidates'][key]
                fit, metric = candidate['fit'], candidate['metric']
                if candidate['id'] != candidate_id(float(beta), penalty):
                    raise ValueError('candidate mismatch')
                if fit['status'] != 'converged':
                    if metric['status'] != 'failed' or fit['score'] is not None:
                        raise ValueError('failed fit scored')
                    continue
                q = np.asarray(fit['model_q'], dtype=np.float64)
                if (fit['fit_rows'] != list(fit_rows) or model_q_sha256(q) != fit['model_q_sha256']
                    or fit['source_inventory_sha256'] is None):
                    raise ValueError('fit identity mismatch')
                score = score_magnetic_validation_fold(handle, fold, q, model_q_sha256(q))
                if not _close(score, fit['score']) or not _close(metric['phi_d'], score['phi_d']):
                    raise ValueError('development score replay mismatch')
                if key == 'l2':
                    initial_g = data_gradient(start) + beta * reg.evaluate(start)['independent_gradient_q']
                    g = data_gradient(q) + beta * reg.evaluate(q)['independent_gradient_q']
                    residual = _project(q, g, lower, upper) / max(1., float(np.linalg.norm(initial_g, np.inf)))
                    limit = 1e-8
                else:
                    history, stages = fit['history'], fit['stages']
                    if ([s['epsilon_q'] for s in stages] != list(regularization.SPARSE_EPSILON_Q)
                        or any(s['status'] != 'converged' or not 1 <= s['updates'] <= 20 for s in stages)
                        or not all(h['monotonicity_pass'] for h in history)):
                        raise ValueError('sparse stage gate failed')
                    offset = 0
                    for stage in stages:
                        offset += stage['updates']
                        h = history[offset-1]
                        if (h['epsilon_q'] != stage['epsilon_q'] or h['model_relative'] > 1e-5
                            or h['projected_gradient_inf'] > h['gradient_limit']):
                            raise ValueError('sparse terminal gate failed')
                    if offset != len(history):
                        raise ValueError('sparse history length mismatch')
                    last = history[-1]
                    delta = q - reference
                    # Independent derivative of 2 sum(v_i (hypot(delta_i, eps)-eps))
                    # plus the original quadratic smoothness graph.
                    smooth = reg._quadratic - reg._smallness_quadratic
                    g_reg = (2.*reg.volumes/reg.total_volume * delta/np.hypot(delta, last['epsilon_q'])
                             + 2.*(smooth @ delta))
                    residual = _project(q, data_gradient(q) + beta*g_reg, lower, upper)
                    limit = last['gradient_limit']
                    if not math.isclose(residual, last['projected_gradient_inf'], rel_tol=1e-5, abs_tol=1e-10):
                        raise ValueError('sparse gradient replay mismatch')
                if residual > limit:
                    raise ValueError('replayed terminal KKT failed')
                audits.append(dict(beta=float(beta), fold=fold, penalty=penalty, residual=residual, limit=limit))
            rows.append(row)
    candidates, selected = aggregate_candidates(rows)
    if candidates != matrix['candidates'] or selected != matrix['selected']:
        raise ValueError('selection replay mismatch')
    return dict(schema='m04-mixed-independent-replay-1', matrix_sha256=_hash(matrix_path.read_bytes()),
                replay_source_sha256=_hash(Path(__file__).read_bytes()), selected=selected, audits=audits,
                outer_evaluation_performed=False, method_accepted=False)
