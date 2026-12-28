"""Prospective exact-total synthetic study. No historical survey or truth is read."""
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import hashlib
import importlib.metadata
import json
from pathlib import Path
import struct
import time

import numpy as np

import magnetic_inverse
import magnetic_newton_freeze as freeze
import magnetic_newton_matrix as matrix
import magnetic_exact_newton as pinned
import magnetic_final_refit as storage
from magnetic_fit_assembly import read_selected_likelihood
from magnetic_outer_evaluation import _metric
from magnetic_survey import plan_geometry
from magnetic_survey_json import parse_request, digest
from sources import local_data_root

ROOT = Path(__file__).resolve().parents[1]
FIELD = (48700., -54., 17.)
SD = .3
SEED = 4926831
ORIGIN = (-800., -900., -1400.)
WIDTHS = ((200.,)*8, (300.,)*6, (600., 400., 250., 150.))
BODIES = (((-600., -200., -600., 0., -800., -400.), .018),
          ((0., 400., 0., 600., -400., -150.), .026))
SOURCE_FILES = ('magnetic_independent_study.py', 'magnetic_exact_calibration.py',
                'magnetic_newton_matrix.py', 'magnetic_newton_freeze.py',
                'magnetic_bounded_newton.py', 'magnetic_exact_newton.py')
PROTOCOL = 'm04-independent-enu-study-1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode('utf-8')


def descriptor(dtype, shape, values):
    values = list(values)
    if dtype == 'float64':
        values = [float(v) for v in values]
    fmt = {'float64': 'd', 'bool': '?'}[dtype]
    raw = b''.join(struct.pack('<'+fmt, v) for v in values)
    return dict(dtype=dtype, shape=list(shape), data=values, sha256=sha(raw))


def direction():
    inc, dec = np.deg2rad(FIELD[1:])
    return np.array([np.cos(inc)*np.sin(dec), np.cos(inc)*np.cos(dec), -np.sin(inc)])


def sources():
    pinned.verify_pins()
    files = {name: ROOT/'data-pipeline'/name for name in SOURCE_FILES}
    files['exact-newton-pins.json'] = ROOT/'docs/design/features/m04-survey-inversion/exact-newton-pins.json'
    commit = storage._current_commit()
    # Seal only committed code. The source identity remains stable across unrelated commits.
    from magnetic_outer_evaluation import _committed_source_bytes
    for path in files.values():
        _committed_source_bytes(path, commit, require_worktree_match=True)
    return {name: sha(path.read_bytes()) for name, path in files.items()}


def study_dir(path):
    return storage._safe_data_path(path, must_exist=False)


def geometry():
    ids, groups, points = [], [], []
    for line in range(16):
        for sample in range(32):
            ids.append(f'ENU2-L{line:02d}-P{sample:02d}')
            groups.append(f'ENU2-L{line:02d}')
            points.append([-780.+50.*sample, -810.+108.*line, 45.+12.*(line % 3)+3.*(sample % 4)])
    n = len(points)
    acquisition = dict(row_ids=ids, group_ids=groups, timestamp_policy='unavailable_declared',
        timestamps=None, geometry_basis='Authored ENU2 synthetic flight lines at three elevations')
    mesh = dict(origin_m=descriptor('float64', [3], ORIGIN),
        widths_x_m=descriptor('float64', [8], WIDTHS[0]),
        widths_y_m=descriptor('float64', [6], WIDTHS[1]),
        widths_z_m=descriptor('float64', [4], WIDTHS[2]),
        active=descriptor('bool', [192], [True]*192))
    geom = dict(receivers_m=descriptor('float64', [n, 3], np.asarray(points).ravel()),
        usable=descriptor('bool', [n], [True]*n), qc_reason=['accepted']*n, mesh=mesh,
        partition=dict(name='magnetic-geometry-seal-1', block_width_m=descriptor('float64', [2], [300., 100.]),
                       buffer_m=55., seed=104729))
    return acquisition, geom, np.asarray(points, dtype=np.float64)


