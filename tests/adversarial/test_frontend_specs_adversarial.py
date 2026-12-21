"""Adversarial gates for the frontend foundation and lifecycle specifications."""

from __future__ import annotations

import subprocess

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def _run(*tests: str) -> None:
    npm = "npm.cmd" if __import__("os").name == "nt" else "npm"
    completed = subprocess.run(
        [npm, "run", "test", "--", "--run", *tests],
        cwd=FRONTEND,
        check=False,
        timeout=900,
    )
    if completed.returncode:
        raise AssertionError(f"frontend adversarial contract tests failed: {completed.returncode}")


def test_adversarial_api_frontend_lifecycle_contract():
    _run(
        "src/test/api-live-contract-parity.test.ts",
        "src/test/lifecycle-client.test.ts",
        "src/test/upload-metadata.test.ts",
    )


def test_adversarial_frontend_foundation_contract():
    _run(
        "src/test/foundation-routes.test.ts",
        "src/test/foundation-contracts.test.ts",
        "src/test/foundation-api-client.test.ts",
        "src/test/foundation-architecture.test.ts",
        "src/test/edi.test.ts",
        "src/test/contract.test.ts",
    )
