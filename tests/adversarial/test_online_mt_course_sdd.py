"""Adversarial gates for the bilingual M05/M06 scientific course."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

from tests.adversarial._existing_pytest_gate import run_existing

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
API_PYTHON = ROOT / ".venv-api" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def test_adversarial_online_mt_course_contract():
    if API_PYTHON.is_file():
        os.environ.setdefault("CAOS_TEST_PYTHON", str(API_PYTHON))
    run_existing("tests/test_online_mt_course.py")
    npm = "npm.cmd" if os.name == "nt" else "npm"
    npx = "npx.cmd" if os.name == "nt" else "npx"
    unit = subprocess.run([npm, "run", "test", "--", "--run", "src/test/online-mt-course.test.ts"], cwd=FRONTEND, check=False, timeout=600)
    if unit.returncode:
        raise AssertionError(f"MT course unit gate failed: {unit.returncode}")
    browser = subprocess.run([npx, "playwright", "test", "-c", "playwright.mt-course.config.ts", "--workers=1"], cwd=FRONTEND, check=False, timeout=1200)
    if browser.returncode:
        raise AssertionError(f"MT course browser gate failed: {browser.returncode}")
