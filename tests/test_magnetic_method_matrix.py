"""Tests for the fail-closed M04 requirement and gate inventory."""

from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "check_magnetic_method_matrix", ROOT / "scripts/check_magnetic_method_matrix.py"
)
CHECK = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = CHECK
SPEC.loader.exec_module(CHECK)


class TestMagneticMethodMatrix(unittest.TestCase):
    def test_repository_inventory_never_converts_gate_presence_to_acceptance(self):
        records = CHECK.audit()
        self.assertEqual(tuple(record.requirement_id for record in records), CHECK.REQUIREMENT_IDS)
        output = io.StringIO()
        with redirect_stdout(output):
            status = CHECK.main(["--json", "--report-only"])
        self.assertEqual(status, 0)
        report = json.loads(output.getvalue())
        self.assertEqual(report["requirement_count"], 20)
        self.assertIs(report["scientific_acceptance"], False)
        self.assertIs(report["field_acceptance"], False)
        self.assertFalse(report["structural_inventory_complete"])

    def test_default_mode_fails_when_declared_gates_are_incomplete(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(CHECK.main([]), 1)

    def test_implemented_optimizer_binding_gate_does_not_imply_acceptance(self):
        record = next(item for item in CHECK.audit() if item.requirement_id == "MI-407")
        self.assertTrue(record.gate_exists)
        output = io.StringIO()
        with redirect_stdout(output):
            CHECK.main(["--json", "--report-only"])
        report = json.loads(output.getvalue())
        self.assertIs(report["scientific_acceptance"], False)
        self.assertIs(report["field_acceptance"], False)

    def test_actual_linked_result_views_and_field_acceptance_gates_remain_missing(self):
        records = {record.requirement_id: record for record in CHECK.audit()}
        self.assertFalse(records["MI-417"].gate_exists)
        self.assertFalse(records["MI-419"].gate_exists)

    def test_malformed_and_duplicate_gate_declarations_fail_closed(self):
        sample = """| ID | EARS requirement | Gate |
| --- | --- | --- |
| MI-401 | THE reader SHALL reject invalid data. | `tests/data/test_magnetic_survey.py::test_original_inventory_and_masks` |
"""
        with self.assertRaisesRegex(ValueError, "MI-401..MI-420"):
            CHECK._parse_requirements(sample)
        with self.assertRaisesRegex(ValueError, "invalid M04 gate reference"):
            CHECK._gate_parts("tests/data/test_magnetic_survey.py::")
        with self.assertRaisesRegex(ValueError, "escapes audit root"):
            CHECK._repo_path(ROOT, "../outside.py")


if __name__ == "__main__":
    unittest.main()
