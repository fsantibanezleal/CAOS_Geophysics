"""Adversarial acceptance gate for private project and raw-asset API contracts."""

from tests.adversarial._existing_pytest_gate import run_existing


def test_adversarial_project_raw_api_contract():
    run_existing(
        "tests/api/test_local_auth.py",
        "tests/api/test_security.py",
        "tests/api/test_projects.py",
        "tests/api/test_assets.py",
        "tests/api/test_metadata.py",
        "tests/api/test_export_delete.py",
        "tests/api/test_migrations.py",
        "tests/api/test_views.py",
        "tests/api/test_rights.py",
    )