def document(values, original, acquisition, geom):
    n = len(acquisition['row_ids'])
    obs = descriptor('float64', [n, 1], values)
    identity = {'kind': 'identity'}
    processing = dict(nodes=[dict(id='original', parents=[], operation='original', input_sha256=sha(original),
        output_sha256=obs['sha256'], parameters_sha256=sha(canonical(identity)), parameters=identity,
        citation='Authored ENU2 synthetic acquisition')], final_node='original',
        quantity='exact_total_anomaly_nT', background_relation='total_norm_minus_declared_uniform_F',
        eligibility='explicit_induced_assumption')
    prior = dict(lower_si=descriptor('float64', [192], [0.]*192),
        upper_si=descriptor('float64', [192], [.1]*192), start_si=descriptor('float64', [192], [0.]*192),
        reference_si=descriptor('float64', [192], [0.]*192), chi_scale_si=.01,
        lengths_m=descriptor('float64', [3], [400., 600., 450.]), reference_in_smooth=True,
        spatial_weights='none', basis='Declared ENU2 synthetic prior')
    return dict(schema='magnetic-survey-inversion-1', intent='local_calibrate',
        source=dict(id='M04-ENU2-exact-total', kind='authored_synthetic', original_sha256=sha(original),
            original_bytes=len(original), provider_url=None, rights='private_user_supplied',
            scope='complete_acquisition', citation='Authored M04 ENU2 synthetic acquisition'),
        frame=dict(axes='ENU', coordinate_unit='m', vertical_positive='up', crs='Authored local Cartesian ENU',
            vertical_datum='Authored local origin', origin=descriptor('float64', [3], [0., 0., 0.]),
            transform_sha256=sha(b'm04-enu2-local-origin')),
        inducing_field=dict(kind='uniform_inducing_field', F_nT=FIELD[0], I_deg=FIELD[1], D_deg=FIELD[2],
            reference_epoch='Authored ENU2 uniform field', provenance='Synthetic uniform field',
            source_sha256=sha(canonical(FIELD)), spatial_policy='explicit_uniform_approximation'),
        acquisition=acquisition, geometry=geom, processing=processing,
        observations=dict(quantity='exact_total_anomaly_nT', unit='nT', values=obs, values_sha256=obs['sha256']),
        noise=dict(kind='diagonal_sd', unit='nT', values=descriptor('float64', [n, 1], [SD]*n),
            basis='explicit_conditional_gaussian', citation='Authored independent Gaussian SD 0.3 nT',
            cross_partition_dependence='declared_absent'), prior=prior,
        policy=dict(name='magnetic-nested-l2-irls-1', betas=[.0001, .001, .01, .1, 1., 10., 100., 1000.],
            penalties=['l2', 'sparse_smallness'],
            optimizer_binding=dict(accepted_source=None, accepted_export=None, epoch=None),
            resource_profile='local_bounded'))


def oracle(points):
    import choclo
    from choclo.constants import VACUUM_MAGNETIC_PERMEABILITY as mu0
    if importlib.metadata.version('choclo') != '0.3.2':
        raise ValueError('unreviewed Choclo version')
    b0 = direction()*FIELD[0]*1e-9
    components = np.zeros((len(points), 3))
    for bounds, chi in BODIES:
        magnetization = chi*b0/mu0
        for i, point in enumerate(points):
            components[i] += np.asarray(choclo.prism.magnetic_field(*point, *bounds, *magnetization))*1e9
    with localcontext() as ctx:
        ctx.prec = 80
        f = Decimal.from_float(FIELD[0])
        b = [Decimal.from_float(float(x)) for x in direction()]
        norm = sum((x*x for x in b), Decimal(0)).sqrt()
        b = [x*f/norm for x in b]
        clean = np.array([float(sum(((x+Decimal.from_float(float(v)))**2 for x, v in zip(b, row)),
                                    Decimal(0)).sqrt()-f) for row in components])
    return components, clean


def generate(path):
    path = study_dir(path)
    path.mkdir(parents=True, exist_ok=True)
    acquisition, geom, points = geometry()
    provisional = document([0.]*len(points), b'geometry-only', acquisition, geom)
    plan = plan_geometry(parse_request(canonical(provisional)))
    if not plan['eligibility']['local_processing']:
        raise ValueError('study geometry ineligible')
    design = dict(schema=PROTOCOL, sources=sources(), geometry_seal_sha256=plan['identity']['seal_sha256'],
        partition_sha256=plan['partition']['sha256'], seed=SEED, noise_sd_nT=SD,
        field_F_I_D=FIELD, bodies=BODIES, generator='Choclo 0.3.2 ENU prism, decimal exact magnitude',
        versions={p: importlib.metadata.version(p) for p in ('numpy', 'scipy', 'choclo', 'simpeg', 'geoana')},
        gate=dict(max_normalized_rms=3., require_better_than_zero=True),
        interpretation='Prospective practical synthetic screen, not a statistical confidence test',
        claims=dict(field_validation=False, method_accepted=False))
    # Seal the design before creating any physical values or noise.
    storage._write_once(path/'design.json', design)
    components, clean = oracle(points)
    rng = np.random.Generator(np.random.PCG64(SEED))
    values = clean + rng.normal(0., SD, len(clean))
    lines = ['row_id,value_nT'] + [f'{i},{v:.17g}' for i, v in zip(acquisition['row_ids'], values)]
    original = ('\n'.join(lines)+'\n').encode('ascii')
    raw = canonical(document(values, original, acquisition, geom))
    actual = plan_geometry(parse_request(raw))
    if (actual['identity']['seal_sha256'] != design['geometry_seal_sha256']
            or actual['partition']['sha256'] != design['partition_sha256']):
        raise ValueError('study geometry changed after design seal')
    for name, data in (('original.csv', original), ('request.json', raw),
                       ('truth.json', canonical(dict(components_enu_nT=components.tolist(),
                           clean_nT=clean.tolist(), bodies=BODIES, field_F_I_D=FIELD)))):
        with (path/name).open('xb') as stream:
            stream.write(data)
    return storage._write_once(path/'acquisition.json', dict(schema='m04-independent-acquisition-1',
        design_sha256=sha((path/'design.json').read_bytes()), request_sha256=sha(raw),
        original_sha256=sha(original), truth_sha256=sha((path/'truth.json').read_bytes())))


