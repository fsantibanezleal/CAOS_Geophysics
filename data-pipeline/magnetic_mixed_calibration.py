"""M04 bounded sparse calibration with safeguarded Anderson mixing."""
import hashlib
from pathlib import Path
from time import monotonic

import numpy as np

import magnetic_calibration as common
import magnetic_exact_calibration as calibration
import magnetic_exact_newton as pins
import magnetic_regularization
import magnetic_stable_newton as solver
import magnetic_survey
import magnetic_survey_json as codec
import physical_nonlinear_optimizer as native
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_nonlinear_objective import ExactTotalObjective
from magnetic_optimizer_adapter import MagneticRegularizer
import magnetic_inverse

RELAXATION = (1.5, 2.)


def accelerate(objective, frozen, q, candidate, lower, upper, epsilon, beta, deadline, memory):
    """Safeguarded depth-four Anderson mixing of the IRLS fixed-point map."""
    def value(point):
        return (objective.components(point)['phi_d']
                + beta * frozen.source.evaluate_sparse(point, epsilon)['true_fixed_epsilon_psi'])
    memory.append((candidate.copy(), (candidate-q).copy()))
    del memory[:-4]
    best, best_phi, policy = candidate, value(candidate), 'plain'
    direction = candidate - q
    for factor in RELAXATION:
        if monotonic() >= deadline:
            break
        trial = np.clip(q + factor * direction, lower, upper)
        phi = value(trial)
        if np.isfinite(phi) and phi < best_phi:
            best, best_phi, policy = trial, phi, 'relaxed-' + str(factor)
    if len(memory) >= 2 and monotonic() < deadline:
        last_f = memory[-1][1]
        df = np.column_stack([f-last_f for _, f in memory[:-1]])
        coefficients, _, rank, _ = np.linalg.lstsq(df, -last_f, rcond=1e-12)
        weights = np.append(coefficients, 1.-float(np.sum(coefficients)))
        if rank == df.shape[1] and np.isfinite(weights).all() and np.linalg.norm(weights, 1) <= 10.:
            trial = np.clip(sum(w*point for w, (point, _) in zip(weights, memory)), lower, upper)
            phi = value(trial)
            if np.isfinite(phi) and phi < best_phi:
                best, policy = trial, 'anderson'
    return best, policy


