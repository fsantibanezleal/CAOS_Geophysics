"""Adversarial gates for private gravity QC dataset and job processing."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from tests.adversarial._existing_pytest_gate import run_existing

ROOT = Path(__file__).resolve().parents[2]


def test_adversarial_project_processing_jobs_contract():
    run_existing(
        "tests/api/test_processing_datasets.py",
        "tests/api/test_method_eligibility.py",
        "tests/api/test_job_admission.py",
        "tests/api/test_job_execution.py",
        "tests/api/test_job_limits.py",
        "tests/api/test_job_export.py",
        "tests/api/test_job_lifecycle.py",
    )
    npm = "npx.cmd" if os.name == "nt" else "npx"
    completed = subprocess.run(
        [npm, "playwright", "test", "-c", "playwright.eligibility.config.ts"],
        cwd=ROOT / "frontend", check=False, timeout=900,
    )
    if completed.returncode:
        raise AssertionError(f"real processing eligibility browser gate failed: {completed.returncode}")
