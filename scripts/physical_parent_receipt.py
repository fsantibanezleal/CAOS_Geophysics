"""Bind supplied controller/worker CPU measurements to release acknowledgments.

The caller must authenticate both measurements and prove object release. This
function performs arithmetic and protocol binding only.
"""
import hashlib
import json

from scripts.physical_accounting_protocol import limits_for, RecordKind, decode_record
from scripts.physical_linux_parent_cpu import parent_total


def release_frame(receipt_bytes, *, attempt_id, object_token, method_id, controller_ns, worker_ns,
                  object_release_verified):
    if type(receipt_bytes) is not bytes or object_release_verified is not True:
        raise ValueError('accounting_release_invalid')
    receipt = decode_record(RecordKind.RECEIPT, receipt_bytes)
    if receipt.attempt_id != attempt_id or receipt.object_token != object_token:
        raise ValueError('accounting_identity_mismatch')
    lane = limits_for(method_id)
    if any(getattr(receipt.limits, key) != getattr(lane, key) for key in
           ('cpu_ceiling_ns', 'cpu_stop_ns', 'cpu_margin_ns', 'wall_ns', 'rss_bytes', 'scratch_bytes', 'result_bytes')):
        raise ValueError('accounting_identity_mismatch')
    if controller_ns < receipt.controller.cpu_ns:
        raise ValueError('accounting_counter_invalid')
    total = parent_total(controller_ns, worker_ns, lane.parent_cpu_ceiling_ns)
    frame = json.dumps(dict(schema='physical-accounting-release-1', attempt_id=attempt_id,
        object_token=object_token, receipt_sha256=hashlib.sha256(receipt_bytes).hexdigest(), object_released=True,
        controller_cpu_ns=controller_ns, worker_cpu_ns=worker_ns, parent_total_cpu_ns=total,
        parent_budget_passed=True), sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')
    decode_record(RecordKind.RELEASE, frame)
    return frame
