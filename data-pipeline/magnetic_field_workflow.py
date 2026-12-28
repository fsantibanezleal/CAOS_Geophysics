"""Development-only calibration handoff for a reproduced M04 field intake."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import re

from magnetic_final_refit import _safe_data_path, _write_once, _receipt_hash
from magnetic_survey_json import parse_request, digest


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def evaluate(request_path, original_path, intake_path, output, *, verify_only=False):
    """Evaluate a previously frozen field model once, or verify its receipt.

    The caller reproduces the original intake first. This function never fits,
    selects a candidate or upgrades a documented field claim to acceptance.
    """
    from run_magnetic_survey import _verify_original, _read_regular

    request_path = _safe_data_path(request_path, must_exist=True)
    original_path = _safe_data_path(original_path, must_exist=True)
    intake_path = _safe_data_path(intake_path, must_exist=True)
    output = _safe_data_path(output, must_exist=True)
    raw = _read_regular(request_path, 8_388_608, 'request')
    original = _read_regular(original_path, 134_217_728, 'original')
    intake_raw = _read_regular(intake_path, 1_048_576, 'field intake')
    intake = json.loads(intake_raw)
    handle = parse_request(raw)
    if (intake.get('schema') != 'magnetic-field-intake-1'
            or intake.get('receipt_sha256') != _receipt_hash(intake)
            or intake.get('request_sha256') != sha(raw)
            or intake.get('normalized_observations_sha256') != sha(original)
            or intake.get('assessment', {}).get('status') != 'independent_review_required'
            or intake.get('assessment', {}).get('blockers') != []
            or handle.metadata()['source']['kind'] != 'field'):
        raise ValueError('field_evaluation_intake_mismatch')
    _verify_original(handle, raw, original)
    calibration = json.loads(_read_regular(output/'field-calibration.json', 1_048_576, 'calibration'))
    directory = _safe_data_path(output/'matrix', must_exist=True)
    matrix_raw = _read_regular(directory/'matrix.json', 134_217_728, 'matrix')
    selected = calibration.get('selected')
    if (type(selected) is not str or re.fullmatch(r'[A-Za-z0-9_.-]{1,96}', selected, re.ASCII) is None
            or calibration.get('schema') != 'magnetic-field-development-calibration-1'
            or calibration.get('receipt_sha256') != _receipt_hash(calibration)
            or calibration.get('status') != 'development_frozen'
            or calibration.get('intake_sha256') != sha(intake_raw)
            or calibration.get('request_sha256') != sha(raw)
            or calibration.get('original_sha256') != sha(original)
            or calibration.get('matrix_sha256') != sha(matrix_raw)
            or calibration.get('outer_evaluation_performed') is not False):
        raise ValueError('field_evaluation_calibration_mismatch')
    path = _safe_data_path(directory/f'final-refit-{selected}.json', must_exist=True)
    freeze_raw = _read_regular(directory/f'final-refit-{selected}.json', 134_217_728, 'freeze')
    if calibration.get('freeze_sha256') != sha(freeze_raw):
        raise ValueError('field_evaluation_freeze_mismatch')
    if json.loads(freeze_raw).get('identity', {}).get('selected_candidate') != selected:
        raise ValueError('field_evaluation_selection_mismatch')
    if handle.metadata()['processing']['quantity'] == 'exact_total_anomaly_nT':
        import magnetic_newton_freeze
        import magnetic_newton_outer as outer
        if json.loads(freeze_raw).get('schema') == magnetic_newton_freeze.SCHEMA:
            result = (outer.verify(raw, directory, path) if verify_only
                      else outer.evaluate(raw, directory, path))
        else:
            import magnetic_exact_freeze
            import magnetic_exact_outer
            if json.loads(freeze_raw).get('schema') != magnetic_exact_freeze.SCHEMA:
                raise ValueError('field_evaluation_freeze_schema')
            magnetic_exact_freeze.verify_exact_freeze(raw, directory, path)
            result = (magnetic_exact_outer.verify_exact_outer(raw, directory, path) if verify_only
                      else magnetic_exact_outer.evaluate_exact(raw, directory, path))
    else:
        import magnetic_outer_evaluation as outer
        from magnetic_final_refit import verify_final_refit
        frozen = verify_final_refit(raw, directory, path)
        if frozen['identity']['selected_candidate'] != selected:
            raise ValueError('field_evaluation_selection_mismatch')
        if verify_only:
            _, result_path = outer.evaluation_paths(calibration['matrix_sha256'])
            result = outer.verify_outer_evaluation(raw, directory, path, result_path)
        else:
            result = outer.run_outer_evaluation(raw, directory, path)
    return dict(status=result['status'], outer_receipt_sha256=result['receipt_sha256'],
                metrics=result.get('metrics'), method_accepted=False, online_admitted=False,
                field_source_verified=False)


def calibrate(request_path, original_path, intake_path, output):
    """Caller must reproduce the intake from its supplied evidence first."""
    from run_magnetic_survey import _verify_original, _read_regular
    request_path = _safe_data_path(request_path, must_exist=True)
    original_path = _safe_data_path(original_path, must_exist=True)
    intake_path = _safe_data_path(intake_path, must_exist=True)
    raw = _read_regular(request_path, 8_388_608, 'request')
    original = _read_regular(original_path, 134_217_728, 'original')
    intake = json.loads(_read_regular(intake_path, 1_048_576, 'field intake'))
    handle = parse_request(raw)
    if (intake.get('schema') != 'magnetic-field-intake-1'
        or intake.get('receipt_sha256') != _receipt_hash(intake)
        or intake.get('request_sha256') != sha(raw)
        or intake.get('normalized_observations_sha256') != sha(original)
        or intake.get('assessment', {}).get('status') != 'independent_review_required'
        or intake.get('assessment', {}).get('blockers') != []
        or handle.metadata()['source']['kind'] != 'field'):
        raise ValueError('field_calibration_intake_mismatch')
    _verify_original(handle, raw, original)
    output = _safe_data_path(output, must_exist=False)
    output.mkdir(parents=True, exist_ok=True)
    directory = output/'matrix'
    quantity = handle.metadata()['processing']['quantity']
    if quantity == 'exact_total_anomaly_nT':
        import magnetic_newton_matrix as matrix
        import magnetic_newton_freeze as freeze
        result = matrix.run_newton_matrix(raw, directory)
        selected = result['selected']
        if selected is None:
            return dict(status='failed', stage='development_selection', method_accepted=False)
        path = directory/f'final-refit-{selected}.json'
        frozen = (freeze.verify_exact_freeze(raw, directory, path) if path.exists()
                  else freeze.freeze_exact(raw, directory, path))
        if frozen['status'] != 'converged':
            return dict(status='failed', stage='development_refit', method_accepted=False)
        freeze.verify_exact_freeze(raw, directory, path)
    else:
        from run_magnetic_survey import _main, _stage_receipt
        capture = io.StringIO()
        with contextlib.redirect_stdout(capture):
            code = _main(['calibrate', '--request', str(request_path), '--original', str(original_path),
                          '--output-dir', str(output)])
        result = _stage_receipt('calibrate', capture.getvalue())
        if code:
            return dict(status='failed', stage=result.get('stage', 'development_calibration'),
                        method_accepted=False)
        selected = result['selected']
        path = directory/f'final-refit-{selected}.json'
        from magnetic_final_refit import verify_final_refit
        verify_final_refit(raw, directory, path)
    receipt = dict(schema='magnetic-field-development-calibration-1', status='development_frozen',
        intake_sha256=sha(intake_path.read_bytes()), request_sha256=sha(raw),
        original_sha256=sha(original), matrix_sha256=sha((directory/'matrix.json').read_bytes()),
        freeze_sha256=sha(path.read_bytes()), selected=selected,
        outer_evaluation_performed=False, field_source_verified=False,
        method_accepted=False, online_admitted=False)
    receipt['receipt_sha256'] = digest(receipt)
    destination = output/'field-calibration.json'
    if destination.exists():
        if destination.is_symlink() or json.loads(destination.read_bytes()) != receipt:
            raise ValueError('field_calibration_receipt_mismatch')
    else:
        _write_once(destination, receipt)
    return receipt
