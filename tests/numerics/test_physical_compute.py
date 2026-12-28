"""Physical request construction against real scientific transport controls."""
from copy import deepcopy
import json
from pathlib import Path
import platform
import subprocess
import sys
from uuid import uuid4

import pytest

from app.physical_compute import build_physical_request, package_physical_outputs
from app.physical_contract import CORRECTION, TRANSFORM, ContractError, canonical, digest, byte_sha
from app.physical_producer import PINS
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
    invalid = deepcopy(arguments['parameters'])
    invalid['geometry']['station_ids'][0] = 'different-station'
    with pytest.raises(ContractError, match='transform_station_order'):
        build_physical_request(**dict(arguments, parameters=invalid))
    invalid = deepcopy(arguments['parameters'])
    invalid['config']['depths_m'] = [0]
    with pytest.raises(ContractError):
        build_physical_request(**dict(arguments, parameters=invalid))
    for edit, error in (
        ('duplicate', 'transform_duplicate_coordinates'),
        ('extent', 'transform_extent'),
        ('masked', 'transform_active_count'),
        ('grid', 'transform_grid_size'),
        ('sigma', 'transform_input_sigma'),
        ('covariance_sigma', 'transform_covariance_sigma'),
        ('covariance', 'transform_covariance_symmetry'),
    ):
        invalid = deepcopy(arguments['parameters'])
        geometry, config = invalid['geometry'], invalid['config']
        if edit == 'duplicate':
            for key in ('easting_m', 'northing_m'):
                geometry[key][1] = geometry[key][0]
        elif edit == 'extent':
            geometry['easting_m'][0] = max(geometry['easting_m']) + 20001
        elif edit == 'masked':
            geometry['mask'] = [True] * len(geometry['mask'])
            geometry['mask_reasons'] = ['excluded'] * len(geometry['mask'])
        elif edit == 'grid':
            config.update(region_m=[0, 20000, 0, 20000], grid_spacing_m=1)
        elif edit == 'sigma':
            config['max_input_sigma_mgal'] = 1e-9
        elif edit == 'covariance_sigma':
            config.update(error_model='supplied_covariance', covariance_citation='test',
                          covariance_mgal2=[[1.0 if i == j else 0.0 for j in range(len(geometry['mask']))]
                                            for i in range(len(geometry['mask']))])
        elif edit == 'covariance':
            config.update(error_model='supplied_covariance', covariance_citation='test',
                          covariance_mgal2=[[1.0] * len(geometry['mask']) for _ in geometry['mask']])
            config['covariance_mgal2'][0][1] = 0.0
        with pytest.raises(ContractError, match=error):
            build_physical_request(**dict(arguments, parameters=invalid))


def test_real_isolated_child_executes_built_correction(tmp_path):
    root = Path(__file__).resolve().parents[2]
    original = survey()
    packet = packet_from_science(original, request(original))
    old = json.loads(packet["request_bytes"])
    def source(path):
        return byte_sha((root / path).read_bytes())
    manifest = dict(schema="geophysics.physical-modules/v1",
        parser_sha256=source("app/physical_contract.py"), wrapper_sha256=source("app/physical_compute.py"),
        adapter_sha256=source("data-pipeline/gravity_station_adapter.py"),
        core_sha256=source("data-pipeline/gravity_processing.py"), transform_sha256=None,
        runtime_manifest=dict(python=platform.python_version(), python_implementation="CPython", packages=PINS))
    built = build_physical_request(job_id=old["job_id"], input_bytes=packet["input_bytes"],
        parameters=old["parameters"], method_id=CORRECTION, parent_production=None,
        approved_manifest=manifest, admission_receipt_sha256=old["admission_receipt_sha256"])
    stage = tmp_path / old["job_id"]
    stage.mkdir()
    (stage / "input.json").write_bytes(packet["input_bytes"])
    (stage / "request.json").write_bytes(canonical(built))
    subprocess.run([sys.executable, "-I", "-B", str(root / "scripts/process_physical_job.py"), str(stage)],
                   check=True, capture_output=True)
    result = json.loads((stage / "scientific.json").read_bytes())
    completion = json.loads((stage / "complete.json").read_bytes())
    assert result == json.loads(packet["result_bytes"])["scientific_result"]
    assert completion["scientific_verdict"] == "passed"
    assert completion["scientific_result_sha256"] == digest(result, scientific=True)
    child_id = str(uuid4())
    metrics = dict(wall_ms=1000, cpu_ms=500, peak_rss_bytes=1048576, scratch_peak_bytes=4096)
    child, result_body = package_physical_outputs(request=built, input_bytes=packet["input_bytes"],
        child_dataset_id=child_id, version=2, scientific_bytes=(stage / "scientific.json").read_bytes(),
        completion=completion, metrics=metrics)
    assert json.loads(child)["payload"] == result
    assert json.loads(result_body)["output_dataset_sha256"] == byte_sha(child)
    with pytest.raises(ContractError, match="physical_package_completion"):
        package_physical_outputs(request=built, input_bytes=packet["input_bytes"], child_dataset_id=child_id,
            version=2, scientific_bytes=(stage / "scientific.json").read_bytes(),
            completion=dict(completion, output_sha256="0"*64), metrics=metrics)


