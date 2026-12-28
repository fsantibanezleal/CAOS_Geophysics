"""Software-only field-contract controls. No measured data or scientific claims."""
import hashlib
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-pipeline'))
import magnetic_field_intake as field
import magnetic_independent_study as geometry_control


def inputs(tmp_path):
    acquisition, geom, _ = geometry_control.geometry()
    doc = geometry_control.document([0.]*512, b'geometry-control', acquisition, geom)
    meta = {k: doc[k] for k in ('frame', 'inducing_field')}
    meta['frame'] = dict(meta['frame'], origin=meta['frame']['origin']['data'])
    meta['source'] = dict(id='software-control', kind='field', provider_url=None,
        rights='private_user_supplied', scope='complete_acquisition', citation='Software test only')
    meta['quantity'] = 'exact_total_anomaly_nT'
    meta['timestamp_policy'] = 'unavailable_declared'
    meta['geometry_basis'] = 'Software geometry control only'
    meta['mesh'] = {k: v['data'] for k, v in geom['mesh'].items()}
    meta['partition'] = dict(block_width_m=[300., 100.], buffer_m=55.)
    meta['prior'] = dict(doc['prior'])
    for key in ('lower_si', 'upper_si', 'start_si', 'reference_si', 'lengths_m'):
        meta['prior'][key] = meta['prior'][key]['data']
    meta['noise'] = {k: doc['noise'][k] for k in ('basis', 'citation', 'cross_partition_dependence')}
    meta['policy'] = {k: doc['policy'][k] for k in ('resource_profile', 'optimizer_binding')}
    header = field.BASE
    xyz = geom['receivers_m']['data']
    indices = [32*line+i for line in range(16) for i in (0, 4, 8, 12, 16, 20, 24, 31)]
    rows = [[acquisition['row_ids'][i], acquisition['group_ids'][i],
             *map(str, xyz[3*i:3*i+3]), 'accepted'] for i in indices]
    geometry = field.csv_bytes(header, rows)
    measured = field.csv_bytes(header+['value_nT', 'sd_value_nT'], (r+['2', '1'] for r in rows))
    evidence_bytes = b'software-test evidence only'
    h = hashlib.sha256(evidence_bytes).hexdigest()
    (tmp_path/(h+'.bin')).write_bytes(evidence_bytes)
    meta['frame']['transform_sha256'] = h
    meta['inducing_field'] = dict(meta['inducing_field'], source_sha256=h)
    meta['noise']['basis'] = 'measured_gaussian'
    evidence = dict(schema='magnetic-field-evidence-1', source_id='software-control',
        topics={k: dict(status='documented', citation='Software test only',
                        rationale='Contract control, not field evidence', sha256=h) for k in field.TOPICS})
    return field.canonical(meta), geometry, measured, field.canonical(evidence), rows


def test_seal_then_prepare_and_reject_geometry_change(tmp_path):
    meta, geom, measured, evidence, rows = inputs(tmp_path)
    sealed = field.seal(meta, geom)
    request, receipt = field.prepare(meta, geom, sealed, measured, evidence, tmp_path)
    from run_magnetic_survey import _verify_original
    from magnetic_survey_json import parse_request
    _verify_original(parse_request(request), request, field.normalized_observations(meta, measured))
    assert field.document(receipt)['field_source_verified'] is False
    assert field.document(request, 8_388_608)['source']['original_sha256'] == field.sha(field.normalized_observations(meta, measured))
    assert field.document(receipt)['inputs']['acquisition_sha256'] == field.sha(measured)
    changed = field.csv_bytes(field.BASE+['value_nT', 'sd_value_nT'],
                              ([r[0], 'changed', *r[2:], '2', '1'] for r in rows))
    with pytest.raises(ValueError, match='geometry_changed'):
        field.prepare(meta, geom, sealed, changed, evidence, tmp_path)
    with pytest.raises(ValueError, match='seal_mismatch'):
        field.verify_seal(meta+b' ', geom, sealed)


def test_full_covariance_order_and_cross_partition(tmp_path):
    meta, geom, _, evidence, rows = inputs(tmp_path)
    sealed = field.seal(meta, geom)
    acquisition = field.csv_bytes(field.BASE+['value_nT'], (r+['2'] for r in rows))
    ids = [r[0] for r in rows]
    cov = np.eye(len(rows))
    def payload():
        return field.canonical(dict(row_ids=ids, component_order=['value_nT'], values=cov.ravel().tolist()))
    request, _ = field.prepare(meta, geom, sealed, acquisition, evidence, tmp_path, payload())
    assert field.document(request, 8_388_608)['noise']['kind'] == 'full_covariance'
    _, _, plan = field._plan(meta, geom)
    i, j = plan['partition']['development_rows']['data'][0], plan['partition']['outer_rows']['data'][0]
    cov[i, j] = cov[j, i] = .1
    with pytest.raises(ValueError, match='cross_partition'):
        field.prepare(meta, geom, sealed, acquisition, evidence, tmp_path, payload())
    ids.reverse()
    with pytest.raises(ValueError, match='covariance_order'):
        field.prepare(meta, geom, sealed, acquisition, evidence, tmp_path, payload())


