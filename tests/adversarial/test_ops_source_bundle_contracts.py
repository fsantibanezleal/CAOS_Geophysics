"""Run the existing focused controls for the named operations contracts."""
from tests.adversarial._existing_pytest_gate import run_existing

def test_adversarial_rsb_01():
    run_existing(
        'tests/ops/test_source_bundle.py::test_committed_bytes_ignore_dirty_state',
    )

def test_adversarial_rsb_02():
    run_existing(
        'tests/ops/test_source_bundle.py::test_selection_policy',
        'tests/ops/test_source_bundle.py::test_object_identity_guards',
    )

def test_adversarial_rsb_03():
    run_existing(
        'tests/ops/test_source_bundle.py::test_deterministic_ustar',
    )

def test_adversarial_rsb_04():
    run_existing(
        'tests/ops/test_source_bundle.py::test_paired_manifest_verifier_roundtrip',
    )

def test_adversarial_rsb_05():
    run_existing(
        'tests/ops/test_source_bundle.py::test_output_and_resource_guards',
        'tests/ops/test_source_bundle.py::test_readonly_repositories',
    )

def test_adversarial_rsb_06():
    run_existing(
        'tests/ops/test_source_bundle.py::test_builder_guide',
    )

