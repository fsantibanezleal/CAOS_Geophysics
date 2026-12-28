"""Adversarial source and rendered gates for the M08/M13 teaching vertical."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
OUTPUT = FRONTEND / "node_modules" / ".phase-picking-qa"
BASE = "http://127.0.0.1:5179"


def test_adversarial_phase_picking_content():
    npm = "npm.cmd" if os.name == "nt" else "npm"
    node = shutil.which("node")
    if not node:
        raise AssertionError("Node.js is required for the frontend acceptance gate")

    unit = subprocess.run(
        [npm, "run", "test", "--", "--run", "src/test/phase-picking-content.test.ts"],
        cwd=FRONTEND,
        check=False,
        timeout=600,
    )
    if unit.returncode:
        raise AssertionError(f"phase-picking source contract failed: {unit.returncode}")

    build = subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=False, timeout=1200)
    if build.returncode:
        raise AssertionError(f"frontend build failed before rendered phase-picking QA: {build.returncode}")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    server = subprocess.Popen(
        [node, "node_modules/vite/bin/vite.js", "preview", "--host", "127.0.0.1", "--port", "5179", "--strictPort"],
        cwd=FRONTEND,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    try:
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            if server.poll() is not None:
                raise AssertionError(f"Vite preview exited before ready: {server.returncode}")
            try:
                with urllib.request.urlopen(BASE, timeout=2):
                    break
            except (urllib.error.URLError, TimeoutError):
                time.sleep(1)
        else:
            raise AssertionError("Vite preview did not become ready within 180 seconds")

        env = os.environ.copy()
        env.update({"QA_BASE": BASE, "QA_OUTPUT": str(OUTPUT)})
        qa = subprocess.run([node, "scripts/qa-phase-picking.mjs"], cwd=FRONTEND, env=env, check=False, timeout=900)
        if qa.returncode:
            raise AssertionError(f"rendered phase-picking QA failed: {qa.returncode}")
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait(timeout=10)
