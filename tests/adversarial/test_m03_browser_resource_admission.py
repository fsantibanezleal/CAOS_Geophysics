from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "m03" / "benchmark_browser_process_tree.ps1"
PWSH = shutil.which("pwsh")


@pytest.mark.skipif(PWSH is None, reason="the process-tree sampler is a Windows PowerShell tool")
def test_adversarial_wrapper_refuses_repository_output_and_overwrite(tmp_path: Path) -> None:
    repository_target = ROOT / "must-not-write-m03-profile.json"
    assert not repository_target.exists()
    rejected_repository = subprocess.run(
        [PWSH, "-NoProfile", "-File", str(SCRIPT), "-Output", str(repository_target)],
        capture_output=True, text=True, check=False,
    )
    assert rejected_repository.returncode != 0
    assert "outside the repository" in rejected_repository.stderr
    assert not repository_target.exists()

    existing = tmp_path / "existing-profile.json"
    existing.write_bytes(b"retained-bytes\n")
    rejected_overwrite = subprocess.run(
        [PWSH, "-NoProfile", "-File", str(SCRIPT), "-Output", str(existing)],
        capture_output=True, text=True, check=False,
    )
    assert rejected_overwrite.returncode != 0
    assert "Refusing to overwrite" in rejected_overwrite.stderr
    assert existing.read_bytes() == b"retained-bytes\n"
