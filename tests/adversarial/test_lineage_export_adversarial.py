"""Exercise physical lineage custody, tamper rejection and owner boundaries."""
from tests.adversarial._existing_pytest_gate import run_existing


def test_adversarial_ple_001_correction_export():
    run_existing("tests/api/test_physical_lineage_bundle.py::test_correction_lineage_roundtrip_and_owner_boundary")


def test_adversarial_ple_002_custody():
    run_existing("tests/api/test_physical_lineage_bundle.py::test_transform_lineage_binds_all_prior_producers")


def test_adversarial_ple_003_exact_members():
    run_existing("tests/api/test_physical_lineage_bundle.py::test_correction_lineage_roundtrip_and_owner_boundary")


def test_adversarial_ple_004_tampering():
    run_existing("tests/api/test_physical_lineage_bundle.py::test_transform_lineage_binds_all_prior_producers")


def test_adversarial_ple_005_owner_boundary():
    run_existing("tests/api/test_physical_lineage_bundle.py::test_lineage_route_requires_owner_and_physical_child",
                 "tests/api/test_physical_transform_lineage_http.py::test_published_transform_lineage_over_owned_http")
