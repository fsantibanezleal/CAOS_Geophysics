"""Run the MT owner workflow against a disposable loopback API and worker."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def test_adversarial_mt_scientific_workbench():
    npm = "npm.cmd" if os.name == "nt" else "npm"
    npx = "npx.cmd" if os.name == "nt" else "npx"
    if not shutil.which("node"):
        raise AssertionError("Node.js is required for MT workbench acceptance")

    unit = subprocess.run(
        [npm, "run", "test", "--", "--run", "src/test/mt-processing.test.ts"],
        cwd=FRONTEND,
        check=False,
        timeout=900,
    )
    if unit.returncode:
        raise AssertionError(f"MT contract/unit gate failed: {unit.returncode}")

    build = subprocess.run([npm, "run", "build:single-origin"], cwd=FRONTEND, check=False, timeout=1200)
    if build.returncode:
        raise AssertionError(f"single-origin production build failed: {build.returncode}")

    root = Path(os.environ.get("GEOPHYSICS_MT_QA_ARTIFACT_ROOT") or tempfile.mkdtemp(prefix="geophysics-mt-workbench-"))
    if not root.is_absolute() or root == ROOT or ROOT in root.parents:
        raise AssertionError("MT QA artifacts and private runtime must be outside the repository")
    evidence = root / "evidence"
    runtime = root / "runtime"
    results = root / "playwright-results"
    for path in (evidence, runtime, results):
        path.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    env.update(
        {
            "GEOPHYSICS_MT_QA_BACKEND_ROOT": str(ROOT),
            "GEOPHYSICS_MT_QA_PYTHON": sys.executable,
            "GEOPHYSICS_MT_QA_ROOT": str(runtime),
            "GEOPHYSICS_MT_QA_OUTPUT": str(results),
            "GEOPHYSICS_MT_QA_EVIDENCE": str(evidence),
            "GEOPHYSICS_MT_QA_ENABLE": "isolated-test-only",
        }
    )
    browser = subprocess.run(
        [npx, "playwright", "test", "-c", "playwright.mt.config.ts", "--workers=1"],
        cwd=FRONTEND,
        env=env,
        check=False,
        timeout=2400,
    )
    if browser.returncode:
        raise AssertionError(f"isolated actual MT owner/API/worker browser gate failed: {browser.returncode}")

    receipt_path = evidence / "run-receipt-enabled.json"
    if not receipt_path.is_file():
        raise AssertionError("isolated MT server did not persist its run receipt")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt.get("schema") != "geophysics.mt-frontend-local-qa/v1" or receipt.get("isolated_mt_enabled") is not True:
        raise AssertionError("MT run receipt does not identify the opted-in isolated test lane")
    if receipt.get("browser_errors"):
        raise AssertionError(f"MT browser errors: {receipt['browser_errors']}")
    tests = receipt.get("tests", [])
    if len(tests) != 5 or any(item.get("status") != "passed" for item in tests[:4]):
        raise AssertionError(f"MT workflow outcomes are incomplete: {tests}")
    clear_lake = os.environ.get("GEOPHYSICS_MT_QA_CLEAR_LAKE")
    if clear_lake and Path(clear_lake).is_file():
        if tests[4].get("status") != "passed":
            raise AssertionError("available private cl061 control did not pass its QC-only gate")
    elif tests[4].get("status") != "skipped":
        raise AssertionError("missing private cl061 control was not recorded as skipped")
