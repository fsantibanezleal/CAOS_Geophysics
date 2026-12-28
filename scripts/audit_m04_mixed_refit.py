"""Independently check the selected M04 refit using development rows only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from time import monotonic

for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'data-pipeline'))
import numpy as np
import magnetic_calibration as calibration
import magnetic_inverse
from magnetic_candidate_matrix import _canonical, _hash, _receipt_with_hash
from magnetic_final_refit import _receipt_hash
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_fold_score import model_q_sha256
from magnetic_likelihood import GaussianWhitener
from magnetic_mixed_matrix import _directory, _identity
from magnetic_mixed_replay import _project
from magnetic_optimizer_adapter import MagneticRegularizer
from magnetic_survey import plan_geometry
from magnetic_survey_json import parse_request


def audit(raw, directory):
    directory = _directory(directory)
    identity = _identity(raw, directory)
    matrix = json.loads((directory/'matrix.json').read_bytes())
    replay = json.loads((directory/'independent-replay.json').read_bytes())
    selected = next(c for c in matrix['candidates'] if c['id'] == matrix['selected'])
    if selected['penalty'] != 'l2':
        raise ValueError('this independent audit supports the selected L2 refit only')
    receipt = json.loads((directory/f"final-refit-{selected['id']}.json").read_bytes())
    if (matrix['identity'] != identity or receipt['receipt_sha256'] != _receipt_hash(receipt)
        or replay['receipt_sha256'] != _receipt_hash(replay)
        or receipt['matrix_sha256'] != _hash((directory/'matrix.json').read_bytes())
        or receipt['replay_sha256'] != _hash((directory/'independent-replay.json').read_bytes())
        or receipt['selected'] != replay['selected'] or receipt['selected'] != selected['id']
        or receipt['status'] != 'converged' or receipt['outer_evaluation_performed'] is not False
        or receipt['freeze_source_sha256'] != _hash((Path(__file__).resolve().parents[1]/'data-pipeline/magnetic_mixed_freeze.py').read_bytes())):
        raise ValueError('refit provenance mismatch')
    handle = parse_request(raw)
    plan = plan_geometry(handle)
    rows = tuple(plan['final_refit_rows']['data'])
    if list(rows) != receipt['fit_rows'] or set(rows).intersection(plan['partition']['outer_rows']['data']):
        raise ValueError('refit partition mismatch')
    q = np.asarray(receipt['model_q'], dtype=np.float64)
    if model_q_sha256(q) != receipt['model_sha256']:
        raise ValueError('refit model mismatch')
    meta = handle.metadata()
    vector = lambda k: np.asarray(meta['prior'][k]['data'], dtype=np.float64)
    lower, upper, start, reference = (vector(k)/.01 for k in ('lower_si', 'upper_si', 'start_si', 'reference_si'))
    if q.shape != lower.shape or np.any(q < lower) or np.any(q > upper):
        raise ValueError('refit bounds mismatch')
    op = magnetic_inverse.build_operator(raw, rows, deadline=monotonic()+120.)
    doc, observed, noise = read_selected_likelihood(handle, rows, plan['identity']['seal_sha256'])
    whitener = GaussianWhitener(doc['noise']['kind'], noise, np.arange(len(rows), dtype=np.int64))
    reg = MagneticRegularizer(calibration._mesh(meta), reference, vector('lengths_m')).source

    def gradient(x):
        state = op.evaluate(x)
        residual = whitener.whiten(state['prediction_nT'] - observed.reshape(-1))
        return (2.*whitener.whiten(state['jacobian_nT_per_q']).T @ residual
                + float(selected['beta'])*reg.evaluate(x)['independent_gradient_q'])

    kkt = _project(q, gradient(q), lower, upper) / max(1., float(np.linalg.norm(gradient(start), np.inf)))
    if not np.isfinite(kkt) or kkt > 1e-8:
        raise ValueError('refit independent KKT failed')
    return dict(schema='m04-mixed-refit-audit-1', refit_sha256=_hash((directory/f"final-refit-{selected['id']}.json").read_bytes()),
                audit_source_sha256=_hash(Path(__file__).read_bytes()), model_sha256=receipt['model_sha256'],
                normalized_kkt=kkt, limit=1e-8, outer_evaluation_performed=False, method_accepted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--request', type=Path, required=True)
    parser.add_argument('--request-sha256', required=True)
    parser.add_argument('--directory', type=Path, required=True)
    args = parser.parse_args()
    with args.request.open('rb') as stream:
        raw = stream.read(16*1024**2 + 1)
    if len(raw) > 16*1024**2 or hashlib.sha256(raw).hexdigest() != args.request_sha256:
        parser.error('request identity or size mismatch')
    output = _directory(args.directory)/'independent-refit-audit.json'
    if output.exists():
        parser.error('audit receipt already exists')
    result = _receipt_with_hash(audit(raw, args.directory))
    with output.open('xb') as stream:
        stream.write(_canonical(result) + b'\n')
    print('refit KKT', result['normalized_kkt'], 'receipt', result['receipt_sha256'])


if __name__ == '__main__':
    main()
