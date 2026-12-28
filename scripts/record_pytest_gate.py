"""Record a bounded named pytest gate at a clean source revision.

This records execution evidence, not an independent scientific verdict.
"""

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
    "R-001": "tests/data/test_catalogue_sources.py::test_rights_links_and_hash_receipts",
    "R-002": "tests/data/test_provenance.py::test_raw_immutable_and_owner_scoped",
    "R-003": "tests/data/test_formats.py::test_missing_physical_metadata_rejection",
    "R-004": "tests/data/test_provenance.py::test_transform_dag_roundtrip",
    "R-006-preflight": "tests/api/test_gravity_l2_upload.py::test_admission_memory_preflight_does_not_import_solver_engines",
    "R-006-gravity": "tests/api/test_gravity_l2_upload.py::test_uploaded_user_survey_runs_isolated_inverse_and_parameter_changes_predictions",
    "R-006-mt": "tests/api/test_online_mt.py::test_inverse_parameter_effect_and_independent_oracle",
    "R-009-fwi": "tests/data/test_fwi_user_data.py::test_lineage_and_no_truth",
    "R-009-gravity": "tests/api/test_gravity_l2_upload.py::test_uploaded_user_survey_runs_isolated_inverse_and_parameter_changes_predictions",
    "R-010": "tests/learning/test_split_and_benchmark.py::test_adversarial_disjoint_groups_and_matched_inputs",
    "R-011": "tests/api/test_job_export.py::test_adversarial_bundle_roundtrip_tamper_and_rights",
}


def digest(path):
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("requirement", choices=GATES)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if git("status", "--porcelain", "--untracked-files=no"):
        parser.error("tracked source must be clean before measuring")
    revision = git("rev-parse", "HEAD")
    gate = GATES[args.requirement]
    gate_file = ROOT / gate.split("::")[0]
    if not gate_file.is_file() or git("ls-files", "--", gate.split("::")[0]) == "":
        parser.error("gate must be tracked")
    output = args.output_dir.resolve()
    if output.is_relative_to(ROOT) or not output.is_dir():
        parser.error("output directory must be an existing external temporary directory")
    command = [sys.executable, "-B", "-m", "pytest", "-p", "no:cacheprovider", gate, "-q"]
    with tempfile.TemporaryDirectory(dir=output) as directory:
        junit = Path(directory) / "junit.xml"
        result = subprocess.run([*command, "--junitxml", str(junit)], cwd=ROOT, check=False,
                                env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        if result.returncode or not junit.exists():
            return 1
        cases = ET.parse(junit).getroot().findall(".//testcase")
        if not cases or any(case.find(tag) is not None for case in cases for tag in ("failure", "error", "skipped")):
            return 1
    if git("rev-parse", "HEAD") != revision or git("status", "--porcelain", "--untracked-files=no"):
        parser.error("source changed during measurement")
    summary = {"schema": "geophysics.pytest-result/v1", "source_revision": revision,
               "gate": gate, "passed": len(cases), "failed": 0, "skipped": 0,
               "measured_at": datetime.now(timezone.utc).isoformat()}
    portable_command = ["python", *command[1:]]
    requirement = "-".join(args.requirement.split("-")[:2])
    receipt = {"schema": "geophysics.gate-receipt/v1", "requirement": requirement,
               "gate": gate, "verdict": "pass", "source_revision": revision,
               "measured_at": summary["measured_at"], "command": portable_command,
               "gate_sha256": digest(gate_file)}
    stem = args.requirement.lower() + "-" + revision[:8]
    summary_path = output / (stem + "-results.json")
    summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    receipt["outputs"] = [{"path": summary_path.name, "sha256": digest(summary_path)}]
    (output / (stem + "-receipt.json")).write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