@pytest.mark.parametrize("non_pass", [False, True])
def test_transform_packaging_preserves_scientific_verdict(non_pass):
    _, packet = transform_packet(non_pass, with_parent=True)
    request_data = json.loads(packet["request_bytes"])
    expected = json.loads(packet["child_bytes"])
    science = expected["payload"]
    scientific_bytes = canonical(science, scientific=True)
    completion = dict(schema="geophysics.physical-child-completion/v1", job_id=request_data["job_id"],
        method_id=TRANSFORM, scientific_request_sha256=request_data["scientific_request_sha256"],
        scientific_result_sha256=digest(science, scientific=True), output_bytes=len(scientific_bytes),
        output_sha256=byte_sha(scientific_bytes), scientific_verdict="non_pass" if non_pass else "passed")
    child, result = package_physical_outputs(request=request_data, input_bytes=packet["input_bytes"],
        child_dataset_id=expected["dataset_id"], version=expected["version"], scientific_bytes=scientific_bytes,
        completion=completion, metrics=dict(wall_ms=20, cpu_ms=10, peak_rss_bytes=1048576, scratch_peak_bytes=4096))
    assert child == packet["child_bytes"]
    assert json.loads(result)["scientific_verdict"] == completion["scientific_verdict"]
    assert json.loads(result)["output_dataset_sha256"] == byte_sha(child)

def test_real_isolated_child_executes_built_transform(tmp_path):
    from app.physical_transform_producer import PINS_TRANSFORM
    root = Path(__file__).resolve().parents[2]
    _, packet = transform_packet(with_parent=True)
    old = json.loads(packet["request_bytes"])
    source = lambda path: byte_sha((root / path).read_bytes())
    manifest = dict(schema="geophysics.physical-modules/v1",
        parser_sha256=source("app/physical_contract.py"), wrapper_sha256=source("app/physical_compute.py"),
        adapter_sha256=None, core_sha256=source("data-pipeline/gravity_processing.py"),
        transform_sha256=source("data-pipeline/gravity_transforms.py"),
        runtime_manifest=dict(python=platform.python_version(), python_implementation="CPython", packages=PINS_TRANSFORM))
    built = build_physical_request(job_id=old["job_id"], input_bytes=packet["input_bytes"],
        parameters=old["parameters"], method_id=TRANSFORM, parent_production=packet["parent_snapshot"],
        approved_manifest=manifest, admission_receipt_sha256=old["admission_receipt_sha256"])
    stage = tmp_path / old["job_id"]
    stage.mkdir()
    (stage / "input.json").write_bytes(packet["input_bytes"])
    (stage / "request.json").write_bytes(canonical(built))
    completed = subprocess.run([sys.executable, "-I", "-B", str(root / "scripts/process_physical_job.py"), str(stage)],
                               capture_output=True)
    assert completed.returncode == 0, completed.stderr.decode()
    science = (stage / "scientific.json").read_bytes()
    completion = json.loads((stage / "complete.json").read_bytes())
    expected = json.loads(packet["child_bytes"])
    assert science == canonical(expected["payload"], scientific=True)
    child, result = package_physical_outputs(request=built, input_bytes=packet["input_bytes"],
        child_dataset_id=expected["dataset_id"], version=expected["version"], scientific_bytes=science,
        completion=completion, metrics=dict(wall_ms=1000, cpu_ms=500, peak_rss_bytes=1048576, scratch_peak_bytes=4096))
    assert json.loads(child)["payload"] == expected["payload"]
    assert json.loads(result)["scientific_verdict"] == completion["scientific_verdict"]