def load_study(path):
    path = storage._safe_data_path(path, must_exist=True)
    design = json.loads((path/'design.json').read_bytes())
    receipt = json.loads((path/'acquisition.json').read_bytes())
    raw = (path/'request.json').read_bytes()
    if (design['schema'] != PROTOCOL or design['sources'] != sources()
            or receipt.get('receipt_sha256') != storage._receipt_hash(receipt)
            or design.get('receipt_sha256') != storage._receipt_hash(design)
            or design['gate'] != dict(max_normalized_rms=3., require_better_than_zero=True)
            or receipt['design_sha256'] != sha((path/'design.json').read_bytes())
            or receipt['request_sha256'] != sha(raw)
            or receipt['original_sha256'] != sha((path/'original.csv').read_bytes())):
        raise ValueError('study source or acquisition mismatch')
    plan = plan_geometry(parse_request(raw))
    if (plan['identity']['seal_sha256'] != design['geometry_seal_sha256']
            or plan['partition']['sha256'] != design['partition_sha256']):
        raise ValueError('study partition mismatch')
    return path, raw, design, plan


def evaluate(path):
    path, raw, design, plan = load_study(path)
    directory = path/'matrix'
    _, selected, _ = freeze.verify_matrix(raw, directory)
    freeze_path = directory/f"final-refit-{selected['id']}.json"
    frozen = freeze.verify_exact_freeze(raw, directory, freeze_path)
    key = sha(raw)
    root = local_data_root()/'research-runs'/'m04-exact-outer'
    root.mkdir(parents=True, exist_ok=True)
    intent, result = root/(key+'.intent.json'), root/(key+'.result.json')
    if intent.exists() or result.exists():
        raise ValueError('outer already consumed or started')
    identity = dict(request_sha256=key, matrix_sha256=sha((directory/'matrix.json').read_bytes()),
        freeze_sha256=sha(freeze_path.read_bytes()), model_sha256=frozen['frozen_model_sha256'],
        runner_sha256=sha(Path(__file__).read_bytes()))
    storage._write_once(intent, dict(schema='magnetic-exact-outer-intent-1', identity=identity,
        status='started', captured_at_utc=datetime.now(timezone.utc).isoformat()))
    try:
        rows = tuple(plan['partition']['outer_rows']['data'])
        if not rows or set(rows).intersection(plan['partition']['development_rows']['data']):
            raise ValueError('outer partition overlaps development')
        op = magnetic_inverse.build_operator(raw, rows, deadline=float(time.monotonic()+120.))
        q = np.asarray(frozen['fit']['solver']['q'], dtype=np.float64)
        predicted = op.evaluate(q)['prediction_nT']
        handle = parse_request(raw)
        doc, observed, noise = read_selected_likelihood(handle, rows, plan['identity']['seal_sha256'])
        measured = _metric(doc, observed, predicted, noise, doc['noise']['kind'], 1)
        zero = _metric(doc, observed, np.zeros_like(predicted), noise, doc['noise']['kind'], 1)
        passed = (measured['normalized_rms'] <= design['gate']['max_normalized_rms']
                  and measured['phi_d'] < zero['phi_d'])
        body = dict(schema='m04-independent-outer-result-1', status='complete', identity=identity,
            metrics=dict(model=measured, zero=zero), predictive_screen_pass=bool(passed),
            method_accepted=False, field_validation=False, online_admitted=False)
    except (ValueError, RuntimeError, ArithmeticError, OSError) as error:
        body = dict(schema='m04-independent-outer-result-1', status='failed', identity=identity,
            reason=type(error).__name__+': '+str(error)[:256], predictive_screen_pass=False,
            method_accepted=False, field_validation=False, online_admitted=False)
    return storage._write_once(result, body)
