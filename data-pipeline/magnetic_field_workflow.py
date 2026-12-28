"""Development-only calibration handoff for a reproduced M04 field intake."""
import contextlib
import hashlib
import io
import json
from pathlib import Path

from magnetic_final_refit import _safe_data_path, _write_once, _receipt_hash
from magnetic_survey_json import parse_request, digest


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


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
