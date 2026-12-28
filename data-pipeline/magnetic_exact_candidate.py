"""Source-pinned diagnostic bridge to the candidate nonlinear M02 solver.

Only development L2 folds are supported. This bridge grants no M02 export,
field acceptance, online execution or release authority.
"""

import hashlib
import importlib.metadata
import inspect
import json
from pathlib import Path
from time import monotonic

import numpy as np

import magnetic_calibration as calibration
import magnetic_inverse
import magnetic_survey
import magnetic_survey_json
import physical_nonlinear_optimizer as optimizer
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_nonlinear_objective import ExactTotalObjective
from magnetic_optimizer_adapter import MagneticRegularizer

ROOT = Path(__file__).resolve().parents[1]
PINS = ROOT / 'docs/design/features/m04-survey-inversion/exact-candidate-pins.json'
SOURCE_NAMES = (
    'magnetic_exact_candidate.py', 'magnetic_calibration.py', 'magnetic_forward.py',
    'magnetic_fit_assembly.py', 'magnetic_inverse.py', 'magnetic_likelihood.py',
    'magnetic_nonlinear_objective.py', 'magnetic_optimizer_adapter.py', 'magnetic_quantity.py',
    'magnetic_regularization.py', 'magnetic_survey.py', 'magnetic_survey_json.py',
    'physical_nonlinear_optimizer.py', 'magnetic_original_optimizer.py',
    'physical_conditioned_optimizer.py', 'physical_original_optimizer.py',
    'physical_original_quadratic.py', 'physical_original_terminal.py',
    'physical_owned_spd.py', 'physical_reduced_optimizer.py',
)


def verify_pins():
    """Verify the tracked candidate source and installed runtime before solving."""
    raw = PINS.read_bytes()
    pins = json.loads(raw)
    if (set(pins) != {'schema', 'sources', 'versions', 'vendor'}
            or pins['schema'] != 'm04-exact-candidate-pins-1'
            or set(pins['sources']) != set(SOURCE_NAMES)
            or set(pins['versions']) != {'numpy', 'scipy', 'simpeg', 'discretize', 'choclo', 'geoana'}
            or set(pins['vendor']) != {'simpeg.optimization', 'simpeg.regularization'}):
        raise ValueError('exact_candidate_pin_schema')
    for name in SOURCE_NAMES:
        if hashlib.sha256((ROOT / 'data-pipeline' / name).read_bytes()).hexdigest() != pins['sources'][name]:
            raise ValueError('exact_candidate_source_mismatch:' + name)
    for name, version in pins['versions'].items():
        if importlib.metadata.version(name) != version:
            raise ValueError('exact_candidate_version_mismatch:' + name)
    from simpeg import optimization
    from simpeg.regularization import WeightedLeastSquares
    for name, obj in (('simpeg.optimization', optimization), ('simpeg.regularization', WeightedLeastSquares)):
        if hashlib.sha256(Path(inspect.getfile(obj)).read_bytes()).hexdigest() != pins['vendor'][name]:
            raise ValueError('exact_candidate_vendor_mismatch:' + name)
    return hashlib.sha256(raw).hexdigest(), pins


def fit_exact_candidate(raw, fold, beta, *, wall_seconds=120.):
    """Fit one sealed development fold with the pinned nonlinear candidate."""
    if (type(raw) is not bytes or type(fold) is not int or fold not in (0, 1, 2)
            or type(beta) is not float or beta not in (0.0001, .001, .01, .1, 1., 10., 100., 1000.)
            or type(wall_seconds) not in (int, float) or not 0 < wall_seconds <= 120):
        raise ValueError('exact_candidate_development_contract')
    deadline = float(monotonic() + wall_seconds)
    pin_sha, pins = verify_pins()
    handle = magnetic_survey_json.parse_request(raw)
    plan = magnetic_survey.plan_geometry(handle)
    meta = handle.metadata()
    if not plan['eligibility']['local_processing'] or meta['processing']['quantity'] != 'exact_total_anomaly_nT':
        raise ValueError('exact_candidate_eligible_exact_total_required')
    rows = calibration._partition_fit_rows(plan, fold)
    operator = magnetic_inverse.build_operator(raw, rows, deadline=deadline)
    document, observed, noise = read_selected_likelihood(handle, tuple(int(i) for i in rows),
                                                        plan['identity']['seal_sha256'])
    prior = meta['prior']
    def q(name):
        return np.asarray(prior[name]['data'], dtype=np.float64) / .01
    reg = MagneticRegularizer(calibration._mesh(meta), q('reference_si'),
                              np.asarray(prior['lengths_m']['data'], dtype=np.float64))
    inventory = calibration._source_inventory(raw, plan['identity']['seal_sha256'])
    inventory['exact_candidate_pins_sha256'] = pin_sha
    inventory_sha = magnetic_survey_json.digest(inventory)
    allocation = dict(schema='m04-exact-candidate-allocation-1', parameters=operator.parameters,
                      fit_rows=len(rows), source_rows=len(meta['geometry']['usable']['data']),
                      limit_bytes=calibration.RESOURCE_LIMIT_BYTES, wall_seconds=float(wall_seconds), steps=250)
    allocation_sha = magnetic_survey_json.digest(allocation)
    objective = ExactTotalObjective(operator, reg, observed.reshape(-1),
        {'kind': document['noise']['kind'], 'values': noise}, beta, inventory_sha, allocation_sha)
    binding = optimizer.NonlinearBinding('physical_nonlinear_optimizer.solve_bounded_nonlinear',
        pins['sources']['physical_nonlinear_optimizer.py'], pins['vendor']['simpeg.optimization'],
        inventory_sha, optimizer.RUNTIME_EPOCH, optimizer.POLICY)
    budget = optimizer.NonlinearBudget(deadline, 250, calibration.RESOURCE_LIMIT_BYTES,
                                        calibration.RESOURCE_LIMIT_BYTES, allocation_sha)
    solved = optimizer.solve_bounded_nonlinear(objective, q('lower_si'), q('upper_si'), q('start_si'),
                                               budget=budget, binding=binding)
    return dict(schema='m04-exact-candidate-fold-1', fold=fold, beta=beta, fit_rows=rows,
                source_inventory=inventory, allocation=allocation, objective_sha256=objective.sha256,
                solver=solved, method_accepted=False, outer_evaluation_performed=False)
