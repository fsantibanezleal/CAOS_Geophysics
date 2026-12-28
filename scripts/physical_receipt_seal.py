"""Construct and durably seal a private receipt from supplied measured evidence.

This transport does not measure parent resources or prove OS containment.
The owning controller must provide those independently verified measurements.
"""
import json
import os


def seal_receipt(session, journal, path, receipt):
    """Validate a complete receipt before writing its exact bytes exclusively.

    A failed write leaves the file in place for recovery. The caller must retain
    the OS object until this function and its storage acknowledgment succeed.
    """
    if session.phase != 'FINAL_CHECKED':
        raise ValueError('accounting_transition_invalid')
    journal_identity = journal.seal()
    if receipt.get('samples') != journal_identity:
        raise ValueError('accounting_counter_invalid')
    frame = json.dumps(receipt, ensure_ascii=True, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')
    decision = session.accept_receipt(frame)
    if decision.phase != 'RECEIPT_BOUND':
        raise ValueError(decision.reason_code)
    with open(path, 'xb') as stream:
        if stream.write(frame) != len(frame):
            raise OSError('accounting_receipt_unavailable')
        stream.flush()
        os.fsync(stream.fileno())
    # Directory durability and storage acknowledgment are separate obligations.
    return frame
