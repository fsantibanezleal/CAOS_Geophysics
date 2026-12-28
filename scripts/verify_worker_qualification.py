"""Check source-bound isolated worker controls before activation."""

from __future__ import annotations

import math

from verify_api_qualification import SHA, private_receipt
from pathlib import Path

CODE = ('app/worker.py', 'app/mt_compute.py', 'app/mt_contract.py',
        'app/processing_contract.py', 'tests/api/test_worker_operational_admission.py')
FIXTURE_SHA256 = '904f1e183f665ed642ff07d42ac3c1d7a4569b9590abe1d111401110db650039'


def validate(receipt: dict, manifest: dict) -> None:
    fields = {'schema', 'source_revision', 'code_sha256', 'fixture_sha256', 'effective_uid',
              'method_id', 'public_listener', 'nominal_result_sha256', 'cancelled_child_stopped',
              'cancel_code', 'malformed_state', 'cross_owner_status', 'anonymous_read_samples',
              'anonymous_read_p95_ms', 'scope', 'admission_passed'}
    expected_code = {name: manifest['source'][name]['sha256'] for name in CODE}
    latency = receipt.get('anonymous_read_p95_ms')
    if (set(receipt) != fields or receipt.get('schema') != 'geophysics.worker-controls/v1'
            or receipt.get('source_revision') != manifest['source_revision']
            or receipt.get('code_sha256') != expected_code or receipt.get('fixture_sha256') != FIXTURE_SHA256
            or type(receipt.get('effective_uid')) is not int or receipt['effective_uid'] <= 0
            or receipt.get('method_id') != 'mt.edi-full-tensor-qc/v1'
            or receipt.get('public_listener') is not False
            or not isinstance(receipt.get('nominal_result_sha256'), str)
            or not SHA.fullmatch(receipt['nominal_result_sha256'])
            or receipt.get('cancelled_child_stopped') is not True or receipt.get('cancel_code') != 'user_cancelled'
            or receipt.get('malformed_state') != 'failed'
            or type(receipt.get('cross_owner_status')) is not int or receipt['cross_owner_status'] != 404
            or type(receipt.get('anonymous_read_samples')) is not int or receipt['anonymous_read_samples'] < 1
            or type(latency) not in (int, float) or not math.isfinite(latency) or not 0 <= latency < 1000
            or receipt.get('scope') != 'isolated_authored_control' or receipt.get('admission_passed') is not True):
        raise ValueError('worker qualification receipt differs')


def verify_binding(binding: dict, manifest: dict) -> None:
    if not isinstance(binding, dict) or set(binding) != {'path', 'sha256'}:
        raise ValueError('worker qualification binding required')
    validate(private_receipt(Path(binding['path']), binding['sha256'], 'worker-controls.json'), manifest)
