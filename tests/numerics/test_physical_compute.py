"""Physical request construction against real scientific transport controls."""
from copy import deepcopy
import json
from uuid import uuid4

import pytest

from app.physical_compute import build_physical_request
from app.physical_contract import CORRECTION, TRANSFORM, ContractError, digest
from tests.numerics.test_physical_producer import packet_from_science
from tests.numerics.test_gravity_station_adapter import survey, request
from tests.numerics.test_physical_transform_producer import transform_packet


def test_correction_request_matches_actual_adapter_input():
    original = survey()
    science = request(original)
    packet = packet_from_science(original, science)
    expected = json.loads(packet["request_bytes"])
    built = build_physical_request(job_id=expected["job_id"], input_bytes=packet["input_bytes"],
        parameters=science["config"], method_id=CORRECTION, parent_production=None,
        approved_manifest=packet["approved_manifest"],
        admission_receipt_sha256=expected["admission_receipt_sha256"])
    assert built == expected
    assert digest(built) == packet["snapshot"]["request_sha256"]
    with pytest.raises(ContractError):
        build_physical_request(job_id=str(uuid4()), input_bytes=packet["input_bytes"],
            parameters=science["config"], method_id=TRANSFORM, parent_production=None,
            approved_manifest=packet["approved_manifest"],
            admission_receipt_sha256=expected["admission_receipt_sha256"])


def test_transform_binds_prior_correction_and_rejects_changed_parent():
    _, packet = transform_packet(with_parent=True)
    expected = json.loads(packet["request_bytes"])
    arguments = dict(job_id=expected["job_id"], input_bytes=packet["input_bytes"],
        parameters=expected["parameters"], method_id=TRANSFORM,
        parent_production=packet["parent_snapshot"], approved_manifest=packet["approved_manifest"],
        admission_receipt_sha256=expected["admission_receipt_sha256"])
    actual = build_physical_request(**arguments)
    assert actual["scientific_request"] == expected["scientific_request"]
    assert actual["scientific_request_sha256"] == expected["scientific_request_sha256"]
    assert actual["dataset_sha256"] == expected["dataset_sha256"]
    changed = deepcopy(arguments["parent_production"])
    changed["output_dataset_sha256"] = "0"*64
    with pytest.raises(ContractError, match="physical_request_parent_production"):
        build_physical_request(**dict(arguments, parent_production=changed))