def _fit(raw, fold, beta):
    from magnetic_candidate_matrix import BETAS
    if type(fold) is not int or fold not in (-1, 0, 1, 2) or type(beta) is not float or beta not in BETAS:
        raise ValueError('stable_sparse_development_contract')
    pins.verify_pins()
    initial = calibration._fit(raw, fold, beta)
    if initial['solver']['status'] != 'converged':
        return None, None, initial
    deadline = float(monotonic() + 120.)
    handle = codec.parse_request(raw)
    plan = magnetic_survey.plan_geometry(handle)
    if not plan['eligibility']['local_processing'] or handle.metadata()['processing']['quantity'] != 'exact_total_anomaly_nT':
        raise ValueError('exact_total_required')
    rows = common._partition_fit_rows(plan, fold)
    if list(rows) != initial['fit_rows']:
        raise ValueError('same_fold_l2_mismatch')
    meta = handle.metadata()
    n = int(np.count_nonzero(meta['geometry']['mesh']['active']['data']))
    estimate = 8 * (24 * len(meta['geometry']['usable']['data']) * n + 256*n + 32*len(rows)) + solver.workspace_bytes(n, len(rows)) + 8 * 24*n
    if estimate > common.RESOURCE_LIMIT_BYTES:
        raise ValueError('stable_sparse_workspace')
    operator = magnetic_inverse.build_operator(raw, rows, deadline=deadline)
    doc, observed, noise = read_selected_likelihood(handle, tuple(int(i) for i in rows), plan['identity']['seal_sha256'])
    prior = meta['prior']
    vector = lambda key: np.asarray(prior[key]['data'], dtype=np.float64)
    lower, upper, reference = (vector(k) / .01 for k in ('lower_si', 'upper_si', 'reference_si'))
    inventory = dict(initial['source_inventory'])
    for module in (solver,):
        path = Path(module.__file__)
        inventory[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    path = Path(__file__)
    inventory[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    source = codec.digest(inventory)
    allocation = codec.digest(dict(policy='stable-anderson-sparse-1', relaxation=RELAXATION, depth=4, coefficient_l1_cap=10., estimate=estimate,
                                   limit=calibration.calibration.RESOURCE_LIMIT_BYTES, steps=250, wall_seconds=120.))
    binding = native.NonlinearBinding('physical_nonlinear_optimizer.solve_bounded_nonlinear',
        native.SOURCE_SHA256, native.VENDOR_SOURCE_SHA256, source, native.RUNTIME_EPOCH, native.POLICY)
    q = initial['solver']['q'].copy()
    history, stages, reason = [], [], None
    for epsilon in magnetic_regularization.SPARSE_EPSILON_Q:
        stage_start, converged, memory = len(history), False, []
        for update in range(20):
            if monotonic() >= deadline:
                reason = 'wall_cap'
                break
            frozen = MagneticRegularizer(common._mesh(meta), reference, vector('lengths_m'),
                                         'sparse', float(epsilon), q)
            objective = ExactTotalObjective(operator, frozen, observed.reshape(-1),
                dict(kind=doc['noise']['kind'], values=noise), beta, source, allocation)
            g0 = objective.evaluate(q, return_g=True)[1]
            gradient_limit = 1e-7 * max(1., float(np.linalg.norm(g0, np.inf)))
            previous = frozen.source.evaluate_sparse(q, float(epsilon))
            previous_phi = objective.components(q)['phi_d'] + beta * previous['true_fixed_epsilon_psi']
            budget = native.NonlinearBudget(deadline, 250, common.RESOURCE_LIMIT_BYTES,
                                            estimate, allocation)
            solved = solver.solve(objective, lower, upper, q, budget, binding)
            if solved['status'] != 'converged':
                reason = 'inner_' + solved['reason']
                break
            candidate, omega = accelerate(objective, frozen, q, solved['q'], lower, upper,
                                           float(epsilon), beta, deadline, memory)
            refreshed = frozen.source.evaluate_sparse(candidate, float(epsilon))
            _, surrogate_gradient = objective.evaluate(candidate, return_g=True)
            true_gradient = (surrogate_gradient - beta * frozen.evaluate(candidate)['gradient_q']
                             + beta * refreshed['true_gradient_q'])
            gradient = float(np.linalg.norm(native.feasible_gradient(candidate, true_gradient, lower, upper), np.inf))
            phi = objective.components(candidate)['phi_d'] + beta * refreshed['true_fixed_epsilon_psi']
            allowance = 64. * np.finfo(np.float64).eps * max(1., abs(previous_phi), abs(phi))
            relative = float(np.linalg.norm(candidate-q, np.inf) / max(1., np.linalg.norm(candidate, np.inf)))
            history.append(dict(epsilon_q=float(epsilon), update=update+1, true_objective=float(phi),
                previous_true_objective=float(previous_phi), model_relative=relative,
                projected_gradient_inf=gradient, gradient_limit=gradient_limit, inner_iterations=solved['iterations'],
                monotonicity_pass=bool(phi <= previous_phi+allowance), inner_kkt=solved['kkt_normalized'],
                relaxation=omega))
            if not np.isfinite([phi, gradient, relative]).all() or phi > previous_phi+allowance:
                reason = 'true_objective_increased_or_nonfinite'
                break
            q = candidate.copy()
            if relative <= 1e-5 and gradient <= gradient_limit:
                converged = True
                break
        stages.append(dict(epsilon_q=float(epsilon), updates=len(history)-stage_start,
                           status='converged' if converged else 'failed'))
        if not converged:
            reason = reason or 'irls_iteration_cap'
            break
    result = dict(schema='m04-anderson-sparse-calibration-1', request_sha256=hashlib.sha256(raw).hexdigest(),
        geometry_seal_sha256=plan['identity']['seal_sha256'], fold=fold, beta=beta,
        fit_rows_sha256=codec.digest(list(rows)), source_inventory=inventory, allocation_sha256=allocation,
        estimated_bytes=estimate, status='converged' if reason is None else 'nonconverged',
        reason=reason or 'irls_kkt', history=history, stages=stages,
        model_sha256=hashlib.sha256(q.astype('<f8').tobytes()).hexdigest(),
        validation_scored=False, outer_evaluation_performed=False, method_accepted=False)

    return result, q, initial


def fit_development(raw, fold, beta):
    if type(fold) is not int or fold not in (0, 1, 2):
        raise ValueError('development_contract')
    return _fit(raw, fold, beta)


def fit_refit(raw, beta):
    """Fit only the sealed development refit rows after verified selection."""
    return _fit(raw, -1, beta)
