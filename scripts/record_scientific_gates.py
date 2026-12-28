"""Measure the shared R-006/R-009 tests once and record each named gate."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
GATES = {
    "R-006": [
        "tests/api/test_gravity_l2_upload.py::test_admission_memory_preflight_does_not_import_solver_engines",
        "tests/api/test_gravity_l2_upload.py::test_uploaded_user_survey_runs_isolated_inverse_and_parameter_changes_predictions",
        "tests/api/test_online_mt.py::test_inverse_parameter_effect_and_independent_oracle",
    ],
    "R-009": [
        "tests/data/test_fwi_user_data.py::test_lineage_and_no_truth",
        "tests/api/test_gravity_l2_upload.py::test_uploaded_user_survey_runs_isolated_inverse_and_parameter_changes_predictions",
    ],
}


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if not output.is_dir() or output.is_relative_to(ROOT):
        parser.error("output must be an existing external temporary directory")
    if git("status", "--porcelain", "--untracked-files=no"):
        parser.error("tracked source must be clean")
    revision = git("rev-parse", "HEAD")
    gates = list(dict.fromkeys(g for group in GATES.values() for g in group))
    command = [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", *gates, "-q"]
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        junit = Path(tmp) / "results.xml"
        result = subprocess.run([*command, "--junitxml", str(junit)], cwd=ROOT,
                                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        if result.returncode or not junit.exists():
            return 1
        cases = ET.parse(junit).getroot().findall(".//testcase")
        observed = [(c.get("classname", "").replace(".", "/") + ".py::" + c.get("name", ""), c)
                    for c in cases]
        if (len(observed) != len(gates) or {name for name, _ in observed} != set(gates)
                or any(c.find(tag) is not None for _, c in observed for tag in ("failure", "error", "skipped"))):
            return 1
    if git("rev-parse", "HEAD") != revision or git("status", "--porcelain", "--untracked-files=no"):
        raise ValueError("source changed during measurement")
    when = datetime.now(timezone.utc).isoformat()
    for requirement, group in GATES.items():
        for index, gate in enumerate(group, 1):
            stem = f"{requirement.lower()}-{revision[:8]}-{index}"
            summary = output / (stem + "-results.json")
            summary.write_text(json.dumps({"schema": "geophysics.pytest-result/v1", "source_revision": revision,
                "gate": gate, "passed": 1, "failed": 0, "skipped": 0, "measured_at": when,
                "shared_invocation": ["python", *command[1:]]}, indent=2) + "\n", encoding="utf8")
            receipt = {"schema": "geophysics.gate-receipt/v1", "requirement": requirement, "gate": gate,
                       "verdict": "pass", "source_revision": revision, "measured_at": when,
                       "command": ["python", *command[1:]], "gate_sha256": digest(ROOT / gate.split("::")[0]),
                       "outputs": [{"path": summary.name, "sha256": digest(summary)}]}
            (output / (stem + "-receipt.json")).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
