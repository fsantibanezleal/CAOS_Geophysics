"""Adversarial gates for the selected-project processing workbench."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def _run(command: list[str], *, cwd: Path) -> None:
    completed = subprocess.run(command, cwd=cwd, check=False, timeout=1200)
    if completed.returncode:
        raise AssertionError(f"processing workbench gate failed ({completed.returncode}): {command!r}")


def test_adversarial_processing_workbench_contract():
    npm = "npm.cmd" if os.name == "nt" else "npm"
    npx = "npx.cmd" if os.name == "nt" else "npx"
    _run([npm, "run", "test", "--", "--run",
          "src/test/processing-contracts.test.ts", "src/test/processing-client.test.ts",
          "src/test/processing-mt-handoff.test.ts", "src/test/upload-metadata.test.ts",
          "src/test/foundation-routes.test.ts"], cwd=FRONTEND)
    _run([npx, "playwright", "test", "-c", "playwright.processing.config.ts", "--workers=1"], cwd=FRONTEND)
