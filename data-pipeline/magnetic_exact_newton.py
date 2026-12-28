"""Source-bound M04 development fit with safeguarded exact Newton steps."""
import hashlib
import json
from pathlib import Path
from time import monotonic

import numpy as np

import magnetic_calibration as calibration
import magnetic_exact_candidate as previous
import magnetic_inverse
import magnetic_bounded_newton as newton
import magnetic_survey
import magnetic_survey_json
import physical_nonlinear_optimizer as native
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_nonlinear_objective import ExactTotalObjective
from magnetic_optimizer_adapter import MagneticRegularizer

ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / 'docs/design/features/m04-survey-inversion/exact-newton-pins.json'
SOURCES = ('magnetic_bounded_newton.py', 'magnetic_exact_newton.py')


def verify_pins():
    previous_sha, previous_pins = previous.verify_pins()
    raw = PINS.read_bytes()
    pins = json.loads(raw)
    if (set(pins) != {'schema', 'previous_pins_sha256', 'sources'}
            or pins['schema'] != 'm04-exact-newton-pins-1'
            or pins['previous_pins_sha256'] != previous_sha or set(pins['sources']) != set(SOURCES)):
        raise ValueError('newton_pin_schema')
    for name in SOURCES:
        if hashlib.sha256((ROOT / 'data-pipeline' / name).read_bytes()).hexdigest() != pins['sources'][name]:
            raise ValueError('newton_source_mismatch:' + name)
    return hashlib.sha256(raw).hexdigest(), pins, previous_pins


def fit(raw, fold, beta, *, wall_seconds=120.):
    if (type(raw) is not bytes or type(fold) is not int or fold not in (0, 1, 2)
            or type(beta) is not float or beta not in (0.0001, .001, .01, .1, 1., 10., 100., 1000.)
            or type(wall_seconds) not in (int, float) or not 0 < wall_seconds <= 120):
        raise ValueError('newton_development_contract')
    deadline = float(monotonic() + wall_seconds)
    pin_sha, pins, old_pins = verify_pins()
    handle = magnetic_survey_json.parse_request(raw)
    plan = magnetic_survey.plan_geometry(handle)
    meta = handle.metadata()
    if not plan['eligibility']['local_processing'] or meta['processing']['quantity'] != 'exact_total_anomaly_nT':
        raise ValueError('newton_exact_total_required')
    rows = calibration._partition_fit_rows(plan, fold)
    prior = meta['prior']
    def q(name):
        return np.asarray(prior[name]['data'], dtype=np.float64) / .01
    n, m = len(q('start_si')), len(rows)
    metric_bytes = newton.workspace_bytes(n, m)
    # Conservative additional allowance for forward kernels, copies and solver traces.
    base_bytes = 8 * (24 * len(meta['geometry']['usable']['data']) * n + 256*n + 32*m)
    admitted = metric_bytes + base_bytes
    if admitted > calibration.RESOURCE_LIMIT_BYTES:
        raise ValueError('newton_total_workspace')
    operator = magnetic_inverse.build_operator(raw, rows, deadline=deadline)
    document, observed, noise = read_selected_likelihood(handle, tuple(int(i) for i in rows),
                                                        plan['identity']['seal_sha256'])
    reg = MagneticRegularizer(calibration._mesh(meta), q('reference_si'),
                              np.asarray(prior['lengths_m']['data'], dtype=np.float64))
    inventory = calibration._source_inventory(raw, plan['identity']['seal_sha256'])
    inventory['exact_newton_pins_sha256'] = pin_sha
    inventory_sha = magnetic_survey_json.digest(inventory)
    allocation = dict(schema='m04-exact-newton-allocation-1', parameters=n, fit_rows=m,
        source_rows=len(meta['geometry']['usable']['data']), metric_estimate_bytes=metric_bytes,
        base_estimate_bytes=base_bytes, admitted_bytes=admitted, limit_bytes=calibration.RESOURCE_LIMIT_BYTES,
        wall_seconds=float(wall_seconds), steps=250, policy='safeguarded-exact-newton-bvls-1')
    allocation_sha = magnetic_survey_json.digest(allocation)
    objective = ExactTotalObjective(operator, reg, observed.reshape(-1),
        {'kind': document['noise']['kind'], 'values': noise}, beta, inventory_sha, allocation_sha)
    binding = native.NonlinearBinding('physical_nonlinear_optimizer.solve_bounded_nonlinear',
        old_pins['sources']['physical_nonlinear_optimizer.py'], old_pins['vendor']['simpeg.optimization'],
        inventory_sha, native.RUNTIME_EPOCH, native.POLICY)
    budget = native.NonlinearBudget(deadline, 250, calibration.RESOURCE_LIMIT_BYTES, admitted, allocation_sha)
    lower, upper, start = (q(k) for k in ('lower_si', 'upper_si', 'start_si'))
    # Start may lie entirely on bounds. Audit at a fixed feasible interior point.
    audit = newton.derivative_audit(objective, .5*start + .25*lower + .25*upper, lower, upper)
    audit["location"] = "half-start-half-box-midpoint"
    solved = newton.solve(objective, lower, upper, start, budget, binding)
    if solved['q'] is not None:
        _, g = objective.evaluate(solved['q'], return_g=True)
        _, g0 = objective.evaluate(start, return_g=True)
        terminal_kkt = float(np.linalg.norm(native.feasible_gradient(solved['q'], g, lower, upper), np.inf)
                             / max(1., np.linalg.norm(g0, np.inf)))
        if not np.isclose(terminal_kkt, solved['kkt_normalized'], rtol=1e-12, atol=1e-15):
            raise ValueError('newton_terminal_kkt_mismatch')
        audit['terminal_kkt_recomputed'] = terminal_kkt
    return dict(derivative_audit=audit, schema='m04-exact-newton-fold-1', fold=fold, beta=beta, fit_rows=rows,
        source_inventory=inventory, allocation=allocation, objective_sha256=objective.sha256,
        solver=solved, method_accepted=False, outer_evaluation_performed=False)