def test_missing_evidence_blocks_preparation(tmp_path):
    meta, geom, measured, evidence, _ = inputs(tmp_path)
    e = field.document(evidence)
    e['topics']['uncertainty']['status'] = 'unknown'
    e['topics']['uncertainty']['sha256'] = None
    evidence = field.canonical(e)
    assert field.assess(meta, evidence, tmp_path)['blockers'] == ['uncertainty']
    with pytest.raises(ValueError, match='evidence_blocked'):
        field.prepare(meta, geom, field.seal(meta, geom), measured, evidence, tmp_path)


def test_calibration_handoff_rejects_tampering_before_solver(tmp_path, monkeypatch):
    import magnetic_field_workflow as workflow
    import magnetic_newton_matrix as matrix
    monkeypatch.setenv('GEOPHYSICS_LOCAL_DATA_ROOT', str(tmp_path))
    meta, geom, measured, evidence, _ = inputs(tmp_path)
    request, receipt = field.prepare(meta, geom, field.seal(meta, geom), measured, evidence, tmp_path)
    request_path, original_path, receipt_path = (tmp_path/name for name in
        ('request.json', 'observations.csv', 'field-intake.json'))
    request_path.write_bytes(request)
    original_path.write_bytes(field.normalized_observations(meta, measured))
    receipt_path.write_bytes(receipt)
    monkeypatch.setattr(matrix, 'run_newton_matrix', lambda raw, output: {'selected': None})
    result = workflow.calibrate(request_path, original_path, receipt_path, tmp_path/'run')
    assert result == dict(status='failed', stage='development_selection', method_accepted=False)
    assert not (tmp_path/'run'/'field-calibration.json').exists()
    original_path.write_bytes(original_path.read_bytes()+b' ')
    with pytest.raises(ValueError, match='field_calibration_intake_mismatch'):
        workflow.calibrate(request_path, original_path, receipt_path, tmp_path/'other')


def test_evaluation_handoff_binds_intake_freeze_and_selection(tmp_path, monkeypatch):
    import magnetic_field_workflow as workflow
    import magnetic_newton_outer as outer
    monkeypatch.setenv('GEOPHYSICS_LOCAL_DATA_ROOT', str(tmp_path))
    meta, geom, measured, evidence, _ = inputs(tmp_path)
    request, intake = field.prepare(meta, geom, field.seal(meta, geom), measured, evidence, tmp_path)
    original = field.normalized_observations(meta, measured)
    request_path, original_path, intake_path = (tmp_path/name for name in
        ('request.json', 'observations.csv', 'field-intake.json'))
    for path, data in ((request_path, request), (original_path, original), (intake_path, intake)):
        path.write_bytes(data)
    output = tmp_path/'run'
    matrix = output/'matrix'
    matrix.mkdir(parents=True)
    (matrix/'matrix.json').write_bytes(b'matrix')
    freeze = field.canonical({'schema': 'magnetic-newton-final-refit-freeze-1',
                              'identity': {'selected_candidate': 'beta-1-l2'}})
    (matrix/'final-refit-beta-1-l2.json').write_bytes(freeze)
    calibration = dict(schema='magnetic-field-development-calibration-1', status='development_frozen',
        intake_sha256=field.sha(intake), request_sha256=field.sha(request), original_sha256=field.sha(original),
        matrix_sha256=field.sha(b'matrix'), freeze_sha256=field.sha(freeze), selected='beta-1-l2',
        outer_evaluation_performed=False)
    calibration['receipt_sha256'] = field.digest(calibration)
    (output/'field-calibration.json').write_bytes(field.canonical(calibration))
    calls = []
    def evaluate(raw, directory, path):
        calls.append((raw, directory, path))
        return dict(status='complete', receipt_sha256='a'*64, metrics={'outer': {'rms_nT': 1.}})
    monkeypatch.setattr(outer, 'evaluate', evaluate)
    monkeypatch.setattr(outer, 'verify', lambda *args: dict(status='complete', receipt_sha256='a'*64))
    result = workflow.evaluate(request_path, original_path, intake_path, output)
    assert result['status'] == 'complete' and result['method_accepted'] is False
    assert len(calls) == 1
    assert workflow.evaluate(request_path, original_path, intake_path, output, verify_only=True)['status'] == 'complete'
    assert len(calls) == 1
    # A rehashed receipt still cannot select a path or an oversized identifier.
    unsafe = dict(calibration, selected='../outside')
    unsafe['receipt_sha256'] = field.digest({k: v for k, v in unsafe.items() if k != 'receipt_sha256'})
    (output/'field-calibration.json').write_bytes(field.canonical(unsafe))
    with pytest.raises(ValueError, match='calibration_mismatch'):
        workflow.evaluate(request_path, original_path, intake_path, output)
    (output/'field-calibration.json').write_bytes(field.canonical(calibration))
    (matrix/'final-refit-beta-1-l2.json').write_bytes(b'changed')
    with pytest.raises(ValueError, match='freeze_mismatch'):
        workflow.evaluate(request_path, original_path, intake_path, output)
    assert len(calls) == 1
