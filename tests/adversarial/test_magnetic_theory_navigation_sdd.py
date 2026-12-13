"""Adversarial source/build/browser gates for the nine-chapter magnetic course."""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def test_adversarial_magnetic_theory_navigation():
    npm = "npm.cmd" if os.name == "nt" else "npm"
    unit = subprocess.run(
        [npm, "run", "test", "--", "--run", "src/test/magnetic-theory.test.ts"],
        cwd=FRONTEND,
        check=False,
        timeout=600,
    )
    if unit.returncode:
        raise AssertionError(f"magnetic theory source contract failed: {unit.returncode}")

    build = subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=False, timeout=1200)
    if build.returncode:
        raise AssertionError(f"frontend build failed before magnetic theory browser QA: {build.returncode}")

    output = os.environ.get("MAGNETIC_THEORY_QA_OUTPUT") or tempfile.mkdtemp(prefix="geophysics-magnetic-theory-")
    run = os.environ.get("MAGNETIC_THEORY_QA_RUN", "acceptance")
    env = os.environ.copy()
    env.update(
        {
            "MAGNETIC_THEORY_QA_BUILD": str(FRONTEND / "dist"),
            "MAGNETIC_THEORY_QA_OUTPUT": str(Path(output).resolve()),
            "MAGNETIC_THEORY_QA_RUN": run,
        }
    )
    browser = subprocess.run(
        ["npx.cmd" if os.name == "nt" else "npx", "playwright", "test", "-c", "playwright.magnetic-theory.config.ts", "--workers=1"],
        cwd=FRONTEND,
        env=env,
        check=False,
        timeout=2400,
    )
    if browser.returncode:
        raise AssertionError(f"magnetic theory rendered matrix failed: {browser.returncode}")
